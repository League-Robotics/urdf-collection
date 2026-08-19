# CLAUDE.md

Conventions for working in this repository.

## What this repo is

A catalogue of robot descriptions converted into a single, uniform Gazebo model
database. Every directory under `models/` is one spawnable model: `model.config`
+ `model.sdf` + `meshes/`, addressable as `model://<slug>`. Point
`GZ_SIM_RESOURCE_PATH` at `models/` and everything loads.

It is a comparison and teaching resource, not a robot stack. There is no
navigation, no perception, no hardware driver, no launch files and no simulation
harness here, and none should be added — Gazebo is run from a different repo.

## Hard rule: `models/` is generated

`models/` is **build output that happens to be committed**. It is produced
entirely by `tools/build_collection.py` from the pinned upstream checkouts in
`.sources/` (gitignored).

Never hand-edit anything under `models/`. The next build silently reverts it and
the diff looks like noise. To change a model, change the thing that generates
it:

- what gets built, its provenance, its blurb, which collision meshes get convex
  hulls → `tools/catalog.py`
- how it gets built → `tools/build_collection.py`
- the one authored description → `src/romi_description/`

Two categories of file exist, and the boundary matters:

- **`src/romi_description/`** — authored here, BSD-3-Clause, hand-maintained.
- **everything under `models/`** — generated. Upstream copyright applies to the
  converted output; each model carries its upstream `LICENSE` and an
  `UPSTREAM.md` recording repo, commit and build notes.

To add a model: append an entry to `MODELS` in `tools/catalog.py` (slug, group,
origin, kind, source path, title, blurb), add its upstream to `SOURCES` and
`CHECKOUTS` if new, then `make rebuild`. Always pin a full 40-character SHA,
never a branch or tag. Add a row to the table in `README.md` in the same commit.

## Editing romi_description

The URDFs in `src/romi_description/` are **plain XML, not xacro**, on purpose. A
two-wheel differential drive robot does not have enough repetition to justify
property indirection, and plain URDF keeps the real dimensions readable. Do not
convert them to xacro without being asked.

Every dimension traces to a published source — Pololu product data or the WPILib
Romi documentation — and the table in `src/romi_description/README.md` records
which. If you change a number, update that table in the same commit. If you add
a number with no source, say so explicitly in a comment rather than letting it
look measured.

Inertia tensors are computed from the primitive geometry, not guessed. If you
change a mass or a dimension, recompute the tensor; do not scale it by eye.
Standard forms:

- solid cylinder, axis z: `Izz = ½mr²`, `Ixx = Iyy = (1/12)m(3r² + h²)`
- solid sphere: `I = (2/5)mr²`
- solid box: `Ixx = (1/12)m(y² + z²)` and cyclic

The two variants must stay geometrically identical. `romi.urdf` and
`romi_ros2_control.urdf` differ only in how the wheels are actuated; a geometry
change to one goes into both. After editing either, run `make build` so the
generated `models/romi*` follow.

## Validation

Run before committing anything that touches a description:

```bash
python3 tools/urdf_check.py models/                       # static checks
python3 tools/gz_smoke.py                                 # actually load in Gazebo
python3 tools/urdf_check.py --tree src/romi_description/urdf/romi.urdf
```

`urdf_check.py` deliberately has **no dependencies outside the Python standard
library** and does not import any ROS package. That is what makes it runnable in
CI and on a student's laptop before they have ROS installed. Keep it that way.
If you need `xacro`, shell out to it and degrade gracefully when it is absent,
as the current code does.

`gz_smoke.py` is the one that catches what static checks cannot — a mesh Gazebo
refuses to parse, a plugin it cannot find. It needs the `gz` CLI and nothing
else.

Warnings in the checker are advisory; errors are not. A converted upstream model
producing warnings is expected and often the interesting part — `sam_bot` has
links with no `<inertial>`, and that finding is documented rather than fixed.

## The build, and what it is allowed to do

`build_collection.py` may **convert**, and may **simplify meshes**. It may not
quietly change what a model *is*.

- Mesh decimation picks the most aggressive reduction that satisfies **two**
  constraints, not a fixed ratio: a sampled surface error inside a measured
  budget, and a bounding box within `EXTENT_TOLERANCE` of the source. Both are
  needed. The surface metric is a 95th percentile, so it barely moves when
  decimation eats one thin protrusion — the bounding box does, and the
  TurtleBot3 burger base and the FTC chassis each lose a mast otherwise.
- Every processed mesh is re-read after writing and its bounding box compared
  with the source. That check exists because dropping a COLLADA scene-graph
  transform silently rotated the Create 3 body 90° and scaled it by 100, and
  nothing else noticed. Meshes that fail it are kept unprocessed and reported.
  When you touch mesh handling, watch that counter.
- Convex-hull collision proxies are **opt-in per mesh** in `catalog.py`, never
  inferred. A hull is right for a closed robot-body shell and quietly wrong for
  anything a robot drives inside of or reaches into — hulling the 2013 arena
  fills the field in solid; hulling an FTC chassis seals the intake. Volume
  heuristics cannot tell these apart, because every one of these CAD exports is
  non-watertight and has no usable volume.
- A source patch (there is currently one, for linorobot2's `vattenkar`) must be
  applied in `prepare_overlays()` and described in the model's `patched` field
  so it lands in `UPSTREAM.md`. Never edit a file under `.sources/` in place.
- Failures must be loud. A silent `except: copy the original` hid the fact that
  no COLLADA mesh was being processed at all. Count it, name it, print it.

## Gazebo generations

Three incompatible plugin naming schemes are in play across the catalogue:

| Generation | Plugin names | Status |
|---|---|---|
| Gazebo Classic | `libgazebo_ros_*.so` | end of life Jan 2025 |
| Ignition | `ignition-gazebo-*-system` | renamed |
| Gazebo Sim | `gz-sim-*-system` | current |

Authored files target **Gazebo Sim (Harmonic or later)**. When writing anything
new, use `gz-sim-*` names and `gz.msgs.*` bridge types. Do not "helpfully" add
Classic fallbacks — a file that loads in both loads correctly in neither.

Converted models keep whatever generation upstream wrote. `articubot_one` and
`romi_ros1` are Gazebo Classic and will load geometrically but not drive; that
is recorded in their `UPSTREAM.md`, not silently patched.

## Things that look like bugs and are not

- `model.sdf` has fewer links than the matching `urdf/`. sdformat lumps
  fixed-joint children into their parent and keeps the names as `<frame>`
  entries. This is what Gazebo does to a URDF anyway. `urdf/` keeps the
  unlumped tree.
- Casters in the Romi are **fixed** spheres with µ = 0.01, not free-spinning
  joints. A properly jointed ball caster fights the physics solver.
- The linorobot2 models render as primitives. Upstream ships the mesh paths
  commented out; that is their default, not a conversion failure.
- `.sources/` being absent is fine. `make fetch` recreates it; `models/` is
  committed and does not need it.

## Testing claims

The Gazebo load test (`tools/gz_smoke.py`) is real and its results may be
quoted. Anything else — ROS 2 integration, `ros2_control` actually driving a
model, teleop — has **not** been run here. Do not describe untested code as
working. If you verify something by actually running it, say so in the commit
message.

## Commits

Present tense, specific, one concern per commit. Say what changed and why, not
that something was "improved" or "enhanced".
