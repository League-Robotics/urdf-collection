#!/usr/bin/env python3
"""Hostile tank: hunts the player's tank and shoots at it.

Behaviour, in priority order:
  1. Turn to face the player (proportional on bearing error).
  2. Close the distance if beyond `standoff`, back off if far inside it.
  3. Fire when roughly on target and off cooldown.

DELIBERATELY REUSES THE PLAYER'S PLUMBING: /sim/spawn, /sim/wrench_persistent
and /sim/wrench_clear are already bridged for the player's gun, so the enemy's
shells go out the same way. Only its drive topic and pose topic are separate.

WHY GROUND-TRUTH POSE FOR BOTH TANKS: aiming needs the bearing between two
world positions. Wheel odometry drifts and ignores teleports (measured 20.9 deg
of heading error on the player), and bridging /world/<w>/pose/info as a
TFMessage yields empty frame ids. Each tank therefore carries a PosePublisher.

SHELLS MATCH THE PLAYER'S: gravity off and no <collision>, so they fly dead
level at barrel height. That also means they pass THROUGH the player rather
than hitting it -- there is no damage model here, this is a tank that shoots at
you, not one that can kill you. Restoring <collision> and <gravity>true</gravity>
would give impacts back, at the cost of the level flight.
"""

import math

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose, Twist
from ros_gz_interfaces.msg import Entity, EntityWrench
from ros_gz_interfaces.srv import DeleteEntity, SpawnEntity

SHELL_R = 0.013
SHELL_MASS = 0.020
SHELL_I = 2.0 / 5.0 * SHELL_MASS * SHELL_R * SHELL_R

