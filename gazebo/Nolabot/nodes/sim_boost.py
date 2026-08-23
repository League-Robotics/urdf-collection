#!/usr/bin/env python3
"""Gamepad extras for the Romi tank sim.

    LB  boost up        vertical hop
    RB  boost forward   dash along the barrel
    B   fire            launch a shell out of the muzzle

WHY NOT IN diffdrive_teleop: that node publishes a Twist to /cmd_vel, which
reaches DiffDrive and turns wheels. Wheels cannot lift the body or spawn a
shell. All of this applies forces and spawns entities instead, and it is
sim-only by nature, so it stays out of the fleet teleop package.

IMPULSES, NOT FORCES. Boosts use the PERSISTENT wrench topic plus a timed clear
rather than the one-shot /wrench topic. One-shot applies a wrench for exactly
one physics step, so the delivered impulse depends on how many messages happen
to land on distinct steps -- not something a 20 Hz joystick callback controls.
Persistent + clear makes the impulse exactly force x duration.

POSE COMES FROM THE MODEL'S PosePublisher. ApplyLinkWrench takes force in the
WORLD frame and the gun must place its shell at the muzzle in world
coordinates, so both need ground truth. Sources tried, in order:
  * /odom - NO. DiffDrive odometry integrates wheel rotation from the start
    pose: it ignores teleports and drifts with wheel slip, which this terrain
    causes constantly. Measured 20.9 deg of heading error.
  * /world/<w>/pose/info bridged as TFMessage - NO. The bridge emits empty
    frame ids, so nothing matches the model and yaw silently stayed 0.0, which
    fired every dash along world +x regardless of heading.
  * the model's IMU - orientation only, and useless for the gun. Kept as a
    fallback before the first pose arrives. Note an imu sensor produces NO
    topic at all unless gz-sim-imu-system is loaded in the world.
  * gz-sim-pose-publisher-system on the model - yes. Verified to match
    /world/<w>/pose/info exactly, and gives position as well as orientation.

SHELLS SPAWN IN WORLD COORDINATES, at the body-frame muzzle offset rotated by
yaw. EntityFactory.relative_to was tried first and is NOT honoured by the create
service: shells appeared ~10 m from the tank. With the world-coordinate maths the
spawn point measures 0.210 m from the tank centre, exactly muzzle_x.
"""

import math

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose
from sensor_msgs.msg import Imu, Joy
from ros_gz_interfaces.msg import Entity, EntityWrench
from ros_gz_interfaces.srv import DeleteEntity, SpawnEntity

MASS = 0.551          # kg, summed from the model's links
GRAVITY = 9.81

SHELL_R = 0.013
SHELL_MASS = 0.020
# Solid sphere inertia, so the shell tumbles plausibly instead of being treated
# as a point mass.
SHELL_I = 2.0 / 5.0 * SHELL_MASS * SHELL_R * SHELL_R

SHELL_SDF = """<?xml version="1.0"?>
<sdf version="1.10">
  <model name="{name}">
    <link name="link">
      <!-- Flies LEVEL at barrel height instead of arcing into the dirt. Under
           gravity the shell dropped within a fraction of a second: measured a
           spawn-to-sample dz of only +0.013 m where the muzzle offset is
           +0.082 m, i.e. it had already reached the ground. -->
      <gravity>false</gravity>
      <inertial>
        <mass>{m}</mass>
        <inertia><ixx>{i}</ixx><iyy>{i}</iyy><izz>{i}</izz>
                 <ixy>0</ixy><ixz>0</ixz><iyz>0</iyz></inertia>
      </inertial>
      <!-- NO <collision>. With gravity off, any graze against the terrain
           deflects the shell upward and nothing ever pulls it back: measured a
           climb from z=0.99 to z=6.42 m over 45 m of flight. Removing collision
           makes it a tracer that holds barrel height exactly, which is the
           requirement. Trade-off: it passes through terrain and models rather
           than impacting them. Restore this block (and <gravity>true</gravity>)
           to get a ballistic round that hits things instead. -->
      <visual name="v">
        <geometry><sphere><radius>{r}</radius></sphere></geometry>
        <material>
          <ambient>0.30 0.22 0.05 1</ambient>
          <diffuse>0.78 0.62 0.16 1</diffuse>
          <specular>0.5 0.5 0.4 1</specular>
          <emissive>0.20 0.14 0.02 1</emissive>
        </material>
      </visual>
    </link>
  </model>
</sdf>"""


