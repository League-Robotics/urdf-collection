# sam_bot

From the Nav2 setup tutorial. Six links, all primitives — the one to hand a student who has never seen a URDF. Upstream leaves three links with no <inertial>; see UPSTREAM.md.

## Provenance

- Upstream: https://github.com/ros-navigation/navigation2_tutorials
- Commit:   `050a2d6e8bb82e0ff7baa92f41d77be9d79ebcb8`
- Path:     `sam_bot/sam_bot_description/src/description/sam_bot_description.urdf`
- Licence:  Apache-2.0

## Generated files

`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;
edit the catalogue or the upstream pin, not these.

## Build notes

- Converted from URDF by sdformat, which lumps fixed-joint children into their parent link and keeps their names as <frame> entries. `urdf/` has the unlumped tree.
