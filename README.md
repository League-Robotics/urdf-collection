# Robot model collection

Thirty robot and field models, converted into one uniform Gazebo model database
and grouped by how usable each one actually is. Every model is a directory —
`model.config`, `model.sdf`, `meshes/` — addressable as `model://<name>`.

```
models/
  1-drives/           5   spawn and drive, nothing to edit
  2-needs-plugin/     9   one generated DiffDrive block away from driving
  3-needs-work/       8   missing caster, swerve, unreadable geometry, dead plugins
  4-geometry-only/    8   fields and game pieces (correct), plus 2 dead-plugin robots
```

Each tier directory has a `README.md` naming its models and what is wrong with
them. Start with [`models/1-drives`](models/1-drives/README.md).

**Gazebo scans the directories on `GZ_SIM_RESOURCE_PATH` one level deep — it
does not recurse.** So `models/` alone resolves nothing now; list the tiers:

```bash
export GZ_SIM_RESOURCE_PATH=$(printf '%s:' "$PWD"/models/*/ | sed 's/:$//')
gz sim -r empty.sdf                          # then drag a model in from the GUI
```

Model names are unchanged, so nothing that already referenced one needs editing:

```xml
<include><uri>model://turtlebot4_standard</uri></include>
```

Nothing to fetch, nothing to build. `models/` is committed.

---

## Layout

Every model is the same shape, so tooling can walk the collection blind:

```
models/3-needs-work/turtlebot4_standard/
  model.config      Gazebo model metadata: name, SDF version, description
  model.sdf         ready to spawn; meshes referenced as model://<name>/meshes/...
  urdf/             the expanded URDF the SDF was converted from
  meshes/           flat, deduplicated, decimated
  config/           controller YAML, where upstream had one
  LICENSE           upstream licence, where upstream had one
  UPSTREAM.md       repo, commit, and every change the build made
```

`model.sdf` is what Gazebo loads. `urdf/` is kept because it is what ROS 2's
`robot_state_publisher` wants, and because it is the more readable of the two.

**`model.sdf` will have fewer links than `urdf/`.** sdformat lumps fixed-joint
children into their parent and preserves the names as `<frame>` entries. That is
what Gazebo does to a URDF anyway; `urdf/` keeps the unlumped tree if you want to
read the structure.

---

## The catalogue

| Model | What it is | Licence | Upstream |
|---|---|---|---|
| **Written for this collection** ||||
| `romi` | Pololu Romi 32U4 | BSD-3-Clause | authored here |
| `romi_ros2_control` | Pololu Romi 32U4 (ros2_control) | BSD-3-Clause | authored here |
| **Differential drive, ROS 2 + Gazebo Sim** ||||
| `andino` | Ekumen Andino | BSD-3-Clause | Ekumen-OS/andino |
| `linorobot2_2wd` | linorobot2 2WD | Apache-2.0 | linorobot/linorobot2 |
| `linorobot2_4wd` | linorobot2 4WD | Apache-2.0 | linorobot/linorobot2 |
| `linorobot2_mecanum` | linorobot2 mecanum | Apache-2.0 | linorobot/linorobot2 |
| `linorobot2_vattenkar` | linorobot2 vattenkar | Apache-2.0 | linorobot/linorobot2 |
| `rosbot` | Husarion ROSbot 2R | Apache-2.0 | husarion/rosbot_ros |
| `rosbot_xl` | Husarion ROSbot XL | Apache-2.0 | husarion/rosbot_ros |
| `turtlebot3_burger` | TurtleBot3 Burger | Apache-2.0 | ROBOTIS-GIT/turtlebot3 |
| `turtlebot3_waffle` | TurtleBot3 Waffle | Apache-2.0 | ROBOTIS-GIT/turtlebot3 |
| `turtlebot3_waffle_pi` | TurtleBot3 Waffle Pi | Apache-2.0 | ROBOTIS-GIT/turtlebot3 |
| `turtlebot4_lite` | TurtleBot4 Lite | Apache-2.0 | turtlebot/turtlebot4 |
| `turtlebot4_standard` | TurtleBot4 Standard | Apache-2.0 | turtlebot/turtlebot4 |
| `sam_bot` | Nav2 tutorial robot | Apache-2.0 | ros-navigation/navigation2_tutorials |
| `diffbot` | ros2_control example 2 | Apache-2.0 | ros-controls/ros2_control_demos |
| **Gazebo Classic era — geometry loads, plugins do not** ||||
| `articubot_one` | Articulated Robotics build-along | none stated | joshnewans/articubot_one |
| `romi_ros1` | Romi, ROS 1 Noetic, scanned chassis | none stated | charlie51135/robot-sim |
| **FRC** ||||
| `frc_swerve_roboeagles` | Team 4828 swerve, ros2_control | Apache-2.0 | RoboEagles4828/ros2-swerve-controller |
| `patribots` | Team 4738 swerve with turret shooter, full CAD | none stated | local Onshape export |
| `frc_varveropoulos_diff` | FRC differential drive | none stated | LeonidasVarveropoulos/robot-frc |
| `frc_varveropoulos_swerve` | FRC swerve | none stated | LeonidasVarveropoulos/robot-frc |
| `frc_uwreact_2019` | UW REACT 2019, primitives only | BSD-3-Clause | uwreact/uwreact_robot |
| **FTC / FRC field models (2013 season, from OSRF)** ||||
| `ftc_robot`, `ftc_robot2` | Two FTC robots | Apache-2.0 | osrf/ftcsim |
| `ftc_arena_2013` | FTC field | Apache-2.0 | osrf/ftcsim |
| `frc_arena_2013` | FRC field | Apache-2.0 | osrf/ftcsim |
| `ftc_tower` | Field element | Apache-2.0 | osrf/ftcsim |
| `ftc_frisbee` | Ultimate Ascent disc | Apache-2.0 | osrf/ftcsim |
| `ftc_red_ring`, `ftc_blue_ring` | Game pieces | Apache-2.0 | osrf/ftcsim |