class SimBoost(Node):
    def __init__(self):
        super().__init__("sim_boost")
        self.declare_parameter("joy_topic", "/buzzkill/joy/joystick0")
        self.declare_parameter("imu_topic", "/sim/imu")
        self.declare_parameter("pose_topic", "/sim/tank_pose")
        self.declare_parameter("model", "romi_tank")

        # F310 in XInput mode: A=0 B=1 X=2 Y=3 LB=4 RB=5
        self.declare_parameter("up_button", 4)
        self.declare_parameter("forward_button", 5)
        self.declare_parameter("fire_button", 1)

        # Net impulse targets in N.s; force is derived from impulse/duration, so
        # tuning the feel means changing an impulse rather than guessing a force.
        self.declare_parameter("up_impulse", 1.25)
        self.declare_parameter("up_duration", 0.15)
        # 2.6, not the 0.9 first tried: DiffDrive holds the wheels at commanded
        # velocity, so with the sticks centred the drivetrain BRAKES the dash.
        # 0.9 N.s gave ~6 cm and was imperceptible; 2.6 measured ~2.3 m.
        self.declare_parameter("forward_impulse", 2.6)
        self.declare_parameter("forward_duration", 0.25)
        self.declare_parameter("cooldown", 0.6)

        # Muzzle in the model frame. The barrel runs along +x with its tip at
        # x=0.185, z=0.082 (see make_tank.py); spawn just clear of it so the
        # shell does not start inside the barrel geometry.
        self.declare_parameter("muzzle_x", 0.21)
        self.declare_parameter("muzzle_z", 0.082)
        self.declare_parameter("muzzle_speed", 9.0)     # m/s
        self.declare_parameter("fire_cooldown", 0.45)
        self.declare_parameter("shell_life", 6.0)       # seconds before cleanup

        self.pub_wrench = self.create_publisher(
            EntityWrench, "/sim/wrench_persistent", 10)
        self.pub_clear = self.create_publisher(Entity, "/sim/wrench_clear", 10)
        self.spawn_cli = self.create_client(SpawnEntity, "/sim/spawn")
        self.delete_cli = self.create_client(DeleteEntity, "/sim/remove")

        self.create_subscription(
            Joy, self.get_parameter("joy_topic").value, self.on_joy, 10)
        self.create_subscription(
            Imu, self.get_parameter("imu_topic").value, self.on_imu, 10)
        self.create_subscription(
            Pose, self.get_parameter("pose_topic").value, self.on_pose, 10)

        self._yaw = 0.0
        self._pos = None      # world position, from PosePublisher
        self._prev = {}
        self._busy_until = self.get_clock().now()
        self._fire_until = self.get_clock().now()
        self._timer = None
        self._shell_n = 0
        self._pending = []            # (name, fire_time) awaiting their kick
        self.create_timer(0.1, self._service_shells)

        self.get_logger().info(
            "sim_boost: LB(%d)=up  RB(%d)=forward  B(%d)=fire  -> '%s'"
            % (self.get_parameter("up_button").value,
               self.get_parameter("forward_button").value,
               self.get_parameter("fire_button").value,
               self.get_parameter("model").value))

    # ── heading ──────────────────────────────────────────────────────────────

    def on_imu(self, msg: Imu):
        q = msg.orientation
        self._yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                               1.0 - 2.0 * (q.y * q.y + q.z * q.z))

    def on_pose(self, msg: Pose):
        """Ground-truth world pose from the model's PosePublisher.

        Position is what the gun needs; it also carries orientation, which is
        strictly better than the IMU, so yaw is taken from here when available
        and the IMU only serves as a fallback before the first pose arrives.
        """
        self._pos = (msg.position.x, msg.position.y, msg.position.z)
        q = msg.orientation
        self._yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                               1.0 - 2.0 * (q.y * q.y + q.z * q.z))

    def _rising(self, buttons, idx):
        """True only on the press, not every frame the button is held."""
        cur = idx < len(buttons) and buttons[idx] == 1
        was = self._prev.get(idx, False)
        self._prev[idx] = cur
        return cur and not was

    # ── input ────────────────────────────────────────────────────────────────

    def on_joy(self, msg: Joy):
        up_b = self.get_parameter("up_button").value
        fw_b = self.get_parameter("forward_button").value
        fire_b = self.get_parameter("fire_button").value
        now = self.get_clock().now()

        # Firing has its own cooldown so it is not blocked by a boost, and vice
        # versa -- you should be able to shoot mid-hop.
        fired = self._rising(msg.buttons, fire_b)
        if fired and now >= self._fire_until:
            self._fire_shell()
            self._fire_until = now + rclpy.duration.Duration(
                seconds=self.get_parameter("fire_cooldown").value)

        if now < self._busy_until:
            # Mid-boost or cooling down. Still consume the edges, or a button
            # held across the cooldown re-triggers the moment it expires.
            self._rising(msg.buttons, up_b)
            self._rising(msg.buttons, fw_b)
            return

        if self._rising(msg.buttons, up_b):
            dur = self.get_parameter("up_duration").value
            imp = self.get_parameter("up_impulse").value
            # Gravity pulls for the whole burst, so carry m*g on top of the net
            # impulse or most of it never becomes upward motion.
            fz = imp / dur + MASS * GRAVITY
            self._boost(0.0, 0.0, fz, dur, f"UP  {imp:.2f} N.s ({fz:.1f} N)")

        elif self._rising(msg.buttons, fw_b):
            dur = self.get_parameter("forward_duration").value
            imp = self.get_parameter("forward_impulse").value
            f = imp / dur
            self._boost(f * math.cos(self._yaw), f * math.sin(self._yaw), 0.0,
                        dur, f"FWD {imp:.2f} N.s ({f:.1f} N)")

    # ── boosts ───────────────────────────────────────────────────────────────

    def _boost(self, fx, fy, fz, duration, why):
        m = EntityWrench()
        m.entity.name = self.get_parameter("model").value
        m.entity.type = Entity.MODEL
        m.wrench.force.x, m.wrench.force.y, m.wrench.force.z = (
            float(fx), float(fy), float(fz))
        self.pub_wrench.publish(m)
        self.get_logger().info(f"boost {why}")

        self._busy_until = self.get_clock().now() + rclpy.duration.Duration(
            seconds=duration + self.get_parameter("cooldown").value)
        if self._timer is not None:
            self._timer.cancel()
        self._timer = self.create_timer(duration, self._clear_boost)

    def _clear_boost(self):
        """Stop the persistent force. If this never runs the robot accelerates
        forever, so the timer cancels itself on first fire."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        e = Entity()
        e.name = self.get_parameter("model").value
        e.type = Entity.MODEL
        self.pub_clear.publish(e)

    # ── gun ──────────────────────────────────────────────────────────────────

    def _fire_shell(self):
        if not self.spawn_cli.service_is_ready():
            self.get_logger().warn("spawn service not ready — is the bridge up?")
            return
        if self._pos is None:
            self.get_logger().warn("no pose yet — cannot place the muzzle")
            return
        self._shell_n += 1
        name = f"shell_{self._shell_n}"

        req = SpawnEntity.Request()
        req.entity_factory.name = name
        req.entity_factory.sdf = SHELL_SDF.format(
            name=name, m=SHELL_MASS, i=SHELL_I, r=SHELL_R)
        # WORLD coordinates: rotate the body-frame muzzle offset by yaw and add
        # the tank's position. relative_to was tried first and is not honoured by
        # the create service -- shells appeared ~10 m from the tank.
        mx = self.get_parameter("muzzle_x").value
        req.entity_factory.pose.position.x = self._pos[0] + mx * math.cos(self._yaw)
        req.entity_factory.pose.position.y = self._pos[1] + mx * math.sin(self._yaw)
        req.entity_factory.pose.position.z = (
            self._pos[2] + self.get_parameter("muzzle_z").value)
        req.entity_factory.allow_renaming = False
        # Check the result. call_async with the reply dropped means a rejected
        # SDF looks exactly like a successful shot: the node logs FIRE either
        # way and nothing appears in the world.
        fut = self.spawn_cli.call_async(req)
        fut.add_done_callback(
            lambda f, n=name: self._spawn_done(n, f))

        # The kick cannot be applied in the same breath as the spawn: the entity
        # does not exist yet. _service_shells picks it up on the next tick.
        self._pending.append((name, self.get_clock().now(), self._yaw))
        self.get_logger().info(f"FIRE {name} (yaw {math.degrees(self._yaw):.0f} deg)")

    def _spawn_done(self, name, fut):
        try:
            ok = fut.result().success
        except Exception as e:            # noqa: BLE001 - report, do not crash
            self.get_logger().error(f"spawn {name} raised: {e}")
            return
        if not ok:
            self.get_logger().error(f"spawn {name} REJECTED by Gazebo")

    def _service_shells(self):
        now = self.get_clock().now()
        speed = self.get_parameter("muzzle_speed").value
        life = self.get_parameter("shell_life").value

        still = []
        for (name, t, yaw) in self._pending:
            age = (now - t).nanoseconds / 1e9
            if age < 0.1:
                still.append((name, t, yaw))
                continue
            if age < 0.2:
                # One 100 ms burst sized to reach the muzzle speed, launched
                # along the heading captured at trigger-pull.
                f = SHELL_MASS * speed / 0.1
                w = EntityWrench()
                w.entity.name = name
                w.entity.type = Entity.MODEL
                w.wrench.force.x = f * math.cos(yaw)
                w.wrench.force.y = f * math.sin(yaw)
                self.pub_wrench.publish(w)
                still.append((name, t, yaw))
                continue
            # Kick delivered: stop the force, then let it fly ballistically.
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
                continue          # drop it from the list
            still.append((name, t, yaw))
        self._pending = still


def main():
    rclpy.init()
    node = SimBoost()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node._clear_boost()       # never leave a persistent force applied
        node.destroy_node()
        rclpy.shutdown()


main()
