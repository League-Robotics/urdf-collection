#!/usr/bin/env python3
"""Derive tank models from the stock `romi`: the player's and the enemy's.

    romi_tank      olive drab, drives on /cmd_vel        (the player)
    romi_tank_red  rust red,  drives on /enemy/cmd_vel   (the hostile)

Everything added is VISUAL ONLY -- no <collision>, no <inertial> change. Mass,
inertia and contact geometry stay identical to romi, so the numbers already
measured against this robot (terrain slopes, 0.47 m hop, 2.3 m dash) stay valid.
Hull collision boxes would invalidate all of it.

THE ENEMY MUST NOT SHARE /cmd_vel. romi's DiffDrive plugin hardcodes
<topic>/cmd_vel</topic>; leaving that alone would make the player's sticks drive
BOTH tanks at once. The plugin's topic and odom_topic are rewritten per variant.

Both variants carry a PosePublisher, because the aiming and the gun both need
ground-truth world pose: the IMU gives orientation only, and wheel odometry
drifts and ignores teleports.

Scaled off the real geometry: romi's chassis is a cylinder r=0.0825, h=0.03,
wheels r=0.035 at +/-0.0705.
"""

import pathlib
import shutil
import sys
import xml.etree.ElementTree as ET

# Overridable so this runs both on a sim host (against /opt/gazebo) and from a
# checkout of the collection:
#   ROMI_SRC=../../models/1-drives/romi TANK_OUT=../models python3 make_tank.py
import os
SRC = pathlib.Path(os.environ.get(
    "ROMI_SRC", "/opt/gazebo/models/1-drives/romi"))
OUT_ROOT = pathlib.Path(os.environ.get(
    "TANK_OUT", "/opt/gazebo/models/derived"))

OLIVE = ("0.24 0.28 0.16 1", "0.33 0.38 0.22 1")
RUST = ("0.30 0.11 0.07 1", "0.52 0.17 0.11 1")
TRACK = ("0.06 0.06 0.07 1", "0.11 0.11 0.12 1")
STEEL = ("0.16 0.17 0.19 1", "0.28 0.30 0.33 1")

# name, (kind, dims), pose, palette key
PARTS = [
    ("hull",        ("box", "0.175 0.125 0.048"), "0.005 0 0.039 0 0 0", "body"),
    ("glacis",      ("box", "0.055 0.125 0.006"), "0.093 0 0.032 0 -0.44 0", "body"),
    ("track_left",  ("box", "0.190 0.030 0.062"), "0 0.079 0.020 0 0 0", "track"),
    ("track_right", ("box", "0.190 0.030 0.062"), "0 -0.079 0.020 0 0 0", "track"),
    ("roller_l_f",  ("cylinder", "0.014 0.032"),  "0.055 0.079 0.045 1.5708 0 0", "steel"),
    ("roller_l_r",  ("cylinder", "0.014 0.032"),  "-0.055 0.079 0.045 1.5708 0 0", "steel"),
    ("roller_r_f",  ("cylinder", "0.014 0.032"),  "0.055 -0.079 0.045 1.5708 0 0", "steel"),
    ("roller_r_r",  ("cylinder", "0.014 0.032"),  "-0.055 -0.079 0.045 1.5708 0 0", "steel"),
    ("turret",      ("cylinder", "0.034 0.046"),  "-0.012 0 0.080 0 0 0", "body"),
    ("mantlet",     ("box", "0.030 0.052 0.030"), "0.028 0 0.082 0 0 0", "body"),
    # Main gun along +x. This is the axis both guns fire along.
    ("barrel",      ("cylinder", "0.130 0.0085"), "0.108 0 0.082 0 1.5708 0", "steel"),
    ("muzzle",      ("cylinder", "0.018 0.0115"), "0.176 0 0.082 0 1.5708 0", "steel"),
    ("cupola",      ("cylinder", "0.014 0.018"),  "-0.026 0 0.104 0 0 0", "body"),
]

VARIANTS = {
    "romi_tank":     {"body": OLIVE, "cmd": "/cmd_vel",       "odom": "/odom"},
    "romi_tank_red": {"body": RUST,  "cmd": "/enemy/cmd_vel", "odom": "/enemy/odom"},
}


def geom_xml(kind, dims):
    if kind == "box":
        return f"<box><size>{dims}</size></box>"
    length, radius = dims.split()
    return f"<cylinder><length>{length}</length><radius>{radius}</radius></cylinder>"


def build(name, spec):
    tree = ET.parse(SRC / "model.sdf")
    root = tree.getroot()
    model = root.find("model")
    model.set("name", name)

    base = next((l for l in model.findall("link")
                 if l.get("name") == "base_footprint"), None)
    if base is None:
        sys.exit("base_footprint link not found")

    palette = {"body": spec["body"], "track": TRACK, "steel": STEEL}
    for part, (kind, dims), pose, key in PARTS:
        amb, dif = palette[key]
        base.append(ET.fromstring(
            f'<visual name="tank_{part}">'
            f"<pose>{pose}</pose><cast_shadows>true</cast_shadows>"
            f"<geometry>{geom_xml(kind, dims)}</geometry>"
            f"<material><ambient>{amb}</ambient><diffuse>{dif}</diffuse>"
            f"<specular>0.10 0.10 0.10 1</specular></material>"
            f"</visual>"))

    # Retopic the drivetrain so the two tanks are independently controllable.
    for plugin in model.iter("plugin"):
        if "diff-drive" in (plugin.get("filename") or ""):
            for tag, val in (("topic", spec["cmd"]), ("odom_topic", spec["odom"])):
                el = plugin.find(tag)
                if el is None:
                    el = ET.SubElement(plugin, tag)
                el.text = val

    # Ground-truth pose. EntityFactory.relative_to is not honoured by the create
    # service (a shell spawned ~10 m off), so the guns need real world position.
    model.append(ET.fromstring(
        '<plugin filename="gz-sim-pose-publisher-system"'
        ' name="gz::sim::systems::PosePublisher">'
        "<publish_link_pose>false</publish_link_pose>"
        "<publish_collision_pose>false</publish_collision_pose>"
        "<publish_visual_pose>false</publish_visual_pose>"
        "<publish_nested_model_pose>false</publish_nested_model_pose>"
        "<publish_model_pose>true</publish_model_pose>"
        "<use_pose_vector_msg>false</use_pose_vector_msg>"
        "<update_frequency>60</update_frequency>"
        "</plugin>"))

    out = OUT_ROOT / name
    out.mkdir(parents=True, exist_ok=True)
    tree.write(out / "model.sdf", encoding="unicode", xml_declaration=True)
    (out / "model.config").write_text(
        '<?xml version="1.0"?>\n<model>\n'
        f"  <name>{name}</name>\n  <version>1.0</version>\n"
        "  <sdf version='1.10'>model.sdf</sdf>\n"
        "  <description>Romi with tank bodywork; visual-only additions, so\n"
        "  physics matches the stock romi model.</description>\n</model>\n")
    for extra in ("config", "urdf", "LICENSE", "UPSTREAM.md"):
        s = SRC / extra
        if s.is_dir():
            shutil.copytree(s, out / extra, dirs_exist_ok=True)
        elif s.is_file():
            shutil.copy2(s, out / extra)
    print(f"{name:<15} cmd_vel={spec['cmd']:<16} -> {out}/model.sdf")


def main():
    if not (SRC / "model.sdf").is_file():
        sys.exit(f"missing {SRC}/model.sdf")
    for name, spec in VARIANTS.items():
        build(name, spec)
    print("barrel axis is +x in the model frame; muzzle tip at x=0.185, z=0.082")


main()
