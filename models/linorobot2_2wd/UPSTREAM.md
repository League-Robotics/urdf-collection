# linorobot2 2WD

Two-wheel differential base. Upstream ships the mesh paths commented out, so this renders as primitives.

## Provenance

- Upstream: https://github.com/linorobot/linorobot2
- Commit:   `90cc23b37a4154c71e5b97924013d6f8c076722c`
- Path:     `linorobot2/linorobot2_description/urdf/robots/2wd.urdf.xacro`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
