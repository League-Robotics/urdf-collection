# Tier 2 — drives after one generated plugin block

These load, sit still, and have clean left/right wheel joints. They have no
drive plugin because the drivetrain was never in the URDF: upstream supplies it
from a separate `ros2_control` launch, and converting to a standalone
`model.sdf` left it behind.

Adding a `DiffDrive` block is mechanical, and the two numbers it needs are
already in the model — so read them, don't guess. A wrong separation makes the
robot curve when told to drive straight; a wrong radius scales all odometry.

    wheel_separation   distance between the left and right wheel JOINT origins
    wheel_radius       radius of the wheel link's own collision cylinder

`tools/gz_add_diffdrive.py` does exactly that and writes patched copies to an
overlay directory, leaving these originals untouched:

    python3 tools/gz_add_diffdrive.py --out /tmp/patched turtlebot3_burger

| Model | Travelled | Separation | Radius | Notes |
|---|---|---|---|---|
| `turtlebot3_burger` | 2.31 m | 0.160 m | 0.033 m | matches the TB3 spec sheet exactly |
| `turtlebot3_waffle` | 2.29 m | 0.288 m | 0.033 m | |
| `turtlebot3_waffle_pi` | 2.36 m | 0.288 m | 0.033 m | |
| `rosbot` | 2.35 m | 0.192 m | 0.043 m | skid-steer — tie the rear pair in too |
| `rosbot_xl` | 2.32 m | 0.248 m | 0.048 m | skid-steer — tie the rear pair in too |
| `sam_bot` | 2.20 m | 0.360 m | 0.100 m | Nav2 tutorial robot |
| `andino` | 2.22 m | 0.128 m | 0.033 m | |
| `articubot_one` | 2.33 m | 0.297 m | 0.033 m | Classic sensor plugins still dead |
| `romi_ros2_control` | 2.16 m | 0.141 m | 0.035 m | see below |

On skid-steer, driving only the front pair leaves the rear wheels scrubbing and
the robot barely moves — add the rear joints as extra `<left_joint>` /
`<right_joint>` entries.

## `romi_ros2_control` and `articubot_one` have a leaked build path

Both bake an absolute path from the machine that generated the collection into
their plugin block:

    /Volumes/Proj/proj/RobotProjects/urdf-collection/.sources/checkout/...

`.sources/` is a gitignored scratch checkout, so that path does not exist on the
build machine either any more. Gazebo does not warn: the plugin throws
`RCLInvalidROSArgsError` and the **simulator calls `abort()`**. The real file
ships inside the model (`romi_ros2_control/config/romi_controllers.yaml`).

For just driving them, a `DiffDrive` block is far less work than standing up a
controller manager — which is what the numbers above were measured with.

> `gz_ros2_control` is installed on the fleet sim host, but its plugin lives in
> `/opt/ros/<distro>/lib`, which is not on Gazebo's system plugin path. Set
> `GZ_SIM_SYSTEM_PLUGIN_PATH=/opt/ros/<distro>/lib` or you get "failed to load
> system plugin", which reads like a missing package when it is not.