Where a model says "none stated", upstream shipped no licence file — fine to
read and learn from, ask before redistributing.

Each model's `UPSTREAM.md` records its exact commit and every change the build
made to it.

---

## What the build actually did

`models/` is generated by `tools/build_collection.py` from pinned upstream
checkouts. The conversions are worth knowing about, because a few of them
changed the models rather than just repackaging them.

**xacro was expanded away.** Everything is plain URDF plus SDF now. Six upstream
packages the descriptions `$(find)` but do not ship — `irobot_create_description`
and `irobot_create_control` for the TurtleBot4's Create 3 base,
`husarion_components_description` and `depthai_descriptions` for the ROSbot's
sensors, `ros2_control_demo_description` for diffbot — were fetched and baked in.
None of them are needed to use the collection.

**Meshes: 189 MB → 43 MB.** 42 meshes decimated, 4 replaced by convex hulls, 33
left byte-for-byte alone. Decimation picks the most aggressive reduction that
keeps *both* a sampled surface error and the bounding box inside budget, rather
than a fixed ratio. Both constraints are needed: the surface metric is a 95th
percentile, so it barely moves when decimation eats one thin protrusion, and the
TurtleBot3 burger base and the FTC chassis each lose a mast without the bounding
box check. Every processed mesh is then re-read and compared with its source —
across all 85 built meshes the median bounding-box difference is 0.04% and the
worst is 1.9%.

**COLLADA became glTF.** `.dae` meshes are re-encoded to `.glb`. trimesh writes
COLLADA at roughly 2.6x the bytes per face it reads, so decimating a `.dae` and
writing it back *grew* the file; glTF binary is compact, carries the material,
and handles multi-geometry scenes that trimesh cannot write back to `.dae` at
all. Verified to load in Gazebo Sim 8, as visual and as collision geometry.

**Four collision meshes were replaced by convex hulls** — the TurtleBot4 shell
and the ROS 1 Romi's chassis and two wheels. This is opt-in per mesh in
`tools/catalog.py`, never inferred, because a hull is right for a closed
robot-body shell and quietly wrong for anything a robot drives inside of or
reaches into. Hulling the 2013 arena would fill the field in solid; hulling an
FTC chassis would seal the intake. Volume heuristics cannot tell those apart —
every one of these CAD exports is non-watertight and has no usable volume.

**Four things that stopped a model loading were fixed**, each recorded in the
model's `UPSTREAM.md`:

- `ftc_frisbee`'s inertia tensor was not physically possible — `ixx + iyy` was
  less than `izz`, so no rigid body has it, and Gazebo refused to load the model
  at all. Recomputed as a solid cylinder from the mesh's own dimensions.
