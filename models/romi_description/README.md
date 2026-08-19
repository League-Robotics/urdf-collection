# romi_description

URDF for the Pololu Romi 32U4 / Romi Robot Kit, written from published
dimensions rather than converted from CAD.

## Numbers and where they come from

| Quantity | Value | Source |
|---|---|---|
| Wheel diameter | 70 mm | Pololu 70×8 mm wheels; WPILib Romi docs |
| Track width | 141 mm | WPILib Romi docs |
| Chassis diameter | 165 mm (6.5 in) | Pololu Romi chassis |
| Wheel width | 8 mm | Pololu 70×8 mm wheels |
| Gear ratio | 120:1 | Romi kit mini plastic gearmotors |
| No-load speed | 150 RPM @ 4.5 V → 15.7 rad/s → 0.55 m/s | WPILib Romi docs |
| Stall torque | 0.1765 N·m (25 oz-in) | WPILib Romi docs |
| Encoder resolution | 12 CPR at motor → 1440 per wheel rev | WPILib Romi docs |
| IMU | LSM6DS33, 3-axis gyro + accel | Romi 32U4 control board |
| Total modelled mass | 0.551 kg | estimated, see below |

The clutch in these gearboxes slips below the rated stall torque, so treat
0.1765 N·m as a ceiling you will not reach.

## Files

```
urdf/romi.urdf               gz-sim DiffDrive plugin. Drives immediately.
urdf/romi_ros2_control.urdf  gz_ros2_control + diff_drive_controller.
config/romi_controllers.yaml Controller params for the ros2_control variant.
launch/display.launch.py     RViz + joint sliders, no physics.
launch/gz.launch.py          Gazebo Sim + ros_gz bridge.
rviz/romi.rviz               Minimal RViz config.
```

Both URDFs are plain XML, not xacro. There is not enough repetition in a
two-wheel robot to justify the indirection, and plain URDF means you can read
the actual numbers instead of chasing property definitions. If you start adding
sensor variants, convert then.

## Frames

`base_footprint` on the ground, `base_link` at wheel axle height (z = 0.035).
x forward, y left, z up. "Forward" is the Raspberry Pi USB / front caster side,
matching WPILib's convention so sim odometry signs agree with the real robot.

## What is deliberately simplified

- **Geometry is primitives.** A cylinder for the chassis, cylinders for wheels,
  spheres for casters. No battery holder, no motor clips, no board. The real
  chassis STL is available via `fetch_models.sh romi_ros1` if you want it, but a
  9 MB mesh buys you nothing for dynamics and costs you frame rate.
- **Casters are fixed spheres with µ = 0.01**, not free-spinning joints. This is
  the standard trick — a properly-jointed ball caster is a swivel plus a roll
  joint and it fights the solver. If the robot refuses to turn, the caster
  friction is the first thing to check.
- **Mass distribution is estimated.** 0.45 kg in the chassis covers the base
  plate, six AA cells, motors, and control board. Weigh yours and correct it if
  you care about acceleration matching.
- **Motor dynamics are not modelled.** The joint limits cap velocity and effort,
  but there is no back-EMF curve, no gearbox efficiency, no clutch slip. Real
  Romi acceleration will be worse than sim.
- **No lidar or camera sensor.** `sensor_mount_link` is an empty mount. Add a
  `<sensor>` block under a `<gazebo reference="sensor_mount_link">` tag, or copy
  one from `models/linorobot2/linorobot2_description/urdf/sensors/`.

## Calibrating against the real robot

The two numbers worth measuring rather than trusting:

1. **Effective wheel radius.** Drive a commanded 2.0 m straight, measure actual.
   Scale `wheel_radius` (or `*_wheel_radius_multiplier`) by the ratio.
2. **Effective track width.** Command ten full rotations in place, measure the
   error. Tire compliance and caster drag make the effective track width differ
   from the mechanical 141 mm, usually by a few percent.

Do the radius first; it feeds the rotation measurement.
