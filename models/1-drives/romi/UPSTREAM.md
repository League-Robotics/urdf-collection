# Pololu Romi 32U4

Differential drive, primitives only. Driven by the built-in gz-sim-diff-drive-system plugin: loads and moves immediately.

## Provenance

- Authored in this repository.
- Licence:  BSD-3-Clause

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