SHELL_SDF = """<?xml version="1.0"?>
<sdf version="1.10">
  <model name="{name}">
    <link name="link">
      <gravity>false</gravity>
      <inertial>
        <mass>{m}</mass>
        <inertia><ixx>{i}</ixx><iyy>{i}</iyy><izz>{i}</izz>
                 <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
      </inertial>
      <visual name="v">
        <geometry><sphere><radius>{r}</radius></sphere></geometry>
        <material>
          <ambient>0.32 0.06 0.03 1</ambient>
          <diffuse>0.90 0.22 0.10 1</diffuse>
          <specular>0.5 0.3 0.2 1</specular>
          <emissive>0.55 0.10 0.02 1</emissive>
        </material>
      </visual>
    </link>
  </model>
</sdf>"""


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class EnemyAI(Node):
    def __init__(self):
        super().__init__("enemy_ai")
        self.declare_parameter("me", "romi_tank_red")
        self.declare_parameter("target", "romi_tank")
        self.declare_parameter("my_pose_topic", "/sim/enemy_pose")
        self.declare_parameter("target_pose_topic", "/sim/tank_pose")
        self.declare_parameter("cmd_topic", "/sim/enemy_cmd_vel")

        self.declare_parameter("standoff", 6.0)        # metres it tries to hold
        self.declare_parameter("max_linear", 0.7)
        self.declare_parameter("max_angular", 1.2)
        self.declare_parameter("aim_tolerance", 0.20)  # rad, ~11 deg
        self.declare_parameter("fire_interval", 1.8)
        self.declare_parameter("max_range", 45.0)      # will not fire beyond this
        self.declare_parameter("muzzle_x", 0.21)
        self.declare_parameter("muzzle_z", 0.082)
        self.declare_parameter("muzzle_speed", 12.0)
        self.declare_parameter("shell_life", 5.0)
        self.declare_parameter("enabled", True)

        self.pub_cmd = self.create_publisher(
            Twist, self.get_parameter("cmd_topic").value, 10)
        self.pub_wrench = self.create_publisher(
            EntityWrench, "/sim/wrench_persistent", 10)
        self.pub_clear = self.create_publisher(Entity, "/sim/wrench_clear", 10)
        self.spawn_cli = self.create_client(SpawnEntity, "/sim/spawn")
        self.delete_cli = self.create_client(DeleteEntity, "/sim/remove")

        self.create_subscription(
            Pose, self.get_parameter("my_pose_topic").value, self._on_me, 10)
        self.create_subscription(
            Pose, self.get_parameter("target_pose_topic").value, self._on_them, 10)

        self._me = None
        self._them = None
        self._n = 0
        self._pending = []
        self._next_fire = self.get_clock().now()

        self.create_timer(0.1, self._tick)
        self.create_timer(0.1, self._service_shells)
        self.get_logger().info(
            f"enemy_ai: {self.get_parameter('me').value} hunting "
            f"{self.get_parameter('target').value}")

    def _on_me(self, m: Pose):
        self._me = (m.position.x, m.position.y, m.position.z, yaw_of(m.orientation))

    def _on_them(self, m: Pose):
        self._them = (m.position.x, m.position.y, m.position.z)

    # ── behaviour ────────────────────────────────────────────────────────────

    def _tick(self):
        if not self.get_parameter("enabled").value:
            return
        if self._me is None or self._them is None:
            return

        dx = self._them[0] - self._me[0]
        dy = self._them[1] - self._me[1]
        rng = math.hypot(dx, dy)
        bearing = math.atan2(dy, dx)
        # Wrap into (-pi, pi], or the turn takes the long way round.
        err = (bearing - self._me[3] + math.pi) % (2 * math.pi) - math.pi

        t = Twist()
        t.angular.z = max(-1.0, min(1.0, err / 0.8)) \
            * self.get_parameter("max_angular").value

        # Only drive once roughly pointed, so it does not spiral outwards while
        # still turning.
        if abs(err) < 0.6:
            standoff = self.get_parameter("standoff").value
            gap = rng - standoff
            if abs(gap) > 0.5:
                t.linear.x = max(-1.0, min(1.0, gap / 4.0)) \
                    * self.get_parameter("max_linear").value
        self.pub_cmd.publish(t)

        now = self.get_clock().now()
        if (abs(err) < self.get_parameter("aim_tolerance").value
                and rng < self.get_parameter("max_range").value
                and now >= self._next_fire):
            self._fire(bearing)
            self._next_fire = now + rclpy.duration.Duration(
                seconds=self.get_parameter("fire_interval").value)

    # ── gun ──────────────────────────────────────────────────────────────────

    def _fire(self, bearing):
        if not self.spawn_cli.service_is_ready() or self._me is None:
            return
        self._n += 1
        name = f"eshell_{self._n}"
        mx = self.get_parameter("muzzle_x").value

        req = SpawnEntity.Request()
        req.entity_factory.name = name
        req.entity_factory.sdf = SHELL_SDF.format(
            name=name, m=SHELL_MASS, i=SHELL_I, r=SHELL_R)
        # World coordinates: rotate the body-frame muzzle offset by the firing
        # bearing. relative_to is not honoured by the create service.
        req.entity_factory.pose.position.x = self._me[0] + mx * math.cos(bearing)
        req.entity_factory.pose.position.y = self._me[1] + mx * math.sin(bearing)
        req.entity_factory.pose.position.z = (
            self._me[2] + self.get_parameter("muzzle_z").value)
        req.entity_factory.allow_renaming = False

        fut = self.spawn_cli.call_async(req)
        fut.add_done_callback(lambda f, n=name: self._spawn_done(n, f))
        self._pending.append((name, self.get_clock().now(), bearing))

    def _spawn_done(self, name, fut):
        try:
            if not fut.result().success:
                self.get_logger().error(f"spawn {name} REJECTED by Gazebo")
        except Exception as e:                      # noqa: BLE001
            self.get_logger().error(f"spawn {name} raised: {e}")

    def _service_shells(self):
        now = self.get_clock().now()
        speed = self.get_parameter("muzzle_speed").value
        life = self.get_parameter("shell_life").value
        still = []
        for (name, t, bearing) in self._pending:
            age = (now - t).nanoseconds / 1e9
            if age < 0.1:
                still.append((name, t, bearing)); continue
            if age < 0.2:
                # The kick cannot be applied in the same breath as the spawn --
                # the entity does not exist yet. One 100 ms burst sized to reach
                # muzzle speed.
                f = SHELL_MASS * speed / 0.1
                w = EntityWrench()
                w.entity.name = name
                w.entity.type = Entity.MODEL
                w.wrench.force.x = f * math.cos(bearing)
                w.wrench.force.y = f * math.sin(bearing)
                self.pub_wrench.publish(w)
                still.append((name, t, bearing)); continue
            e = Entity()
            e.name = name
            e.type = Entity.MODEL
            self.pub_clear.publish(e)
            if age > life:
                if self.delete_cli.service_is_ready():
                    r = DeleteEntity.Request()
                    r.entity.name = name
                    r.entity.type = Entity.MODEL
                    self.delete_cli.call_async(r)
                continue
            still.append((name, t, bearing))
        self._pending = still


def main():
    rclpy.init()
    node = EnemyAI()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.pub_cmd.publish(Twist())      # do not leave it driving
        node.destroy_node()
        rclpy.shutdown()


main()
