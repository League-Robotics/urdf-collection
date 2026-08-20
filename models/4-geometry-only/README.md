# Tier 4 — geometry only

Nothing here drives, and for most of it that is correct.

## Field models and game pieces

`frc_arena_2013`, `ftc_arena_2013`, `ftc_tower`, `ftc_frisbee`, `ftc_red_ring`,
`ftc_blue_ring`

These are **scenery**, not robots. They have no drivetrain because they should
not have one. Load them as the environment a real robot drives around in — the
FRC and FTC arenas are arguably the most useful thing in the whole collection,
since a drivable robot needs somewhere to drive.

```xml
<include><uri>model://ftc_arena_2013</uri></include>
```

## Two robots with dead plugins

`ftc_robot`, `ftc_robot2`

These are robots, but they actuate through `libFTC.so` from OSRF's 2013
`ftcsim`, which was never built for anything past Gazebo Classic. Geometry loads
and simulates correctly; nothing moves and nothing will until the plugin is
ported.

They do have wheel joints, so in principle they could get the tier-2 treatment —
but `tools/gz_add_diffdrive.py` does not recognise their joint naming, so it
would be a hand-written block.
