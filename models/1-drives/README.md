# Tier 1 — drives as shipped

Spawn and drive. Nothing to edit. Each declares a working Gazebo drive system.

| Model | Drive system | Travelled | Command topic |
|---|---|---|---|
| `romi` | DiffDrive | 2.13 m | `/cmd_vel` |
| `linorobot2_2wd` | DiffDrive | 2.38 m | `/cmd_vel` |
| `linorobot2_4wd` | DiffDrive | 2.41 m | `/cmd_vel` |
| `linorobot2_vattenkar` | DiffDrive | 2.42 m | `/cmd_vel` |
| `linorobot2_mecanum` | MecanumDrive | 2.35 m | `/cmd_vel` |
| `patribots` | swerve: 8 joint controllers | 2.06 m | per-joint (see below) |

"Travelled" is measured, not claimed: spawned on a ground plane, commanded
`linear.x = 0.6 m/s` for four seconds, world pose read before and after
(`tools/gz_drive.py`, Gazebo Jetty / gz-sim 10.4.0, 2026-08-19). The patribots
figure is from its own harness (no Twist plugin to give `gz_drive.py`):
0.5 m/s commanded through the full ROS chain on buzzkill, 2026-08-23; it also
strafed 1.44 m and spun 3.17 rad in place the same day.

**`patribots` is the one asterisk in "nothing to edit":** the model's joints
are all actuated (four position-controlled steer, four velocity-controlled
drive — swerve, so there is no single `/cmd_vel` plugin to declare), but the
(vx, vy, ω) → 8-command mixing runs OUTSIDE the model. The `ros-deploy` repo
deploys the `twist_to_swerve` mixer + bridge as services on the sim host, where
this robot IS spawn-and-drive via `/sim/swerve/cmd_vel`; anywhere else you
bring your own mixer. Topics and module constants: the model's `UPSTREAM.md`.

## Two things that will bite you

**All five listen on bare `/cmd_vel`.** Put two in one world and a single teleop
drives both. Give each an explicit `<topic>` before spawning a second robot.

**`linorobot2_vattenkar` declares `<model name='linorobot2_2wd'>`** — a
copy-paste error in the conversion. Spawn it without `-name` and you get a
silent name clash with the real `linorobot2_2wd`.
