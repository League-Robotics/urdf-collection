# Patribots (FRC 4738)

FRC 4738 Patribots competition robot: four MK5n swerve modules, a turret
carrying a flywheel shooter with an adjustable hood, a spindexer, two indexer
rollers, and a folding roller intake. 56.8 kg, 0.55 m square wheelbase,
4-inch wheels.

## Provenance

- Upstream: Onshape CAD assembly, exported with onshape-to-robot and supplied
  locally. Not in `tools/catalog.py` — there is no upstream repository to pin,
  so this model is maintained by hand, unlike the rest of the collection.
- Licence:  none stated upstream — ask before redistributing

## Files

- `urdf/robot_assembly.urdf` — the raw export, untouched. 516 links: every
  fastener is its own link on a fixed joint.
- `urdf/robot_assembly_simplified.urdf` — the exporter's own "simplified"
  variant. **Known broken, kept only as provenance**: compounding the fixed
  transforms scrambled every articulated frame. Two of its four swerve steering
  joints are coincident, the modules span 10 cm instead of 55 cm, and the tree
  is Y-up. Do not build anything from it.
- `urdf/patribots.urdf` — generated from `robot_assembly.urdf` (see below),
  then hand-maintained. This is what `model.sdf` is converted from, and it is
  the file to edit: joint dynamics live in the joint elements, and the Gazebo
  actuation plugins live in a `<gazebo>` block at the bottom, which `gz sdf -p`
  copies into the model verbatim.
- `model.sdf` — `gz sdf -p` output from `urdf/patribots.urdf` (sdformat 1.12,
  regenerated on buzzkill's Gazebo Jetty 2026-08-23). sdformat lumps the 496
  fixed-joint children into their parents (19 links, 18 joints) and keeps every
  lumped name as a `<frame>` — the correct version of what the broken
  "simplified" export attempted.

## Changes made to the raw export (in `urdf/patribots.urdf`)

- Robot renamed `robot_assembly` → `patribots`; mesh URIs rewritten from
  `package://robot_assembly/` to `model://patribots/`.
- Eight joints shared a name with a link (`top_slider_left_and_right`,
  `shaft_mate*`, `mate_connector_*`). URDF allows that; SDF's frame graph does
  not (links, joints and lumped frames share one namespace). Those joints got a
  `_joint` suffix.
- `top_slider_left_and_right_1`, a revolute joint with limits [0, 0], became
  fixed. Its parent link was massless with no visuals — a phantom between two
  moving joints, which DART rejects — and the change lumps the extender's
  1.33 kg into it. Zero range means the articulation is unchanged.
- The export has no `<collision>` elements at all. Added by hand, measured
  from the meshes at zero joint angles:
  - a cylinder on each of the four wheel links (`part_7`, `part_7_1`,
    `part_9_2`, `part_9_3`): r = 0.0508 m, l = 0.045 m, on the link origin at
    z = ∓0.0189 (the drive-joint axis is the link z axis);
  - one box on `root` covering chassis frame + bumpers:
    0.862 × 0.849 × 0.122 m centred at (-0.344, 0.111, 0.255).
  The turret, intake, extender and rollers deliberately have no collision —
  hulling or boxing an intake seals it shut (see `tools/catalog.py` on why
  hulls are opt-in).
- Every articulated joint carries `<dynamics damping=...>` (the export had
  none, so unactuated joints swung freely forever). Values are order-of-
  magnitude judgements, not measurements: 0.1 steer, 0.01 wheels/rollers,
  0.5 turret, 0.1 hood, 1.0 intake, 0.2 spindexer, 0.001 flywheel, 50 climber.
- The exporter wrote `effort="1" velocity="1"` on every limited joint, three
  orders of magnitude under the real actuators — and it matters in sim, because
  Gazebo's velocity-mode servos respect the effort limit (measured: the climber
  crawled at 1 N / 50 N·s·m⁻¹ = 0.02 m/s). Raised to plausible values: turret
  20 N·m / 2 rad/s, hood 10 / 2, intake 30 N·m / 3 rad/s, climber 300 N /
  0.5 m/s. Not measured from the real robot — corrections of an obviously
  wrong export default, marked here so nobody mistakes them for data.

