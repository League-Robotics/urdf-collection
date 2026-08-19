# Robot description collection

Fourteen robot models you can load into Gazebo and compare: a Romi written from
scratch, a spread of differential-drive platforms, and everything usable I could
find from the FRC/FTC world.

```bash
./fetch_models.sh --light      # 4 mesh-free models, ~0.5 MB, instant
./fetch_models.sh              # everything, ~180 MB, mostly STL and DAE
python3 tools/urdf_check.py models/
```

Only `models/romi_description` ships in this archive. Everything else is fetched
from upstream at a pinned commit, so you get the real repository with its real
license file rather than a copy of mine that goes stale.

---

## What's actually here, honestly

The FIRST world does not use URDF. FRC teams simulate in WPILib's own simulator
and view robots in AdvantageScope; FTC has no simulation story worth the name.
So the FRC/FTC entries below are four one-off projects by teams and hobbyists,
three of them abandoned, none of them maintained. They are worth loading and
picking apart, but do not expect a TurtleBot-grade description.

The differential-drive entries are the opposite: several are actively maintained
by companies that sell the robot, and are the right thing to learn from.

---

## Catalog

### Written for this collection

| | |
|---|---|
| **`romi_description`** | Pololu Romi 32U4, differential drive |
| Ships in this archive | Yes |
| ROS / Gazebo | ROS 2, Gazebo Sim (Harmonic+) |
| Meshes | None — primitives only |
| License | BSD-3-Clause |

Dimensions come from Pololu's product data and the WPILib Romi docs: 70 mm
wheels, 141 mm track width, 165 mm chassis, 120:1 gearboxes at 150 RPM no-load
(0.55 m/s), 1440 encoder counts per wheel revolution. Inertia tensors are
computed from the primitive geometry rather than guessed.

Two variants:

- `urdf/romi.urdf` — the `gz-sim-diff-drive-system` plugin. Loads and drives
  immediately. Use this to get moving.
- `urdf/romi_ros2_control.urdf` — `gz_ros2_control` + `diff_drive_controller`,
  configured in `config/romi_controllers.yaml`. Same control stack in sim and on
  hardware; only the hardware plugin swaps out. Use this once you care about the
  sim matching the real robot.

Both include an IMU matching the board's LSM6DS33 and an optional sensor mast.
See `models/romi_description/README.md` for what is deliberately simplified.

---

### Differential drive, ROS 2 + Gazebo Sim

**`linorobot2`** — the most useful one in this list for your purpose. One
description package with four interchangeable drivetrains (`diff_drive`,
`skid_steer`, `mecanum`, `omni_drive`) selected by xacro argument, plus 2WD/4WD
and mecanum chassis variants and a set of sensor macros. Swapping drivetrains
without touching geometry is exactly the experiment worth running. Apache-2.0,
`jazzy` branch, uses `gz-sim-*` plugins throughout. ~7 MB.

**`rosbot`** — Husarion ROSbot 2R and ROSbot XL. XL is mecanum, 2R is
differential. Uses `gz_ros2_control` rather than the built-in Gazebo plugins,
so it's a good reference for the ros2_control path. Apache-2.0, actively
maintained. ~9 MB.

**`andino`** — Ekumen's low-cost educational differential-drive robot: Pi 4,
two DC motors with encoders, RPLIDAR. Closest in spirit and scale to what you
build. Well-structured xacro with macros properly separated. BSD-3-Clause.
~12 MB.

**`turtlebot4`** — iRobot Create 3 base. Heavy, detailed DAE meshes (the OAK-D
alone is 12 MB) and the most polished description here. Apache-2.0. ~29 MB.

**`turtlebot3`** — Burger, Waffle, Waffle Pi. The most-copied URDF in robotics;
worth having as a reference point even though the meshes are absurdly
high-poly (the Waffle base is a 16 MB STL). Apache-2.0. ~40 MB.

**`sam_bot`** — from the Nav2 setup tutorial. Six links, all primitives, ships
with both a `.urdf` and a hand-written `.sdf` with the full `gz-sim` plugin set.
This is the one to hand a student who has never seen a URDF. Note the checker
flags three links with no `<inertial>`, which is a real bug in the tutorial file
— fixing it is a decent first exercise. ~100 KB.

**`diffbot`** — `ros2_control_demos` example 2. The canonical minimal
`ros2_control` differential drive, including a `mock_components/GenericSystem`
setup so you can run the controller stack with no simulator at all. Apache-2.0.
~200 KB.

### Differential drive, Gazebo Classic

**`articubot_one`** — Josh Newans' build-along robot from the *Articulated
Robotics* series. ROS 2 but `libgazebo_ros_diff_drive`, so it needs porting for
Gazebo Sim. Excellent teaching structure: `robot_core.xacro`,
`inertial_macros.xacro`, and separate files per sensor. **No license file** —
fine to read and learn from, ask before redistributing. ~50 KB.

**`romi_ros1`** — the Romi description from `charlie51135/robot-sim`, the repo
behind the ROS Noetic Romi stack. Includes a 9 MB scanned chassis STL, lidar and
camera xacros, and `libgazebo_ros_control`. **No license file.** Fetch this if
you want the real chassis geometry to drop into `romi_description`; otherwise
the primitives version is faster and cleaner. ~17 MB.

### FRC and FTC

