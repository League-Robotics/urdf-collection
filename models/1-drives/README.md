# Tier 1 — drives as shipped

Spawn and drive. Nothing to edit. Each declares a working Gazebo drive system.

| Model | Drive system | Travelled | Command topic |
|---|---|---|---|
| `romi` | DiffDrive | 2.13 m | `/cmd_vel` |
| `linorobot2_2wd` | DiffDrive | 2.38 m | `/cmd_vel` |
| `linorobot2_4wd` | DiffDrive | 2.41 m | `/cmd_vel` |
| `linorobot2_vattenkar` | DiffDrive | 2.42 m | `/cmd_vel` |
| `linorobot2_mecanum` | MecanumDrive | 2.35 m | `/cmd_vel` |

"Travelled" is measured, not claimed: spawned on a ground plane, commanded
`linear.x = 0.6 m/s` for four seconds, world pose read before and after
(`tools/gz_drive.py`, Gazebo Jetty / gz-sim 10.4.0, 2026-08-19).

## Two things that will bite you

**All five listen on bare `/cmd_vel`.** Put two in one world and a single teleop
drives both. Give each an explicit `<topic>` before spawning a second robot.

**`linorobot2_vattenkar` declares `<model name='linorobot2_2wd'>`** — a
copy-paste error in the conversion. Spawn it without `-name` and you get a
silent name clash with the real `linorobot2_2wd`.
