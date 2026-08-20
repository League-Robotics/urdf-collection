# Ekumen Andino

Low-cost educational differential drive: Raspberry Pi 4, two DC motors with encoders, RPLIDAR. Cleanly separated xacro macros.

## Provenance

- Upstream: https://github.com/Ekumen-OS/andino
- Commit:   `3da85f75fc0a262fe2c78188270d8799a601c9cf`
- Path:     `andino/andino_description/urdf/andino.urdf.xacro`
- Licence:  BSD-3-Clause

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
