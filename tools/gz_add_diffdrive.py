#!/usr/bin/env python3
"""Give a plugin-less model a working differential drive.

Most of the collection's robots load fine and then sit there, because the
drivetrain never lived in the URDF -- upstream supplies it from a separate
ros2_control launch, and the conversion to a standalone model.sdf left it
behind. For a two-wheeled robot that gap is one <plugin> block.

The two numbers that block needs are already in the model, so they are measured
rather than guessed:

  wheel_separation  distance between the left and right wheel JOINT origins
  wheel_radius      radius of the wheel link's own collision cylinder

Guessing either one is worse than useless: too small a separation and the robot
spins when told to go straight, wrong radius and every odometry reading is
scaled. Both are read straight off the SDF, so a patched model reports honest
odometry.

Writes patched copies to an overlay directory, leaving the collection untouched:

    python3 gz_add_diffdrive.py --out /tmp/patched turtlebot3_burger andino
    python3 gz_add_diffdrive.py --out /tmp/patched --auto     # every candidate
"""

from __future__ import annotations

import argparse
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import os
MODELS = Path(os.environ.get("GZ_COLLECTION",
                              Path(__file__).resolve().parent.parent / "models"))

# ── Tiered layout ────────────────────────────────────────────────────────────
# models/ is grouped by how usable each model is (1-drives, 2-needs-plugin,
# 3-needs-work, 4-geometry-only), so a model sits one level below models/
# rather than directly in it. Both layouts are accepted.

def model_dir(slug):
    """Directory holding <slug>, searched flat first then one level down."""
    if (MODELS / slug / "model.sdf").is_file():
        return MODELS / slug
    for tier in sorted(p for p in MODELS.iterdir() if p.is_dir()):
        if (tier / slug / "model.sdf").is_file():
            return tier / slug
    return MODELS / slug


def all_slugs():
    found = {p.parent.name for p in MODELS.glob("*/model.sdf")}
    found |= {p.parent.name for p in MODELS.glob("*/*/model.sdf")}
    return sorted(found)


def resource_path():
    """GZ_SIM_RESOURCE_PATH covering every tier -- Gazebo scans the directories
    on this path only one level deep, so models/ alone resolves nothing."""
    dirs = [MODELS] + [p for p in sorted(MODELS.iterdir()) if p.is_dir()]
    return ":".join(str(d) for d in dirs)



# Left/right wheel joint names, most specific first. The collection is uniform
# enough that these cover it; anything else is reported rather than guessed at.
PAIRS = [
    (r"^left_wheel_joint$", r"^right_wheel_joint$"),
    (r"^wheel_left_joint$", r"^wheel_right_joint$"),
    (r"^drivewhl_l_joint$", r"^drivewhl_r_joint$"),
    (r"^fl_wheel_joint$", r"^fr_wheel_joint$"),
    (r"^front_left_wheel_joint$", r"^front_right_wheel_joint$"),
]
# Additional joints to tie in on a skid-steer chassis, so all four wheels drive.
EXTRA = [(r"^rl_wheel_joint$", r"^rr_wheel_joint$"),
         (r"^back_left_wheel_joint$", r"^back_right_wheel_joint$")]


def pose_xyz(el: ET.Element) -> tuple[float, float, float]:
    txt = (el.findtext("pose") or "0 0 0 0 0 0").split()
    return tuple(float(v) for v in txt[:3])  # type: ignore[return-value]


def wheel_radius(model: ET.Element, link_name: str) -> float | None:
    for link in model.findall("link"):
        if link.get("name") != link_name:
            continue
        for coll in link.findall("collision"):
            geom = coll.find("geometry")
            if geom is None:
                continue
            cyl = geom.find("cylinder")
            if cyl is not None:
                return float(cyl.findtext("radius"))
            sph = geom.find("sphere")
            if sph is not None:
                return float(sph.findtext("radius"))
    return None


def find_pair(model: ET.Element, pats) -> tuple[ET.Element, ET.Element] | None:
    joints = {j.get("name"): j for j in model.findall("joint")}
    for lpat, rpat in pats:
        left = next((j for n, j in joints.items() if re.match(lpat, n or "")), None)
        right = next((j for n, j in joints.items() if re.match(rpat, n or "")), None)
        if left is not None and right is not None:
            return left, right
    return None


def patch(slug: str, out_dir: Path) -> str:
    src = model_dir(slug)
    tree = ET.parse(src / "model.sdf")
    root = tree.getroot()
    model = root.find("model")
    if model is None:
        return f"{slug}: no <model>"
    name = model.get("name")

    if any(p.get("filename", "").startswith("gz-sim-diff-drive") for p in model.iter("plugin")):
        return f"{slug}: already has DiffDrive, skipped"

    pair = find_pair(model, PAIRS)
    if pair is None:
        return f"{slug}: no recognisable left/right wheel joint pair"
    left, right = pair

    ly, ry = pose_xyz(left)[1], pose_xyz(right)[1]
    sep = abs(ly - ry)
    rad = wheel_radius(model, left.findtext("child") or "")
    if not sep or rad is None:
        return (f"{slug}: could not measure geometry "
                f"(separation={sep}, radius={rad}) — needs a hand-written block")

    plugin = ET.SubElement(model, "plugin")
    plugin.set("filename", "gz-sim-diff-drive-system")
    plugin.set("name", "gz::sim::systems::DiffDrive")
    ET.SubElement(plugin, "left_joint").text = left.get("name")
    ET.SubElement(plugin, "right_joint").text = right.get("name")
    # A skid-steer chassis needs its rear pair driven too, or the undriven
    # wheels scrub and the robot barely moves.
    extra = find_pair(model, EXTRA)
    if extra is not None:
        ET.SubElement(plugin, "left_joint").text = extra[0].get("name")
        ET.SubElement(plugin, "right_joint").text = extra[1].get("name")
    ET.SubElement(plugin, "wheel_separation").text = f"{sep:.6f}"
    ET.SubElement(plugin, "wheel_radius").text = f"{rad:.6f}"
    ET.SubElement(plugin, "topic").text = f"/model/{name}/cmd_vel"
    ET.SubElement(plugin, "odom_topic").text = f"/model/{name}/odometry"
    ET.SubElement(plugin, "frame_id").text = "odom"
    ET.SubElement(plugin, "child_frame_id").text = "base_footprint"

    dst = out_dir / slug
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    tree.write(dst / "model.sdf", encoding="unicode", xml_declaration=True)
    n_extra = " +rear pair" if extra is not None else ""
    return (f"{slug}: DiffDrive added — separation {sep:.3f} m, radius {rad:.3f} m"
            f"{n_extra}, topic /model/{name}/cmd_vel")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="*")
    ap.add_argument("--out", default="/tmp/patched")
    ap.add_argument("--auto", action="store_true",
                    help="every model with a recognisable wheel pair and no drive plugin")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    slugs = args.models
    if args.auto or not slugs:
        slugs = all_slugs()

    for slug in slugs:
        try:
            print(patch(slug, out), flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{slug}: ERROR {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