## Actuation (2026-08-23)

A `<gazebo>` block in `urdf/patribots.urdf` adds 16 plugins; all topics carry
`gz.msgs.Double` unless noted. Verified on Gazebo Jetty (gz-sim 10.4.0):
translate, strafe and rotate-in-place each tracked to within a few percent,
rotation drift at the wheelbase centre ~1 mm over 2.7 rad.

| Topic (`/model/patribots/...`) | Joint | Control |
|---|---|---|
| `front_left/steer/cmd_pos`  | `turn_mk5n_b_1__1` | position (velocity servo, 20 rad/s cap) |
| `front_right/steer/cmd_pos` | `turn_mk5n_b_1_`   | position, same |
| `rear_left/steer/cmd_pos`   | `turn_mk5n_a_2__1` | position, same |
| `rear_right/steer/cmd_pos`  | `turn_mk5n_a_2_`   | position, same |
| `front_left/drive/cmd_vel`  | `forward_and_backward_mk5n_b_1__1` | wheel velocity, rad/s |
| `front_right/drive/cmd_vel` | `forward_and_backward_mk5n_b_1_`   | wheel velocity |
| `rear_left/drive/cmd_vel`   | `forwards_and_backward_mk5n_a_2__1`| wheel velocity |
| `rear_right/drive/cmd_vel`  | `forwards_and_backward_mk5n_a_2_`  | wheel velocity |
| `turret/cmd_pos`   | `turret_turn_table` | position, [0, 6.14] rad |
| `hood/cmd_pos`     | `hood_arm_spinner`  | position, [-0.04, 0.40] rad |
| `intake/cmd_pos`   | `intake_rotate`     | position via **torque PID** (see below), [-2.14, 0] |
| `climber/cmd_pos`  | `top_slider_left_and_right_joint` | position, [0, 0.27] m |
| `flywheel/cmd_vel` | `flywheel_spinner`  | velocity, rad/s |
| `spindexer/cmd_vel`| `whole_spindexer_center` | velocity, rad/s |

Plus `gz-sim-odometry-publisher-system` (`/model/patribots/odometry`) and
`gz-sim-joint-state-publisher-system` (`/world/<world>/model/patribots/joint_state`).

- The intake is the one torque-PID controller: gravity presses the stowed
  intake against its upper stop, and DART's velocity servo cannot pull a joint
  off a limit it is being pressed into (commanded -0.5 moved exactly 0.000; the
  same command works in zero g). A torque PID has no such conflict. If another
  joint ever rests against a limit under load, expect the same and fix it the
  same way.
- Steer positions are joint angles, not headings. At steer 0 each wheel points
  along a CAD-frozen heading φ₀ (model frame, degrees): front-left
  `b_1__1` +127.13, front-right `b_1_` -11.33, rear-left `a_2__1` -140.11,
  rear-right `a_2_` -47.29. The robot's front (intake side) is **-x** in the
  model frame; the wheelbase centre is at (-0.344, +0.110), which is also what
  the CAD origin orbits when the robot spins.
- Swerve mixing — (vx, vy, ω) → 8 joint commands — deliberately does not live
  in this model: no stock Gazebo system does it. The `twist_to_swerve` node in
  the `ros-deploy` repo drives these topics from a single `Twist`; the tables
  it needs (module positions ±0.276 m from the wheelbase centre, φ₀ above,
  wheel radius 0.0508 m) all come from this file.

## Known limitations

- The model frame is the CAD origin, not the ground: wheel bottoms sit at
  z = 0.159 in model frame, so spawn it with a positive z and let it settle.
- The four intake/indexer rollers are damped but uncontrolled (cosmetic).
- Meshes are the raw CAD exports (93 MB), not decimated: the build pipeline's
  mesh processing was not applied since this model is outside `catalog.py`.
