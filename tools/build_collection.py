#!/usr/bin/env python3
"""Regenerate `models/` from the pinned upstream checkouts listed in catalog.py.

The committed collection is the *output* of this script. Running it should be a
no-op on a clean tree; if it is not, either an upstream pin moved or someone
edited a generated file by hand.

    python3 tools/build_collection.py --all         # fetch, convert, everything
    python3 tools/build_collection.py --fetch       # refresh the source checkouts
    python3 tools/build_collection.py --build       # convert checkouts -> models/
    python3 tools/build_collection.py --build turtlebot4_standard romi

Sources are checked out into `.sources/` (gitignored). Only `models/` is
committed.

Requires: git, xacro, trimesh, fast-simplification, scipy, and the `gz` CLI.
`--build` degrades gracefully without `gz` (URDF is still written, SDF skipped)
and without trimesh (meshes are copied verbatim).
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SOURCES = REPO / ".sources"        # pinned checkouts + fetched dependencies
MODELS = REPO / "models"           # the committed collection

sys.path.insert(0, str(HERE))
import catalog  # noqa: E402

# --- mesh budget ----------------------------------------------------------
# Meshes below this are left byte-for-byte alone; CAD exports above it are
# decimated as hard as the geometry tolerates.
DECIMATE_MIN_BYTES = 400_000
# Candidate reductions, most aggressive first. The first one whose sampled
# surface error stays within tolerance wins.
LADDER = (0.95, 0.92, 0.88, 0.85, 0.80, 0.70, 0.50)
# Absolute error floor as a fraction of the mesh bounding-box diagonal, and how
# far above the achievable floor we are willing to go.
ERR_ABS = 0.004
ERR_SLACK = 1.35
# Backstop for meshes whose error never falls inside the budget at any
# reduction — a few sensor housings here are 150k faces of fine detail on a
# 10 cm object, where every decimation "fails" the metric but none of it is
# visible in simulation. Those get the gentlest reduction under this cap.
MAX_FACES = 60_000
# trimesh writes COLLADA at roughly 2.6x the bytes per face of the exports it
# reads, which turns decimation into a size *increase*. glTF binary is compact,
# carries the material, and handles multi-geometry scenes that trimesh cannot
# write back to .dae at all. Verified to load in Gazebo Sim 8 (Harmonic), as
# visual and as collision geometry.
REENCODE = {".dae": ".glb"}
# A processed mesh must still occupy the same space as the one it replaced.
# Decimation moves the bounding box by a fraction of a percent; losing a scene
# transform, an axis or a unit conversion moves it by a lot. Anything past this
# is treated as a defect and the original is kept.
EXTENT_TOLERANCE = 0.02
# Convex-hull collision proxies are opt-in per mesh, in catalog.py, not
# inferred. A hull is the right proxy for a closed robot-body shell and quietly
# wrong for anything a robot is meant to drive inside of or reach into: hulling
# the 2013 FRC arena fills the whole field in solid, and hulling an FTC
# chassis seals up the intake. Volume ratios cannot tell those apart, because
# every one of these CAD exports is non-watertight and has no usable volume.


def log(msg: str = "") -> None:
    print(msg, flush=True)


def run(cmd, cwd=None, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


# =========================================================================
# fetch
# =========================================================================

def sparse_checkout(repo: str, ref: str, path: str, dest: Path) -> str | None:
    """Check out a single directory of `repo` at `ref` into `dest`."""
    work = Path(tempfile.mkdtemp())
    try:
        if run(["git", "init", "-q", "."], cwd=work).returncode:
            return None
        run(["git", "remote", "add", "origin", repo], cwd=work)
        run(["git", "config", "core.sparseCheckout", "true"], cwd=work)
        if path != ".":
            run(["git", "sparse-checkout", "set", "--no-cone", f"/{path}",
                 "/LICENSE*", "/COPYING*"], cwd=work)
        if run(["git", "fetch", "-q", "--depth", "1", "origin", ref], cwd=work).returncode:
            return None
        if run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=work).returncode:
            return None
        src = work / path
        if not src.is_dir():
            return None
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest)
        # carry the repo-root licence alongside, when there is one
        for pat in ("LICENSE", "LICENSE.txt", "LICENSE.md", "COPYING"):
            cand = work / pat
            if cand.is_file():
                shutil.copy2(cand, dest.parent / cand.name)
                break
        return run(["git", "rev-parse", "FETCH_HEAD"], cwd=work).stdout.strip()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def do_fetch(force: bool) -> int:
    checkouts = SOURCES / "checkout"
    deps = SOURCES / "deps"
    jobs = []
    for name, origin, path in catalog.CHECKOUTS:
        repo, sha, _ = catalog.SOURCES[origin]
        jobs.append(("checkout", name, repo, sha, path, checkouts / name / Path(path).name))
    for name, repo, sha, path in catalog.DEPENDENCIES:
        jobs.append(("dep", name, repo, sha, path, deps / name))

    def one(job):
        kind, name, repo, sha, path, dest = job
        if dest.exists() and not force:
            return f"  have  {name}"
        got = sparse_checkout(repo, sha, path, dest)
        if not got:
            return f"  FAIL  {name}  ({repo} @ {sha[:10]})"
        size = sum(f.stat().st_size for f in dest.rglob("*") if f.is_file())
        return f"  ok    {name:<32} {size/1e6:>6.1f} MB  @ {got[:10]}"

    log(f"fetching {len(jobs)} sources into {SOURCES.relative_to(REPO)}/")
    failed = 0
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for line in ex.map(one, jobs):
            log(line)
            failed += line.strip().startswith("FAIL")
    link_authored()
    return failed


def link_authored() -> None:
    """The authored Romi description is maintained in `src/`, not fetched.
    Stage it alongside the checkouts so the build treats every model alike."""
    for name in ("romi_description",):
        src = REPO / "src" / name
        if not src.is_dir():
            continue
        dest = SOURCES / "checkout" / name
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest)


# =========================================================================
# xacro
# =========================================================================

def xacro_env() -> dict:
    """Environment that lets a standalone xacro resolve $(find <pkg>)."""
    env = dict(os.environ)
    roots = [str(SOURCES / "checkout"), str(SOURCES / "deps"), str(SOURCES / "share")]
    env["MODELS_ROOT"] = os.pathsep.join(roots)
    env["EXTRA_PKGS"] = json.dumps({
        # articubot_one's sparse checkout has no package.xml of its own
        "articubot_one": str(SOURCES / "checkout" / "articubot_one"),
        # ros2_control_demos installs description/ and bringup/ into one share root
        "ros2_control_demo_example_2": str(SOURCES / "share" / "ros2_control_demo_example_2"),
    })
    return env


def prepare_overlays() -> None:
    """Recreate the two source trees whose on-disk layout differs from their
    installed share/ layout, plus the one patched description."""
    share = SOURCES / "share"
    shutil.rmtree(share, ignore_errors=True)

    example2 = SOURCES / "checkout" / "diffbot" / "example_2"
    if example2.is_dir():
        dest = share / "ros2_control_demo_example_2"
        dest.mkdir(parents=True, exist_ok=True)
        for sub in ("description", "bringup"):
            d = example2 / sub
            if d.is_dir():
                for child in d.iterdir():
                    if child.is_dir():
                        shutil.copytree(child, dest / child.name, dirs_exist_ok=True)

    patched = SOURCES / "patched"
    shutil.rmtree(patched, ignore_errors=True)
    patched.mkdir(parents=True, exist_ok=True)
    vat = (SOURCES / "checkout" / "linorobot2" / "linorobot2_description"
           / "urdf" / "robots" / "vattenkar.urdf.xacro")
    if vat.is_file():
        import re
        text = vat.read_text()
        fixed = re.sub(r"\n[ \t]*wheel_torque=\"[^\"]*\"", "", text)
        (patched / "vattenkar.urdf.xacro").write_text(fixed)


def find_xacro() -> list[str] | None:
    exe = shutil.which("xacro")
    if exe:
        return [exe]
    r = run([sys.executable, "-c", "import xacro"])
    if r.returncode == 0:
        return [sys.executable, "-m", "xacro.cli"]
    return None


def expand(model: dict, xacro_cmd: list[str], out: Path) -> str | None:
    src = SOURCES / model["source"]
    if not src.is_file():
        return f"source missing: {src.relative_to(REPO)}"
    r = run(xacro_cmd + [str(src), "-o", str(out)], cwd=REPO, env=xacro_env())
    if r.returncode != 0 or not out.exists():
        tail = [l for l in (r.stderr or r.stdout).strip().splitlines()
                if not l.startswith(("in file", "included from"))]
        return tail[-1][:180] if tail else "xacro failed"
    return None


# =========================================================================
# meshes
# =========================================================================

class MeshProcessor:
    """Decimates heavy CAD meshes and builds convex-hull collision proxies.

    Every processed mesh is cached by (source file, role) so a mesh shared by
    several models is only computed once, and so a mesh used as both visual and
    collision gets the two different treatments it needs.
    """

    def __init__(self, enabled: bool):
        self.enabled = enabled
        self.cache: dict[tuple[str, str], tuple[Path, str]] = {}
        self.stats = {"decimated": 0, "hulled": 0, "copied": 0,
                      "export_failed": 0, "grew": 0, "reencoded": 0, "distorted": 0,
                      "over_budget": 0, "bytes_in": 0, "bytes_out": 0}
        self.failures: list[str] = []
        self.over_budget: list[str] = []
        self.work = SOURCES / "meshcache"
        self.work.mkdir(parents=True, exist_ok=True)
        if enabled:
            import trimesh  # noqa: F401

    # -- error metric ----------------------------------------------------
    @staticmethod
    def _error(orig, dec, n=30000):
        import numpy as np, trimesh
        from scipy.spatial import cKDTree
        a, _ = trimesh.sample.sample_surface(orig, n)
        b, _ = trimesh.sample.sample_surface(dec, n)
        return float(np.percentile(cKDTree(b).query(a)[0], 95))

    def _decimate(self, mesh):
        """Most aggressive reduction whose sampled surface error stays in budget.

        Returns (mesh, achieved relative error, whether the budget was met)."""
        import numpy as np, fast_simplification, trimesh
        diag = float(np.linalg.norm(mesh.bounds[1] - mesh.bounds[0])) or 1.0
        verts = mesh.vertices.astype(np.float64)
        faces = mesh.faces.astype(np.int32)

        def simplify(tr):
            v, f = fast_simplification.simplify(verts, faces, target_reduction=tr)
            return trimesh.Trimesh(vertices=v, faces=f, process=False)

        src_extents = mesh.extents

        def bbox_drift(cand):
            return float(np.abs(cand.extents - src_extents).max()) / diag

        floor_mesh = simplify(LADDER[-1])
        floor = self._error(mesh, floor_mesh) / diag
        budget = max(ERR_ABS, floor * ERR_SLACK)

        tried = []
        for tr in LADDER:
            cand = simplify(tr)
            if len(cand.faces) >= len(mesh.faces):
                continue
            err = self._error(mesh, cand) / diag
            # The surface metric is a 95th percentile, so it barely moves when
            # decimation eats a single thin protrusion — but the bounding box
            # does. Both have to hold: the TurtleBot3 burger base and the FTC
            # chassis each lose a mast to a reduction the error budget accepts.
            if err <= budget and bbox_drift(cand) <= EXTENT_TOLERANCE:
                return cand, err, True
            tried.append((cand, err))

        tried = [(c, e) for c, e in tried if bbox_drift(c) <= EXTENT_TOLERANCE] or tried

        # Nothing met the budget. Take the gentlest candidate that still fits
        # the face cap — best fidelity we can afford — rather than the most
        # aggressive one the loop happened to end on.
        under_cap = [(c, e) for c, e in tried if len(c.faces) <= MAX_FACES]
        if under_cap:
            cand, err = min(under_cap, key=lambda ce: ce[1])
            return cand, err, False
        if tried:
            cand, err = min(tried, key=lambda ce: len(ce[0].faces))
            return cand, err, False
        return floor_mesh, floor, False

    @staticmethod
    def _hull(mesh):
        try:
            return mesh.convex_hull
        except Exception:
            return None

    @staticmethod
    def _extent_drift(source_extents, written: Path):
        """Relative difference between the source and written bounding boxes."""
        import numpy as np, trimesh
        try:
            back = trimesh.load(str(written))
        except Exception:
            return None
        got = getattr(back, "extents", None)
        if got is None or source_extents is None:
            return None
        src = np.asarray(source_extents, dtype=float)
        got = np.asarray(got, dtype=float)
        if src.shape != got.shape:
            return None
        diag = float(np.linalg.norm(src))
        if diag <= 0:
            return None
        return float(np.abs(got - src).max()) / diag

    # -- public ----------------------------------------------------------
    def get(self, src: Path, role: str, hull: bool = False) -> tuple[Path, str]:
        """Return (path to processed mesh, one-word note) for `src` in `role`."""
        key = (str(src), role, hull)
        if key in self.cache:
            return self.cache[key]
        result = self._process(src, role, hull)
        self.cache[key] = result
        return result

    def _process(self, src: Path, role: str, hull: bool) -> tuple[Path, str]:
        size = src.stat().st_size
        self.stats["bytes_in"] += size
        # A hull is cheap and worth building at any size; decimation is not.
        if not self.enabled or (size < DECIMATE_MIN_BYTES and not hull):
            self.stats["copied"] += 1
            self.stats["bytes_out"] += size
            return src, ""

        import trimesh
        stem, ext = src.stem, src.suffix.lower()
        out_ext = REENCODE.get(ext, ext)
        # The cache key must include the full source path: several upstream
        # models ship a mesh called collision.stl, and keying on the stem alone
        # silently hands one model another model's geometry.
        digest = hashlib.sha1(f"{src}\0{role}\0{hull}".encode()).hexdigest()[:12]
        out = self.work / f"{stem}__{role}__{digest}{out_ext}"
        note_file = self.work / f"{out.name}.note"
        if out.exists() and note_file.exists():
            self.stats["bytes_out"] += out.stat().st_size
            note = note_file.read_text()
            self.stats["hulled" if note == "hull" else "decimated"] += 1
            return out, note

        loaded = trimesh.load(str(src))
        scene = isinstance(loaded, trimesh.Scene)
        if scene:
            # Bake the scene-graph transform into each geometry. `scene.geometry`
            # hands back meshes in their own local frames; the node transform
            # that places, rotates and scales them lives in `scene.graph`.
            # Dropping it silently rotated the Create 3 body 90 degrees and
            # scaled it by 100.
            geoms = []
            for node in loaded.graph.nodes_geometry:
                transform, gname = loaded.graph[node]
                g = loaded.geometry[gname].copy()
                g.apply_transform(transform)
                geoms.append((node, g))
            if not geoms:
                geoms = list(loaded.geometry.items())
        else:
            geoms = [(None, loaded)]
        source_extents = loaded.extents if scene else loaded.extents

        note = ""
        processed = []
        for name, g in geoms:
            if getattr(g, "faces", None) is None or len(g.faces) == 0:
                processed.append((name, g))
                continue
            new = self._hull(g) if hull else None
            if new is not None:
                note = "hull"
            else:
                new, err, met = self._decimate(g)
                note = note or "decimated"
                if not met:
                    self.stats["over_budget"] += 1
                    self.over_budget.append(
                        f"{src.name}: {len(g.faces)} -> {len(new.faces)} faces, "
                        f"{err:.1%} of bbox diagonal (budget not met)")
            # carry the original material across; these meshes have no UVs
            mat = getattr(getattr(g, "visual", None), "material", None)
            if mat is not None:
                try:
                    new.visual = trimesh.visual.TextureVisuals(material=mat)
                except Exception:
                    pass
            processed.append((name, new))

        # A single-geometry Scene is written as a bare mesh: trimesh cannot
        # write a Scene to COLLADA at all, and unwrapping keeps that path open.
        if scene and len(processed) > 1:
            export = trimesh.Scene()
            for name, g in processed:
                export.add_geometry(g, geom_name=name)
        else:
            export = processed[0][1]

        try:
            export.export(str(out))
        except Exception as exc:
            self.stats["export_failed"] += 1
            self.failures.append(f"{src.name}: {type(exc).__name__}: {exc}")
            self.stats["copied"] += 1
            self.stats["bytes_out"] += size
            return src, ""

        # never let "optimisation" make a file bigger
        if out.stat().st_size >= size:
            out.unlink(missing_ok=True)
            self.stats["grew"] += 1
            self.stats["copied"] += 1
            self.stats["bytes_out"] += size
            return src, ""

        # Verify the thing we wrote still occupies the same space as the thing
        # we read. A decimated mesh shrinks slightly; one that has lost a scene
        # transform, an axis or a unit conversion does not, and that is exactly
        # the failure this catches. Hulls legitimately differ, so skip them.
        if not hull:
            drift = self._extent_drift(source_extents, out)
            if drift is not None and drift > EXTENT_TOLERANCE:
                out.unlink(missing_ok=True)
                self.stats["distorted"] += 1
                self.failures.append(
                    f"{src.name}: output bounding box differs from source by "
                    f"{drift:.1%}; kept the original")
                self.stats["copied"] += 1
                self.stats["bytes_out"] += size
                return src, ""

        note_file.write_text(note)
        self.stats["bytes_out"] += out.stat().st_size
        self.stats["hulled" if note == "hull" else "decimated"] += 1
        if out_ext != ext:
            self.stats["reencoded"] += 1
        return out, note


# =========================================================================
# URI resolution and rewriting
# =========================================================================

def package_index() -> dict[str, Path]:
    idx: dict[str, Path] = {}
    for root in (SOURCES / "checkout", SOURCES / "deps"):
        if not root.is_dir():
            continue
        for pkg in root.rglob("package.xml"):
            try:
                name = ET.parse(pkg).getroot().findtext("name")
            except Exception:
                name = None
            idx.setdefault(name or pkg.parent.name, pkg.parent)
            idx.setdefault(pkg.parent.name, pkg.parent)
    return idx


def resolve_uri(uri: str, index: dict[str, Path], base: Path) -> Path | None:
    if uri.startswith("package://"):
        pkg, _, rel = uri[len("package://"):].partition("/")
        root = index.get(pkg)
        return (root / rel) if root else None
    if uri.startswith("file://"):
        return Path(uri[len("file://"):])
    if uri.startswith("model://"):
        return None
    return (base / uri) if uri else None


def flat_name(src: Path, taken: dict[str, Path], suffix: str = "",
              ext: str | None = None) -> str:
    """A unique flat filename for `src` within one model's meshes/ directory.
    `ext` overrides the source extension when the mesh was re-encoded."""
    stem = src.stem
    ext = ext or src.suffix
    cand = f"{stem}{suffix}{ext}"
    if taken.get(cand) in (None, src):
        taken[cand] = src
        return cand
    parent = src.parent.name
    cand = f"{parent}_{stem}{suffix}{ext}"
    n = 2
    while taken.get(cand) not in (None, src):
        cand = f"{parent}_{stem}{suffix}_{n}{ext}"
        n += 1
    taken[cand] = src
    return cand


def dedupe_sensor_names(urdf: Path) -> list[str]:
    """sdformat requires sensor names to be unique across a whole model, but a
    xacro macro that hard-codes its sensor name produces duplicates the moment
    the macro is instantiated twice. linorobot2's vattenkar mounts two lidars
    this way and the model is rejected outright. Renaming the later duplicates
    is the only repair that keeps both sensors."""
    tree = ET.parse(urdf)
    root = tree.getroot()
    seen: dict[str, int] = {}
    renamed: list[str] = []
    for sensor in root.iter("sensor"):
        name = sensor.get("name")
        if not name:
            continue
        if name in seen:
            seen[name] += 1
            new = f"{name}_{seen[name]}"
            while new in seen:
                seen[name] += 1
                new = f"{name}_{seen[name]}"
            sensor.set("name", new)
            seen[new] = 0
            renamed.append(f"{name} -> {new}")
        else:
            seen[name] = 0
    if renamed:
        tree.write(urdf, encoding="utf-8", xml_declaration=True)
    return renamed


def rewrite_meshes(urdf: Path, slug: str, dest: Path, index: dict[str, Path],
                   meshes: MeshProcessor, warnings: list[str],
                   hull_names: set[str]) -> int:
    """Copy every referenced mesh into `dest/meshes/` and repoint the URDF at
    `model://<slug>/meshes/...`. Returns the number of distinct meshes."""
    tree = ET.parse(urdf)
    root = tree.getroot()
    taken: dict[str, Path] = {}
    written: dict[tuple[str, str], str] = {}
    meshdir = dest / "meshes"

    for link in root.iter("link"):
        for role in ("visual", "collision"):
            for el in link.findall(role):
                for mesh in el.iter("mesh"):
                    uri = mesh.get("filename") or ""
                    if not uri:
                        continue
                    src = resolve_uri(uri, index, urdf.parent)
                    if src is None or not src.exists():
                        warnings.append(f"unresolved mesh {uri}")
                        continue
                    hull = role == "collision" and src.name in hull_names
                    key = (str(src), role, hull)
                    if key not in written:
                        processed, note = meshes.get(src, role, hull)
                        suffix = "_hull" if note == "hull" else ""
                        name = flat_name(src, taken, suffix, processed.suffix)
                        meshdir.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(processed, meshdir / name)
                        written[key] = name
                    mesh.set("filename", f"model://{slug}/meshes/{written[key]}")

    tree.write(urdf, encoding="utf-8", xml_declaration=True)
    return len(set(written.values()))


# =========================================================================
# emit
# =========================================================================

def normalize_sdf(text: str) -> str:
    """Repair the namespace prefixes sdformat's printer emits but never declares.

    `gz sdf -p` writes attributes such as `ns0:expressed_in` with no matching
    xmlns declaration, which makes the output ill-formed XML: every strict
    parser rejects it, even though Gazebo's own lenient reader does not. Rename
    the generated prefixes to `gz:` and declare it once on the root element.
    """
    prefixes = set(re.findall(
        r"<[A-Za-z0-9_]+\s[^>]*?\b(ns\d+):[A-Za-z0-9_]+\s*=", text))
    for p in prefixes:
        text = re.sub(rf"\b{p}:([A-Za-z0-9_]+)\s*=", r"gz:\1=", text)
    if prefixes and "xmlns:gz" not in text:
        text = re.sub(r"(<sdf\b[^>]*?)>",
                      r'\1 xmlns:gz="http://gazebosim.org/schema">',
                      text, count=1)
    return text


def prune_loop_joints(sdf: Path) -> list[str]:
    """Drop generated joints that give a link a second parent.

    sdformat turns a URDF `<mimic>` into a `gearbox` joint between the two
    coupled links. That is a genuine kinematic loop, and DART — Gazebo's
    default physics engine — refuses to build the model at all, so a model with
    mimic joints fails to load outright. Upstream implemented the coupling with
    a Gazebo Classic plugin that does not exist for Harmonic either, so the
    coupling is unavailable regardless; dropping the joint at least leaves a
    model that loads and simulates. The URDF keeps the `<mimic>` tags, which is
    what ros2_control reads.
    """
    tree = ET.parse(sdf)
    root = tree.getroot()
    removed = []
    for model in root.iter("model"):
        joints = model.findall("joint")
        parents: dict[str, str] = {}
        for j in joints:
            child = j.findtext("child")
            if child and j.get("type") != "gearbox":
                parents.setdefault(child, j.get("name") or "?")
        for j in joints:
            child = j.findtext("child")
            if j.get("type") == "gearbox" and child in parents:
                model.remove(j)
                removed.append(f"{j.get('name')} ({parents[child]} already parents {child})")
    if removed:
        tree.write(sdf, encoding="utf-8", xml_declaration=True)
    return removed


def to_sdf(urdf: Path, out: Path, gz: str | None) -> str | None:
    if not gz:
        return "gz not available"
    env = dict(os.environ)
    env["GZ_SIM_RESOURCE_PATH"] = str(MODELS)
    r = run([gz, "sdf", "-p", str(urdf)], env=env)
    if r.returncode != 0 or "<sdf version" not in r.stdout:
        err = (r.stderr or r.stdout).strip().splitlines()
        return err[-1][:180] if err else "gz sdf failed"
    out.write_text(normalize_sdf(r.stdout))
    return None


def sdf_version(path: Path) -> str:
    try:
        root = ET.parse(path).getroot()
        return root.get("version") or "1.11"
    except Exception:
        return "1.11"


def write_model_config(dest: Path, model: dict, sdf_ver: str) -> None:
    repo, sha, lic = catalog.SOURCES[model["origin"]]
    desc = model["blurb"]
    if repo:
        desc += f"\n\n    Upstream: {repo} @ {sha}"
    if lic:
        desc += f"\n    Licence:  {lic}"
    cfg = ET.Element("model")
    ET.SubElement(cfg, "name").text = model["title"]
    ET.SubElement(cfg, "version").text = "1.0"
    sdf = ET.SubElement(cfg, "sdf")
    sdf.set("version", sdf_ver)
    sdf.text = "model.sdf"
    ET.SubElement(cfg, "description").text = desc
    ET.indent(cfg, space="  ")
    dest.joinpath("model.config").write_text(
        '<?xml version="1.0"?>\n' + ET.tostring(cfg, encoding="unicode") + "\n")


def write_upstream(dest: Path, model: dict, notes: list[str]) -> None:
    repo, sha, lic = catalog.SOURCES[model["origin"]]
    lines = [f"# {model['title']}", "", model["blurb"], ""]
    lines += ["## Provenance", ""]
    if repo:
        path = model.get("upstream_path") or model["source"].split("/", 1)[1]
        lines += [f"- Upstream: {repo}",
                  f"- Commit:   `{sha}`",
                  f"- Path:     `{path}`"]
    else:
        lines += ["- Authored in this repository."]
    lines += [f"- Licence:  {lic or 'none stated upstream — ask before redistributing'}", ""]
    lines += ["## Generated files", "",
              "`model.sdf` and `urdf/` are produced by `tools/build_collection.py`;",
              "edit the catalogue or the upstream pin, not these.", ""]
    if notes:
        lines += ["## Build notes", ""] + [f"- {n}" for n in notes] + [""]
    dest.joinpath("UPSTREAM.md").write_text("\n".join(lines))


def copy_extras(dest: Path, model: dict) -> None:
    origin = model["origin"]
    licrel = catalog.LICENSE_FILES.get(origin)
    if licrel:
        src = SOURCES / "checkout" / licrel
        if src.is_file():
            shutil.copy2(src, dest / "LICENSE")
    for rel, name in catalog.CONTROLLER_CONFIG.get(model["slug"], []):
        src = SOURCES / "checkout" / rel
        if src.is_file():
            (dest / "config").mkdir(exist_ok=True)
            shutil.copy2(src, dest / "config" / name)


# =========================================================================
# per-model build
# =========================================================================

def build_xacro_model(model: dict, xacro_cmd, index, meshes, gz) -> tuple[bool, list[str]]:
    slug = model["slug"]
    dest = MODELS / slug
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    notes: list[str] = []
    if model.get("patched"):
        notes.append(model["patched"])

    urdf = dest / "urdf" / f"{slug}.urdf"
    urdf.parent.mkdir(parents=True)
    err = expand(model, xacro_cmd, urdf)
    if err:
        shutil.rmtree(dest, ignore_errors=True)
        return False, [err]

    renamed = dedupe_sensor_names(urdf)
    if renamed:
        notes.append("Duplicate sensor names, which sdformat rejects outright, "
                     "were made unique: " + "; ".join(renamed) + ". Upstream "
                     "hard-codes the name inside a macro instantiated twice.")

    hull_names = set(model.get("hull", ()))
    nmesh = rewrite_meshes(urdf, slug, dest, index, meshes, notes, hull_names)
    if hull_names:
        notes.append("Collision geometry for " + ", ".join(sorted(hull_names))
                     + " was replaced by its convex hull, which is a faster and "
                       "adequate proxy for a closed robot-body shell.")
    err = to_sdf(urdf, dest / "model.sdf", gz)
    if err:
        notes.append(f"model.sdf not generated: {err}")
        ver = "1.11"
    else:
        ver = sdf_version(dest / "model.sdf")
        notes.append(
            "Converted from URDF by sdformat, which lumps fixed-joint children "
            "into their parent link and keeps their names as <frame> entries. "
            "`urdf/` has the unlumped tree.")
        pruned = prune_loop_joints(dest / "model.sdf")
        if pruned:
            notes.append(
                "Dropped generated gearbox joints that gave a link a second "
                "parent, which DART rejects outright: " + "; ".join(pruned)
                + ". These come from URDF <mimic> tags, which `urdf/` still "
                  "carries; the coupling needed a Gazebo Classic plugin that "
                  "is unavailable for Harmonic in any case.")
    write_model_config(dest, model, ver)
    write_upstream(dest, model, notes)
    copy_extras(dest, model)
    log(f"  ok    {slug:<26} {nmesh:>2} meshes"
        + (f"  ({len(notes)} notes)" if err else ""))
    return True, []


def build_sdf_model(model: dict, index, meshes, gz) -> tuple[bool, list[str]]:
    """An upstream Gazebo model directory: convert its SDF forward and process
    the meshes it points at."""
    slug = model["slug"]
    src = SOURCES / model["source"]
    if not src.is_dir():
        return False, [f"source missing: {src}"]
    dest = MODELS / slug
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    notes: list[str] = []

    src_sdf = src / "model.sdf"
    old_ver = sdf_version(src_sdf)
    staged = dest / "model.sdf"

    # Apply any documented source patch before conversion, into a scratch copy —
    # never in place, the checkout stays pristine.
    patches = model.get("sdf_patch") or []
    if patches:
        text = src_sdf.read_text()
        for old, new in patches:
            if old not in text:
                notes.append(f"patch did not apply (upstream changed?): {old}")
                continue
            text = text.replace(old, new)
        patched_dir = SOURCES / "patched" / slug
        patched_dir.mkdir(parents=True, exist_ok=True)
        src_sdf = patched_dir / "model.sdf"
        src_sdf.write_text(text)
        if model.get("patched"):
            notes.append(model["patched"])

    if gz:
        env = dict(os.environ)
        env["GZ_SIM_RESOURCE_PATH"] = str(src.parent)
        r = run([gz, "sdf", "-p", str(src_sdf)], env=env)
        if r.returncode == 0 and "<sdf version" in r.stdout:
            staged.write_text(normalize_sdf(r.stdout))
            new_ver = sdf_version(staged)
            notes.append(f"SDF upgraded from {old_ver} to {new_ver} by sdformat.")
        else:
            shutil.copy2(src_sdf, staged)
            notes.append(f"SDF left at {old_ver}; sdformat declined to convert it.")
    else:
        shutil.copy2(src_sdf, staged)

    # rewrite mesh <uri> entries and process the meshes they point at
    hull_names = set(model.get("hull", ()))
    tree = ET.parse(staged)
    root = tree.getroot()
    taken: dict[str, Path] = {}
    written: dict[tuple[str, str], str] = {}
    meshdir = dest / "meshes"
    for parent_tag, role in (("visual", "visual"), ("collision", "collision")):
        for el in root.iter(parent_tag):
            for mesh in el.iter("mesh"):
                uri_el = mesh.find("uri")
                if uri_el is None or not (uri_el.text or "").strip():
                    continue
                uri = uri_el.text.strip()
                if uri.startswith("model://"):
                    rest = uri[len("model://"):]
                    _, _, rel = rest.partition("/")
                    real = src / rel
                else:
                    real = (src / uri)
                if not real.exists():
                    notes.append(f"unresolved mesh {uri}")
                    continue
                hull = role == "collision" and real.name in hull_names
                key = (str(real), role, hull)
                if key not in written:
                    processed, note = meshes.get(real, role, hull)
                    suffix = "_hull" if note == "hull" else ""
                    name = flat_name(real, taken, suffix, processed.suffix)
                    meshdir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(processed, meshdir / name)
                    written[key] = name
                uri_el.text = f"model://{slug}/meshes/{written[key]}"
    tree.write(staged, encoding="utf-8", xml_declaration=True)

    write_model_config(dest, model, sdf_version(staged))
    write_upstream(dest, model, notes)
    copy_extras(dest, model)
    log(f"  ok    {slug:<26} {len(set(written.values())):>2} meshes")
    return True, []


# =========================================================================
# main
# =========================================================================

def do_build(only: list[str]) -> int:
    xacro_cmd = find_xacro()
    gz = shutil.which("gz")
    try:
        import trimesh  # noqa: F401
        import fast_simplification  # noqa: F401
        import scipy  # noqa: F401
        mesh_ok = True
    except ImportError:
        mesh_ok = False

    if not xacro_cmd:
        log("error: xacro not found. `pip install xacro` or source a ROS 2 setup.bash")
        return 1
    if not gz:
        log("warning: gz not on PATH — model.sdf will not be generated")
    if not mesh_ok:
        log("warning: trimesh/fast-simplification/scipy missing — meshes copied verbatim")

    link_authored()
    prepare_overlays()
    index = package_index()
    meshes = MeshProcessor(mesh_ok)

    wanted = [m for m in catalog.MODELS if not only or m["slug"] in only]
    if only:
        unknown = set(only) - {m["slug"] for m in catalog.MODELS}
        if unknown:
            log(f"error: unknown model(s): {', '.join(sorted(unknown))}")
            return 1
    MODELS.mkdir(exist_ok=True)
    log(f"building {len(wanted)} models into {MODELS.relative_to(REPO)}/")

    failures = []
    for model in wanted:
        try:
            if model["kind"] == "sdf":
                ok, errs = build_sdf_model(model, index, meshes, gz)
            else:
                ok, errs = build_xacro_model(model, xacro_cmd, index, meshes, gz)
        except Exception as exc:  # keep going; report at the end
            ok, errs = False, [f"{type(exc).__name__}: {exc}"]
        if not ok:
            failures.append((model["slug"], errs))
            log(f"  FAIL  {model['slug']:<26} {errs[0] if errs else ''}")

    s = meshes.stats
    log("")
    log(f"meshes: {s['decimated']} decimated, {s['hulled']} hulled, {s['copied']} copied verbatim")
    if s["bytes_in"]:
        log(f"        {s['bytes_in']/1e6:.1f} MB -> {s['bytes_out']/1e6:.1f} MB "
            f"({100*(1-s['bytes_out']/s['bytes_in']):.0f}% smaller)")
    if s["grew"]:
        log(f"        {s['grew']} mesh(es) got bigger when re-encoded and were kept as-is")
    if s["distorted"]:
        log(f"        {s['distorted']} mesh(es) came back geometrically wrong "
            f"and were kept unprocessed:")
        for f in [x for x in meshes.failures if "bounding box" in x][:8]:
            log(f"          {f}")
    if s["export_failed"]:
        # This used to fail silently and quietly skipped every COLLADA file.
        log(f"        {s['export_failed']} mesh(es) could not be re-exported "
            f"and were copied unprocessed:")
        for f in meshes.failures[:8]:
            log(f"          {f}")
    total = sum(f.stat().st_size for f in MODELS.rglob("*") if f.is_file())
    log(f"models/ is {total/1e6:.1f} MB")
    if failures:
        log("")
        log(f"{len(failures)} failed:")
        for slug, errs in failures:
            log(f"  {slug}: {errs[0] if errs else ''}")
    return len(failures)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fetch", action="store_true", help="refresh the pinned source checkouts")
    ap.add_argument("--build", action="store_true", help="convert checkouts into models/")
    ap.add_argument("--all", action="store_true", help="--fetch then --build")
    ap.add_argument("--force", action="store_true", help="refetch sources that already exist")
    ap.add_argument("models", nargs="*", help="limit --build to these slugs")
    args = ap.parse_args()

    if not (args.fetch or args.build or args.all):
        ap.print_help()
        return 2
    rc = 0
    if args.fetch or args.all:
        rc |= do_fetch(args.force)
    if args.build or args.all:
        rc |= do_build(args.models)
    return rc


if __name__ == "__main__":
    sys.exit(main())