- `linorobot2_vattenkar` mounts two lidars from a macro that hard-codes the
  sensor name, and sdformat rejects duplicate sensor names outright. The
  duplicates are renamed.
- `linorobot2_vattenkar` also passed a `wheel_torque` argument that the
  `diff_drive_controller` macro does not accept at this commit.
- `frc_uwreact_2019` uses URDF `<mimic>` joints, which sdformat turns into
  `gearbox` joints. That is a genuine kinematic loop and DART refuses to build
  the model at all. The generated gearbox joints are dropped from the SDF; the
  URDF keeps its `<mimic>` tags, which is what ros2_control reads. The coupling
  needed a Gazebo Classic plugin that is unavailable for Harmonic regardless.

**Generated SDF had its XML namespaces repaired.** `gz sdf -p` emits attributes
like `ns0:expressed_in` without ever declaring the prefix, which makes its own
output ill-formed XML — Gazebo's lenient reader accepts it, every strict parser
does not.

---

## Validation

```bash
python3 tools/urdf_check.py models/      # static checks, stdlib only, no ROS
python3 tools/gz_smoke.py                # load each model in a headless Gazebo
```

`urdf_check.py` catches multiple root links, cycles in the joint tree, missing
`<inertial>`, inertia tensors that violate the triangle inequality, mesh
references pointing at files that are not there, and which Gazebo plugin
generation a file targets. It has no dependencies outside the standard library
and imports no ROS package, so it runs in CI and on a laptop with no ROS
installed.

`gz_smoke.py` is the one that matters: it spawns each model into an empty world,
steps physics, and reports what Gazebo said. It needs the `gz` CLI. Warnings are
ignored — sdformat emits them freely for extension elements that load fine — and
models that name an uninstallable Gazebo Classic plugin are reported separately
from models that fail.

As of the last run, on Gazebo Sim 8.14.0 (Harmonic):

- **30/30 models load and simulate.** Eight of them name a plugin that is not
  installed here — Gazebo Classic shared objects, ftcsim's own `libFTC.so`, and
  `gz_ros2_control` (which ships with ROS 2, not with Gazebo). Those models load
  their geometry and simulate; they just cannot actuate.
- `urdf_check.py` reports **no errors** and 14 warnings, all of them links with
  geometry but no `<inertial>`. `sam_bot`'s is a real bug in the Nav2 tutorial
  and a decent first exercise; the rest are static field models, where it does
  not matter.

Nothing beyond this has been run. ROS 2 integration, `ros2_control` actually
driving a model, and teleop are all untested here.

---

## Regenerating

Only needed if you change the catalogue or move an upstream pin.

```bash
make list        # what is catalogued
make fetch       # re-checkout pinned upstream sources into .sources/
make build       # regenerate models/
make rebuild     # both
make check       # validate
```

Needs `git`, `xacro`, `trimesh`, `fast-simplification`, `scipy` and the `gz`
CLI. `--build` degrades gracefully: without `gz` the URDF is still written and
the SDF skipped, without trimesh the meshes are copied verbatim.

`.sources/` is gitignored and disposable. `make clean` removes it.

To add a model, append to `MODELS` in `tools/catalog.py` and rebuild. See
`CLAUDE.md` for the conventions.

---

## Two things that will bite you

**Plugin generations.** Gazebo Classic (`libgazebo_ros_*`), Ignition
(`ignition-gazebo-*`) and Gazebo Sim (`gz-sim-*`) use different plugin names for
the same functionality. A model built for one loads without error in another and
then just sits there. `articubot_one`, `romi_ros1` and the `ftc_*` models are
Classic-era: their geometry loads and simulates, but nothing actuates until the
plugin blocks are ported. `urdf_check.py` reports which generation a file
targets.

**`cmd_vel` message type.** Gazebo Harmonic's `DiffDrive` accepts
`gz.msgs.Twist`; ROS 2 Jazzy's `diff_drive_controller` moved to `TwistStamped`.
If a robot ignores your teleop, this is usually why — check what the bridge is
publishing before you go looking at the model.

---

## Licensing

`LICENSE` at the repo root covers the authored files: `src/romi_description/`
and `tools/`. Every converted model carries its own upstream licence and
provenance in its directory. Three upstream projects ship no licence file at
all, noted as such in the table above and in their `UPSTREAM.md`.
