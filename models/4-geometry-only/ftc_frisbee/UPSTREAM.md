# FRC frisbee (2013)

The Ultimate Ascent disc: 11 inch diameter, 0.175 kg.

## Provenance

- Upstream: https://github.com/osrf/ftcsim
- Commit:   `f2fcefee098cf1054e4ea05f70a823b4672f8c69`
- Path:     `ftcsim/models/ftc_frisbee`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Inertia recomputed as a solid cylinder from the mesh's own dimensions (r = 0.1397 m, h = 0.03556 m, m = 0.175 kg). Upstream's tensor violated the triangle inequality (ixx + iyy < izz) and Gazebo refused to load it.
- SDF upgraded from 1.4 to 1.11 by sdformat.
