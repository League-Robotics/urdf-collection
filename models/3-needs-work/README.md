# Tier 3 — needs real work

These load and simulate, but making them drive is a job, not an edit. Each is
blocked for its own reason.

| Model | What is actually wrong |
|---|---|
| `diffbot` | **No caster.** Three links total: a base and two wheels, nothing else touching the ground. The base drags and it manages 0.09 m. It is a `ros2_control` teaching example that was never run against physics. Add a caster link and it moves to tier 2. |
| `turtlebot4_standard` | Wheel joint origins are `0 0 0` — the offsets live in nested frames, so wheel separation is not directly readable. Plus 11 Gazebo Classic plugins for the Create 3 base. |
| `turtlebot4_lite` | Same as `turtlebot4_standard`. |
| `romi_ros1` | Wheel collision is a mesh, not a cylinder, so there is no radius to read. ROS 1 Noetic era, Classic laser plugin. |
| `frc_varveropoulos_diff` | Three joints, none recognisable as a left/right wheel pair. Needs reading before anything else. |
| `frc_swerve_roboeagles` | Swerve: four drive joints plus four steering joints. No single Gazebo system does this — needs per-module control. The escape route exists now: `patribots` (tier 1) got exactly that treatment — per-joint controllers in the model, mixing in an external node — and is the template to copy. |
| `frc_varveropoulos_swerve` | Swerve, same problem. |
| `frc_uwreact_2019` | Its URDF `<mimic>` joints became `gearbox` joints, which DART refuses as a kinematic loop, so the conversion dropped them. Actuation needs `libfrc_robot_sim.so`, which does not exist for Jetty. |

The cheapest win here is `diffbot` — one caster link.

The swerve models are the expensive ones and are worth treating as a project of
their own rather than a fix.
