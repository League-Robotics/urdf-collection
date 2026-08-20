#!/usr/bin/env python3
"""Load every model in the collection into a headless Gazebo Sim and see whether
it actually comes up.

`urdf_check.py` reads files; this one runs the simulator. It spawns each model
into an empty world, steps physics a few hundred iterations, and reports what
Gazebo said. That is the only way to catch a mesh Gazebo cannot parse, a plugin
it cannot find, or an SDF it rejects at load time.

    python3 tools/gz_smoke.py                 # every model
    python3 tools/gz_smoke.py romi turtlebot4_standard
    python3 tools/gz_smoke.py --iterations 500

Requires the `gz` CLI (Gazebo Sim / Harmonic or later). Exit status is the
number of models that failed to load.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MODELS = REPO / "models"

# ── Tiered layout ────────────────────────────────────────────────────────────
# models/ is grouped by how usable each model is (1-drives, 2-needs-plugin,
# 3-needs-work, 4-geometry-only), so a model sits one level below models/
# rather than directly in it. Both layouts are accepted so this keeps working
# if the grouping is ever flattened again.

def model_dir(slug):
    """Directory holding <slug>, searched flat first then one level down."""
    if (MODELS / slug / "model.sdf").is_file():
        return MODELS / slug
    for tier in sorted(p for p in MODELS.iterdir() if p.is_dir()):
        if (tier / slug / "model.sdf").is_file():
            return tier / slug
    return MODELS / slug          # let the caller report it as missing


def all_slugs():
    """Every model in the collection, whichever layout is on disk."""
    found = {p.parent.name for p in MODELS.glob("*/model.sdf")}
    found |= {p.parent.name for p in MODELS.glob("*/*/model.sdf")}
    return sorted(found)


def resource_path():
    """GZ_SIM_RESOURCE_PATH covering every tier.

    Gazebo resolves model://<name> by scanning the directories on this path,
    one level deep only -- it does NOT recurse. With the tiered layout, models/
    alone resolves nothing, so every tier directory has to be listed.
    """
    dirs = [MODELS] + [p for p in sorted(MODELS.iterdir()) if p.is_dir()]
    return ":".join(str(d) for d in dirs)



# Physics only. The rendering-side systems (Sensors, SceneBroadcaster) need a
# render engine that does not exist headless, and their failures say nothing
# about the model — they were the entire reason an earlier version of this
# script reported nine false failures.
WORLD = """<?xml version="1.0"?>
<sdf version="1.10">
  <world name="smoke">
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <model name="smoke_ground">
      <static>true</static>
      <link name="link">
        <collision name="collision">
          <geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
        </collision>
      </link>
    </model>
    <include>
      <uri>model://%s</uri>
      <pose>0 0 0.5 0 0 0</pose>
    </include>
  </world>
</sdf>
"""

# Plugins that are simply not installed here: Gazebo Classic shared objects,
# ftcsim's own, and gz_ros2_control (which ships with ROS 2, not with Gazebo).
# A model that names one still loads its geometry and simulates; it just cannot
# actuate. That is a documented property of those models, not a defect in the
# conversion, so it is reported separately from a real failure. The name can
# contain hyphens and dots — `gz_ros2_control-system` does.
MISSING_PLUGIN = re.compile(
    r"Failed to load system plugin \[([\w.\-]+)\].*"
    r"(Could not find shared library|Could not find plugin)", re.IGNORECASE)

# Only [Err] counts. sdformat emits [Wrn] freely for things that load fine —
# unrecognised Gazebo extension elements such as gz_frame_id, ODE-era surface
# parameters, sensor <noise> spellings from an older spec. Treating those as
# failures makes the whole catalogue look broken when it is not.
ERR_LINE = re.compile(r"\[Err\]|\[Error\]")

# Rendering is unavailable headless and says nothing about the model. The mimic
# line is logged at [Err] but is a statement about DART, not the model — it says
# in the same breath that it is carrying on without the constraint, and the SDF
# keeps the mimic so an engine that supports it still gets one.
BENIGN = re.compile(
    r"(rendering window|EGL|GLX|X11|DISPLAY|Ogre|OGRE|GUI|Qt|xdg|dri3|swrast|"
    r"MESA|No render engine|render engine.*unavailable|"
    r"gz-sim-sensors-system|Unable to create the rendering|"
    r"does not support mimic constraints)",
    re.IGNORECASE)


def smoke(slug: str, iterations: int, timeout: int) -> tuple[bool, list[str]]:
    d = model_dir(slug)
    if not (d / "model.sdf").is_file():
        return False, [f"no model.sdf for {slug}"], []

    env = dict(os.environ)
    env["GZ_SIM_RESOURCE_PATH"] = resource_path()
    # headless, software-only: this runs in CI and over ssh
    env["GZ_SIM_SYSTEM_PLUGIN_PATH"] = env.get("GZ_SIM_SYSTEM_PLUGIN_PATH", "")
    env.setdefault("LIBGL_ALWAYS_SOFTWARE", "1")
    env.pop("DISPLAY", None)

    with tempfile.TemporaryDirectory() as tmp:
        world = Path(tmp) / "smoke.sdf"
        world.write_text(WORLD % slug)
        try:
            r = subprocess.run(
                ["gz", "sim", "-s", "-r", "--iterations", str(iterations),
                 "-v", "2", str(world)],
                capture_output=True, text=True, env=env, timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, [f"timed out after {timeout}s"], []

    out = (r.stdout or "") + (r.stderr or "")
    problems, missing = [], []
    for line in out.splitlines():
        # strip ANSI colour so the patterns and the printed output stay readable
        line = re.sub(r"\x1b\[[0-9;]*m", "", line).strip()
        if not line or BENIGN.search(line):
            continue
        if MISSING_PLUGIN.search(line):
            m = MISSING_PLUGIN.search(line)
            missing.append(m.group(1))
            continue
        if ERR_LINE.search(line):
            problems.append(line[:200])

    def dedupe(xs):
        seen, out = set(), []
        for x in xs:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    problems, missing = dedupe(problems), dedupe(missing)
    if r.returncode != 0 and not problems:
        problems.append(f"gz sim exited {r.returncode}")
    return (not problems), problems, missing


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="*", help="model slugs (default: all)")
    ap.add_argument("--iterations", type=int, default=200)
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    if not shutil.which("gz"):
        print("gz not on PATH — install Gazebo Sim (Harmonic or later)")
        return 1

    slugs = args.models or all_slugs()
    failed, degraded = [], []
    for slug in slugs:
        ok, problems, missing = smoke(slug, args.iterations, args.timeout)
        tag = "ok  " if ok else "FAIL"
        note = f"   (plugins unavailable: {', '.join(missing)})" if missing else ""
        print(f"  {tag}  {slug}{note}", flush=True)
        for p in problems[:4]:
            print(f"          {p}")
        if not ok:
            failed.append(slug)
        elif missing:
            degraded.append(slug)

    print()
    print(f"{len(slugs) - len(failed)}/{len(slugs)} models loaded and simulated")
    if degraded:
        print(f"{len(degraded)} loaded but name a plugin that is not installed "
              f"(Gazebo Classic or ftcsim-specific): " + ", ".join(degraded))
    if failed:
        print("failed: " + ", ".join(failed))
    return len(failed)


if __name__ == "__main__":
    sys.exit(main())
