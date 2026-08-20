#!/usr/bin/env python3
"""Does the model actually DRIVE?

gz_smoke.py answers "does it load". This answers the next question: put the
model on a ground plane, send it a velocity command, and see whether it moved.
That is the difference between a model you can look at and a model you can use.

    python3 gz_drive.py                    # every model that declares a drive plugin
    python3 gz_drive.py romi linorobot2_2wd
    python3 gz_drive.py --all              # try every model, even plugin-less ones

Reports, per model: the command topic it listened on, how far it travelled in
the sample window, and whether that counts as driving.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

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



# Ground plane + the model under test. Physics and UserCommands only -- same
# reasoning as gz_smoke.py: the rendering systems are unavailable headless and
# their absence says nothing about the model.
WORLD = """<?xml version="1.0"?>
<sdf version="1.10">
  <world name="drive">
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <gravity>0 0 -9.8</gravity>
    <model name="ground">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>200 200</size></plane></geometry>
          <surface><friction><ode><mu>1.0</mu><mu2>1.0</mu2></ode></friction></surface>
        </collision>
      </link>
    </model>
    <include>
      <uri>model://%s</uri>
      <pose>0 0 %s 0 0 0</pose>
    </include>
  </world>
</sdf>
"""

DRIVE_SYSTEMS = {
    "gz-sim-diff-drive-system": "DiffDrive",
    "gz-sim-mecanum-drive-system": "MecanumDrive",
    "gz-sim-ackermann-steering-system": "Ackermann",
    "gz_ros2_control-system": "ros2_control",
}


def gz_env() -> dict:
    env = dict(os.environ)
    env["GZ_SIM_RESOURCE_PATH"] = resource_path()
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    env.pop("DISPLAY", None)
    return env


def drive_info(slug: str) -> tuple[str | None, str | None, str]:
    """(system, cmd topic, model name declared in the SDF)."""
    sdf = model_dir(slug) / "model.sdf"
    root = ET.parse(sdf).getroot()
    model = root.find("model")
    name = model.get("name") if model is not None else slug
    for plugin in root.iter("plugin"):
        fn = plugin.get("filename", "")
        if fn in DRIVE_SYSTEMS:
            topic = plugin.findtext("topic")
            # The gz drive systems default to /model/<name>/cmd_vel when the
            # SDF does not name a topic.
            return DRIVE_SYSTEMS[fn], topic or f"/model/{name}/cmd_vel", name
    return None, f"/model/{name}/cmd_vel", name


def pose_of(model_name: str, timeout: int = 10) -> tuple[float, float, float] | None:
    """One sample of the model's world pose, via the world pose topic."""
    try:
        r = subprocess.run(
            ["gz", "topic", "-e", "-t", "/world/drive/pose/info", "-n", "1"],
            capture_output=True, text=True, env=gz_env(), timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    # Pose_V carries every model in the world; take the position block that
    # follows this model's name entry.
    m = re.search(
        r'name:\s*"%s"\s*\n.*?position\s*\{(.*?)\}' % re.escape(model_name),
        r.stdout, re.DOTALL)
    if not m:
        return None
    body = m.group(1)
    vals = {}
    for axis in ("x", "y", "z"):
        mm = re.search(rf"\b{axis}:\s*(-?[\d.]+(?:[eE][-+]?\d+)?)", body)
        vals[axis] = float(mm.group(1)) if mm else 0.0
    return vals["x"], vals["y"], vals["z"]


def publish(topic: str, msg: str, env: dict) -> None:
    subprocess.run(["gz", "topic", "-t", topic, "-m", "gz.msgs.Twist", "-p", msg],
                   capture_output=True, text=True, env=env, timeout=10)


def test(slug: str, spawn_z: float, seconds: float) -> dict:
    system, topic, name = drive_info(slug)
    env = gz_env()
    res = {"slug": slug, "system": system, "topic": topic, "model": name,
           "dist": 0.0, "settled": None, "note": ""}

    with tempfile.TemporaryDirectory() as tmp:
        world = Path(tmp) / "drive.sdf"
        world.write_text(WORLD % (slug, spawn_z))
        proc = subprocess.Popen(
            ["gz", "sim", "-s", "-r", "-v", "1", str(world)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        try:
            # Wait for the world to publish poses at all.
            start = None
            deadline = time.time() + 25
            while time.time() < deadline:
                start = pose_of(name)
                if start is not None:
                    break
            if start is None:
                res["note"] = "world never published a pose for the model"
                return res

            # Let it settle onto the ground before commanding anything, so
            # "it fell" does not read as "it drove".
            time.sleep(2.0)
            settled = pose_of(name) or start
            res["settled"] = round(settled[2], 3)

            # Drive forward. Published repeatedly: the gz drive systems keep the
            # last command, but a single publish can land before the subscriber
            # has connected and then it is simply lost.
            t_end = time.time() + seconds
            while time.time() < t_end:
                publish(topic, "linear: {x: 0.6}, angular: {z: 0.0}", env)
                time.sleep(0.25)

            end = pose_of(name) or settled
            res["dist"] = round(
                ((end[0] - settled[0]) ** 2 + (end[1] - settled[1]) ** 2) ** 0.5, 3)
            res["drop"] = round(settled[2] - end[2], 3)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="*")
    ap.add_argument("--all", action="store_true",
                    help="include models that declare no drive plugin")
    ap.add_argument("--seconds", type=float, default=4.0)
    ap.add_argument("--z", type=float, default=0.3)
    args = ap.parse_args()

    slugs = args.models or all_slugs()
    if not args.models and not args.all:
        slugs = [s for s in slugs if drive_info(s)[0]]

    print(f"{'model':<26} {'system':<14} {'moved':>8}  topic")
    print("-" * 78)
    for slug in slugs:
        try:
            r = test(slug, args.z, args.seconds)
        except Exception as e:  # noqa: BLE001 - report and keep going
            print(f"{slug:<26} {'ERROR':<14} {'':>8}  {e}")
            continue
        verdict = "DRIVES" if r["dist"] > 0.25 else ("crept" if r["dist"] > 0.02 else "no")
        print(f"{r['slug']:<26} {str(r['system'] or '-'):<14} "
              f"{r['dist']:>6.2f}m  {r['topic']}   [{verdict}]"
              + (f"  {r['note']}" if r["note"] else ""), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