**`frc_swerve_roboeagles`** — FRC Team 4828's ROS 2 swerve description. Four
modules, each an axle joint plus a wheel joint, plus `ros2_control` interfaces.
The only ROS 2 FRC swerve URDF I found. Apache-2.0, last touched January 2023.
The chassis STL is a 25 MB export straight from CAD, which will hurt Gazebo's
frame rate — decimate it before doing anything serious. ~29 MB.

**`frc_varveropoulos`** — from `LeonidasVarveropoulos/robot-frc`, a ROS 1 Melodic
FRC stack. Two descriptions: a differential-drive `robot.urdf.xacro` and a
`swerve_robot.urdf.xacro`. Useful mainly as a second opinion on how to lay out a
swerve module. **No license file.** ~17 MB (11 MB base STL). ~2020.

**`frc_uwreact`** — UW REACT's 2019 FRC robot, from the team behind
`frc_control` (a ROS/`ros_control` hardware interface for the roboRIO). Primitives
only, no meshes, clean `parameters.xacro` separation, and a `gazebo.xacro` that
loads their own `libfrc_robot_sim.so`. ROS 1 Melodic, BSD-3-Clause, archived
2019. The most professionally-written FRC description of the three, and the
smallest. ~100 KB.

**`ftcsim`** — from **OSRF themselves**: FTC and FRC arena models from the 2013
season, two FTC robots, game pieces (frisbees, rings, the FTC tower). SDF 1.4,
Gazebo Classic era, Apache-2.0. It will not load as-is in modern Gazebo — the
SDF needs a version bump and the meshes are inch-scaled with `<scale>0.0254</scale>`
— but the arena models are the only official FIRST field geometry that exists in
a simulator format, and worth converting. ~31 MB.

---

## Tools

### `tools/urdf_check.py`

Sanity-checks a URDF without ROS installed. Catches the things that cost an
afternoon: multiple root links, cycles in the joint tree, missing `<inertial>`
blocks, inertia tensors that violate the triangle inequality, `package://` mesh
references pointing at files that aren't there, non-unit joint axes. Also reports
whether a model uses Gazebo Classic, Ignition-era, or Gazebo Sim plugin names,
which is the usual reason a downloaded model silently does nothing.

```bash
python3 tools/urdf_check.py models/                     # walk everything
python3 tools/urdf_check.py --tree models/romi_description/urdf/romi.urdf
```

xacro files are expanded first if `xacro` is on your PATH; otherwise they're
skipped with a count at the end. Source your ROS 2 `setup.bash` to check those.

### `fetch_models.sh`

```bash
./fetch_models.sh --list                 # what's available and how big
./fetch_models.sh --light                # mesh-free models only
./fetch_models.sh linorobot2 sam_bot     # named models
./fetch_models.sh --force                # refetch over existing
```

Each model is a sparse checkout of one directory at a pinned commit, with the
upstream LICENSE and an `UPSTREAM.txt` recording where it came from. Re-running
skips anything already present.

---

## Running a model

The two launch files in `romi_description` take a `model:=` argument and work
with any URDF or xacro in the collection, not just the Romi.

```bash
# RViz only — fast loop for checking axes, origins, missing meshes
ros2 launch romi_description display.launch.py \
  model:=$PWD/models/linorobot2/linorobot2_description/urdf/robots/2wd.urdf.xacro

# Gazebo Sim + bridge
ros2 launch romi_description gz.launch.py
ros2 launch romi_description gz.launch.py rviz:=true

ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Put `romi_description` in a colcon workspace `src/` and build it, or symlink it
in. The other fetched models are already ament packages and can be built the
same way.

---

## Working on this repo

```bash
make help          # every target
make fetch-light   # 4 mesh-free models, ~0.5 MB
make fetch         # everything, ~180 MB
make check         # validate all descriptions, no ROS needed
make build         # colcon build --base-paths models
```

Only `models/romi_description/` is committed. Everything else under `models/` is
gitignored — it is fetched from upstream at a pinned commit and should never be
edited in place or checked in. `LICENSE` covers the authored files only; fetched
descriptions carry their own.

If you don't have ROS 2 Jazzy and Gazebo Harmonic locally:

```bash
make docker-build
xhost +local:docker     # Linux, once per session, for GUI
make docker-shell
```

`docker/Dockerfile` pulls `ros:jazzy-ros-base` and adds `ros_gz`,
`gz_ros2_control`, `diff_drive_controller`, xacro, RViz, and teleop. The repo
mounts at `/workspace` as a non-root user matching your UID, so nothing comes
back owned by root. This image has not been built and run yet — the container
these files were written in had no Docker and no network access to the registry.

`CLAUDE.md` records the conventions worth knowing before editing: why the Romi
URDFs are plain XML rather than xacro, how inertia tensors are derived, and the
authored-vs-fetched rule.

---

## Two things that will bite you

**Plugin generations.** Gazebo Classic (`libgazebo_ros_*`), Ignition
(`ignition-gazebo-*`), and Gazebo Sim (`gz-sim-*`) use different plugin names for
the same functionality. A model built for one loads without error in another and
then just sits there. `urdf_check.py` tells you which generation a file targets.

**`cmd_vel` message type.** Gazebo Harmonic's `DiffDrive` accepts
`gz.msgs.Twist`; ROS 2 Jazzy's `diff_drive_controller` moved to
`TwistStamped`. If the robot ignores your teleop, this is usually why — check
what the bridge is actually publishing before you go looking at the URDF.
