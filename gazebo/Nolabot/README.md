# Nolabot

A two-tank Gazebo scenario built on the collection's `romi` model: a
player-driven tank on a gamepad, a hostile tank that hunts and shoots at it, and
a textured rolling-terrain world with climbable hills and a distant mountain
range.

Runs on `buzzkill` (Gazebo Jetty / `gz-sim 10`, ROS 2 Lyrical). Physics is
identical to the stock `romi`: every tank addition is visual-only.

```bash
./install.sh                                                    # onto a sim host
/opt/gazebo/sim-up /opt/gazebo/worlds/fleet_romi.sdf romi_tank diff
```

Then connect to `vnc://buzzkill:5901`.

---

## Controls

| Control | Action |
|---|---|
| Left stick | Drive (arcade: vertical drives, horizontal turns) |
| **B** | Fire — shell out of the muzzle, level, ~15 m/s |
| **LB** | Boost up — vertical hop, ~0.47 m |
| **RB** | Boost forward — dash along the barrel, ~2.3 m |

F310 in XInput mode: `A=0 B=1 X=2 Y=3 LB=4 RB=5`.

---

## What is here

```
worlds/fleet_romi.sdf        the world: terrain, mountains, both tanks
models/romi_tank/            player, olive drab, drives /cmd_vel
models/romi_tank_red/        hostile, rust red, drives /enemy/cmd_vel
media/textures/
  ground_albedo.png          seamless concrete/aggregate, 4 m per tile
  ground_normal.png          matching normal map
  terrain_height.png         drivable heightmap, 100 m, 1025x1025
  mountains_height.png       distant scenery heightmap, visual only
nodes/sim_boost.py           player: hop, dash, gun
nodes/enemy_ai.py            hostile: track, hold standoff, fire
tools/make_ground.py         regenerates the ground texture + normal map
tools/make_terrain.py        regenerates both heightmaps
tools/make_tank.py           regenerates both tank models from `romi`
sim-up                       brings the whole stack up
install.sh                   copies this tree onto a sim host
```

Regenerating assets (each writes into the current directory):

```bash
cd tools
python3 make_ground.py
python3 make_terrain.py                       # prints the SDF <size> z to use
ROMI_SRC=../../../models/1-drives/romi TANK_OUT=../models python3 make_tank.py
```

`make_terrain.py` prints the exact `<size>` z component and spawn z for the
world. **Re-read them whenever the terrain changes** — a stale value either
buries the robot or drops it.

---

## Design notes worth keeping

### The tank bodywork is visual-only, on purpose

No `<collision>`, no `<inertial>` change. Mass, inertia and contact geometry stay
identical to stock `romi`, so the measured numbers below remain valid. Adding
hull collision boxes would change how it rides the terrain and invalidate all of
them.

### The terrain is sized by the robot, not by taste

The Romi has 3.5 cm wheels on a 14 cm wheelbase.

An early version constrained the terrain by *inter-sample height step vs wheel
radius*. That is the **wrong test**: a heightmap is triangulated, so the
difference between adjacent samples is a **ramp**, not a step. Step-vs-radius
applies to a discontinuity like a curb. The real limits are traction
(`tan(slope) < mu`, so 45° at mu=1) and torque. Using the step rule capped the
terrain near 6° and made metre-scale hills impossible.

| Property | Value |
|---|---|
| Arena | 100 m × 100 m, 1025² samples (9.8 cm spacing) |
| Total relief | 3.15 m |
| Climbable mountains | 5 cosine domes, up to 2.25 m |
| Worst slope | 23.3° (slip limit at mu=1 is 45°) |

Cosine domes specifically: they have zero height **and** zero slope at the rim,
so they blend in with no lip to catch a wheel.

**The arena is 100 m because Gazebo bounds heightmap collision with a vertical
skirt at the perimeter.** The edge is a hard wall regardless of how gently the
height tapers — measured: at a 40 m arena the robot drove to x=19.98 and stopped
dead. At 100 m that wall is 50 m out, and doubles as containment.

### Gazebo reads heightmaps with y inverted

Every mountain came out mirrored: the dome written at (26, 20) was physically at
(26, −20). Verified by dropping the robot on each coordinate. `make_terrain.py`
flips the image at generation so its `MOUNTAINS` table means literal world
coordinates.

### Ground texture is tiled, so it has to be seamless

A gz `<plane>` visual maps its texture 0..1 across the whole plane, so texturing
one 40 m plane smears a 1024 px image over 40 m (~26 px/m). The heightmap's
`<texture><size>` gives native repeat at **4 m per tile — 256 px/m**. Any
discontinuity at the tile edge would show as a grid across the floor, hence the
generator's 3×3-lattice-then-crop trick.

Three attempts to get the texture right, for the record: averaging the noise
octaves regressed everything to mid-grey (blank paper); `autocontrast`
overcorrected by stretching on outliers (harsh dark blobs, like mould); a
percentile stretch into a mid-tone band plus per-pixel aggregate grain is what
works.

### Distant mountains: ridged only at coarse scales

Pure smooth noise looks like sand dunes. Pure *ridged* noise carried to fine
octaves amplifies the noise lattice into a regular chevron corrugation that
reads as washboard metal. The blend — ridged at coarse scales, smooth noise for
detail, plus a low-frequency directional term so height varies by bearing — is
what reads as a mountain range rather than a bowl around the robot.

They are **visual only, no `<collision>` anywhere**, sunk 14 m and masked flat
inside 30% of the radius so they cannot intrude on the play area.

### The enemy must not share `/cmd_vel`

