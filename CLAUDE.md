# CLAUDE.md

Conventions for working in this repository.

## What this repo is

A catalogue of robot descriptions (URDF/xacro/SDF) for loading into Gazebo, plus
one hand-authored description (`models/romi_description`) and a ROS-free
validation tool. It is a comparison and teaching resource, not a robot stack.
There is no navigation, no perception, no hardware driver here and none should
be added.

## Hard rule: authored vs. fetched

Exactly two categories of file exist under `models/`:

- **`models/romi_description/`** — authored here, BSD-3-Clause, committed.
- **everything else under `models/`** — sparse checkouts of upstream repos at
  pinned commits, produced by `./fetch_models.sh`, **gitignored**.

Never commit fetched content. Never edit a fetched description in place — the
next `--force` fetch silently reverts it, and it muddies the upstream license.
If a fetched model needs a fix to be usable, either patch it in
`docs/` as a documented diff or fork it upstream properly.

To add a model to the catalogue: append a pipe-delimited entry to `ENTRIES` in
`fetch_models.sh` (name | repo | commit SHA | sparse path | approx MB |
light\|heavy), then add a section to `README.md`. Always pin a full 40-character
SHA, never a branch or tag.

## Editing romi_description

The URDFs are **plain XML, not xacro**, on purpose. A two-wheel differential
drive robot does not have enough repetition to justify property indirection, and
plain URDF keeps the real dimensions readable. Do not convert them to xacro
without being asked.

Every dimension in these files traces to a published source — Pololu product
data or the WPILib Romi documentation — and the table in
`models/romi_description/README.md` records which. If you change a number,
update that table in the same commit. If you add a number with no source, say so
explicitly in a comment rather than letting it look measured.

Inertia tensors are computed from the primitive geometry, not guessed. If you
change a mass or a dimension, recompute the tensor; do not scale it by eye.
Standard forms:

- solid cylinder, axis z: `Izz = ½mr²`, `Ixx = Iyy = (1/12)m(3r² + h²)`
- solid sphere: `I = (2/5)mr²`
- solid box: `Ixx = (1/12)m(y² + z²)` and cyclic

The two variants must stay geometrically identical. `romi.urdf` and
`romi_ros2_control.urdf` differ only in how the wheels are actuated; a geometry
change to one goes into both.

## Validation

Run before committing anything that touches a description:

```bash
python3 tools/urdf_check.py models/
python3 tools/urdf_check.py --tree models/romi_description/urdf/romi.urdf
```

`urdf_check.py` deliberately has **no dependencies outside the Python standard
library** and does not import any ROS package. That is what makes it runnable in
CI and on a student's laptop before they have ROS installed. Keep it that way.
If you need `xacro`, shell out to it and degrade gracefully when it is absent,
as the current code does.

Warnings in the checker are advisory; errors are not. A fetched upstream model
producing warnings is expected and often the interesting part — `sam_bot` has
three links with no `<inertial>`, and that finding is documented in the README
rather than fixed.

## Gazebo generations

Three incompatible plugin naming schemes are in play across the catalogue:

| Generation | Plugin names | Status |
|---|---|---|
| Gazebo Classic | `libgazebo_ros_*.so` | end of life Jan 2025 |
| Ignition | `ignition-gazebo-*-system` | renamed |
| Gazebo Sim | `gz-sim-*-system` | current |

Authored files target **Gazebo Sim (Harmonic or later) with ROS 2 Jazzy**. When
writing anything new, use `gz-sim-*` names and `gz.msgs.*` bridge types. Do not
"helpfully" add Classic fallbacks — a file that loads in both loads correctly in
neither.

## Things that look like bugs and are not

- Casters are **fixed** spheres with µ = 0.01, not free-spinning joints. This is
  intentional; a properly jointed ball caster fights the physics solver.
- `models/romi_description/launch/*.launch.py` take a `model:=` argument and are
  meant to run descriptions from anywhere in the collection. They are generic on
  purpose despite living in the Romi package.
- `fetch_models.sh` skipping an existing directory is correct behaviour, not a
  cache bug. `--force` is the override.

## Testing claims

Neither the launch files nor the Gazebo plugin configuration have been executed
against a real ROS 2 installation. If you verify something by actually running
it, say so in the commit message. Do not describe untested code as working.

## Commits

Present tense, specific, one concern per commit. Say what changed and why, not
that something was "improved" or "enhanced".