`romi`'s DiffDrive plugin hardcodes `<topic>/cmd_vel</topic>`. Copying the model
as-is means the player's sticks drive **both** tanks at once. `make_tank.py`
rewrites `topic` and `odom_topic` per variant.

The same class of bug, one scope up, once took down a real robot: this host's
teleop publishing centred-stick zeros onto the fleet-wide `/cmd_vel` on DDS
domain 42 — the topic `baldur`'s `revhub` consumes — made the physical robot
stutter. **The sim publishes `/sim/cmd_vel`, never the bare name.**

### Pose comes from a PosePublisher, not odometry or the IMU

Both aiming and the gun need ground-truth world pose. Sources tried:

* **`/odom`** — no. DiffDrive odometry integrates wheel rotation from the start
  pose: it ignores teleports and drifts with wheel slip, which this terrain
  causes constantly. Measured **20.9° of heading error**, which made the forward
  dash fire noticeably off to one side.
* **`/world/<w>/pose/info` bridged as `TFMessage`** — no. The bridge emits
  **empty frame ids**, so nothing matches the model and yaw silently stayed at
  its `0.0` default, firing every dash along world +x. A *precisely* 180° error
  is the signature of a stuck-at-zero heading, not of bad trigonometry.
* **the model's IMU** — orientation only, useless for the gun. Note an `imu`
  sensor produces **no topic at all** unless `gz-sim-imu-system` is loaded in the
  world.
* **`gz-sim-pose-publisher-system` on the model** — yes. Verified to match
  `/world/<w>/pose/info` exactly, and gives position as well as orientation.

### Shells: gravity off and no collision

`EntityFactory.relative_to` is **not honoured** by the create service — shells
spawned ~10 m from the tank. They are therefore spawned in world coordinates at
the body-frame muzzle offset rotated by yaw; that measures **0.210 m** from the
tank centre, exactly `muzzle_x`.

Holding barrel height took two changes, not one. Under gravity the shell dropped
to the ground within a fraction of a second. With gravity off it would graze a
terrain slope, get deflected upward, and climb forever with nothing to pull it
back — measured z 0.99 → 6.42 m over 45 m. Removing `<collision>` as well makes
it a tracer that holds height exactly: **sag +0.0000 m over 45–50 m of flight**.

**Trade-off:** shells pass *through* terrain, mountains and tanks. This is a
tank that shoots at you, not one that can hit you. Restore the `<collision>`
block and `<gravity>true</gravity>` in the shell SDF for ballistic rounds that
impact, at the cost of level flight.

### Speed is capped by the wheel joints, not the teleop

`romi`'s wheel joints carry `velocity: 15.708` rad/s. At a 0.035 m wheel radius
that is a hard ceiling of **0.55 m/s** regardless of what is commanded:

```
commanded 0.45 m/s -> 0.43 m/s achieved   (tracks the command)
commanded 1.30 m/s -> 0.49 m/s achieved   (hard against the ceiling)
```

Commanding nearly 3× more produced 14% more speed. Set the teleop's `max_linear`
to **0.45** — anything higher clips the top of stick travel and destroys
proportional control, which feels like sluggish, unresponsive steering. It also
happens to match a real Romi's ~0.5 m/s.

---

## Operational traps

These cost real debugging time on this scenario.

**`gz sim` is a wrapper.** The processes are `gz-sim-main` and
`gz-sim-gui-client`, so `pkill -f "gz sim"` matches **nothing** and you silently
accumulate servers that all answer the same gz-transport topics — spawns land in
one world while you read poses from another. Count with `pgrep -af gz-sim-main`.

**gz-transport does not cross Unix accounts here.** A bridge running as one user
publishes into a namespace a simulator owned by another user never sees. The
joystick reaches ROS fine and then dies at the bridge. `sim-up` runs every
component as `ros`.

**Those processes are `ros`-owned, so kills need `sudo`** or they fail
*silently*, leaving the old sim running.

**`pkill -f <pattern>` over SSH matches the SSH shell's own command line** and
kills the session before it reaches the target. Put the pattern in a script file.

**Camera `FOLLOW` alone does not move the camera** — it keeps whatever pose the
default view had. Call `/gui/move_to` first, *then* apply tracking. In Jetty
tracking is a `/gui/track` **topic** carrying `gz.msgs.CameraTrack`, not a
service; `track_mode: 2` is FOLLOW, whose offset is in the robot frame.

**Check whether the sim is paused before debugging "it will not move".** A
restarted server can come up paused; the tank then sits at exactly its spawn
pose without even settling onto the terrain, while the bridge looks perfectly
healthy.

```bash
gz topic -e -t /world/romi_world/stats -n 1 | grep paused
gz service -s /world/romi_world/control --reqtype gz.msgs.WorldControl \
  --reptype gz.msgs.Boolean --req 'pause: false'
```

**Protobuf text output omits fields at their default,** so a coordinate that is
exactly 0 does not appear. Any pose parser must treat absence as 0.0 rather than
crash — and `gz topic -e -n 1` takes a few hundred ms to return, which is long
enough for a 9 m/s shell to travel metres. That lag will mislead any test of a
fast-moving object; drop the muzzle speed to 0 to measure a spawn point.

---

## Provenance

Derived from `models/1-drives/romi` in this collection (Pololu Romi 32U4,
BSD-3-Clause, authored for the collection). The tank bodywork, terrain,
textures, nodes and tooling here are new. Gazebo asset conventions follow
`roles/gazebo` in the `ros-deploy` repo, which owns `/opt/gazebo` on the sim
host.
