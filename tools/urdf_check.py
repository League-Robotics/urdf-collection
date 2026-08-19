#!/usr/bin/env python3
"""Sanity-check a URDF without needing ROS installed.

Catches the things that actually waste an afternoon:

  * XML that will not parse
  * more than one root link, or a cycle in the joint tree
  * links with no inertial block, zero mass, or an inertia tensor that is
    not physically possible (Gazebo will happily accept these and then
    behave insanely)
  * mesh files referenced by package:// or file:// that are not on disk
  * axis vectors that are not unit length
  * duplicate link or joint names

Usage:
    python3 urdf_check.py FILE.urdf [FILE2.urdf ...]
    python3 urdf_check.py --tree FILE.urdf     # also print the link tree
    python3 urdf_check.py models/              # walk a directory

xacro files are skipped unless `xacro` is on PATH, in which case they are
expanded to a temp file first.
"""

from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

RESET, RED, YEL, GRN, DIM = "\033[0m", "\033[31m", "\033[33m", "\033[32m", "\033[2m"
if not sys.stdout.isatty():
    RESET = RED = YEL = GRN = DIM = ""


class Report:
    def __init__(self, path: str):
        self.path = path
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.info: list[str] = []

    def error(self, msg): self.errors.append(msg)
    def warn(self, msg): self.warnings.append(msg)
    def note(self, msg): self.info.append(msg)

    def print(self) -> bool:
        status = f"{RED}FAIL{RESET}" if self.errors else (
            f"{YEL}WARN{RESET}" if self.warnings else f"{GRN}OK{RESET}")
        print(f"[{status}] {self.path}")
        for line in self.info:
            print(f"       {DIM}{line}{RESET}")
        for w in self.warnings:
            print(f"  {YEL}warn{RESET}  {w}")
        for e in self.errors:
            print(f"  {RED}error{RESET} {e}")
        return not self.errors


def resolve_mesh(uri: str, urdf_path: str, package_roots: dict[str, str],
                 model_roots: list[str] | None = None) -> str | None:
    """Best-effort resolution of a mesh URI to a filesystem path."""
    if uri.startswith("package://"):
        rest = uri[len("package://"):]
        pkg, _, tail = rest.partition("/")
        root = package_roots.get(pkg)
        return os.path.join(root, tail) if root else None
    if uri.startswith("model://"):
        # Resolvable whenever we can see the model root the way Gazebo would,
        # i.e. the directory that GZ_SIM_RESOURCE_PATH would point at.
        rest = uri[len("model://"):]
        model, _, tail = rest.partition("/")
        for root in (model_roots or []):
            cand = os.path.join(root, model, tail)
            if os.path.exists(cand):
                return cand
        return None
    if uri.startswith("file://"):
        return uri[len("file://"):]
    return os.path.join(os.path.dirname(urdf_path), uri)


def find_model_roots(start: str) -> list[str]:
    """Directories that behave like a Gazebo model database — a directory whose
    children are model directories containing model.config. GZ_SIM_RESOURCE_PATH
    is honoured first, exactly as Gazebo itself would."""
    roots: list[str] = []
    for p in os.environ.get("GZ_SIM_RESOURCE_PATH", "").split(os.pathsep):
        if p and os.path.isdir(p):
            roots.append(p)
    d = os.path.abspath(start)
    if os.path.isfile(d):
        d = os.path.dirname(d)
    for _ in range(6):
        if not d or d == "/":
            break
        try:
            entries = [e for e in os.scandir(d) if e.is_dir()]
        except OSError:
            break
        if any(os.path.isfile(os.path.join(e.path, "model.config")) for e in entries):
            if d not in roots:
                roots.append(d)
        d = os.path.dirname(d)
    return roots


def find_package_roots(start: str) -> dict[str, str]:
    """Map package name -> directory for every package.xml at or above start."""
    roots: dict[str, str] = {}
    search = [start]
    d = os.path.abspath(start)
    for _ in range(6):
        d = os.path.dirname(d)
        if d in ("/", ""):
            break
        search.append(d)
    for base in search:
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [x for x in dirnames if x not in (".git", "build", "install", "log")]
            if "package.xml" in filenames:
                try:
                    name = ET.parse(os.path.join(dirpath, "package.xml")).findtext("name")
                except ET.ParseError:
                    continue
                if name and name not in roots:
                    roots[name] = dirpath
    return roots


def check_meshes(uris, rep: Report, path: str, package_roots: dict[str, str],
                 model_roots: list[str] | None) -> None:
    missing, unresolvable = [], []
    for uri in uris:
        uri = (uri or "").strip()
        if not uri:
            continue
        resolved = resolve_mesh(uri, path, package_roots, model_roots)
        if resolved is None:
            unresolvable.append(uri)
        elif not os.path.exists(resolved):
            missing.append(uri)
    for m in sorted(set(missing))[:10]:
        rep.error(f"mesh not found: {m}")
    if len(set(missing)) > 10:
        rep.error(f"... and {len(set(missing)) - 10} more missing meshes")
    if unresolvable:
        rep.warn(f"{len(unresolvable)} mesh URI(s) could not be resolved; set "
                 f"GZ_SIM_RESOURCE_PATH to the directory holding the models")


def check_sdf(root, rep: Report, path: str, model_roots: list[str] | None) -> bool:
    """SDF is checked far more lightly than URDF: sdformat already rejects the
    structural mistakes this tool exists to catch in hand-written URDF. What is
    worth checking is that the meshes a model points at are actually shipped
    with it, which is the failure mode of a relocated model."""
    models = root.findall("model")
    if not models:
        rep.warn("no <model> element")
    for model in models:
        links = model.findall("link")
        joints = model.findall("joint")
        rep.note(f"model '{model.get('name')}': "
                 f"{len(links)} links, {len(joints)} joints "
                 f"(sdf {root.get('version', '?')})")
        for link in links:
            if link.find("inertial") is None and (
                    link.find("collision") is not None or link.find("visual") is not None):
                rep.warn(f"link '{link.get('name')}' has geometry but no <inertial>")

    # Only <uri> inside a <mesh>. SDF also puts <uri> under <material><script>,
    # where it names a Gazebo Classic material script rather than a file that
    # has to exist here.
    check_meshes((u.text for m in root.iter("mesh") for u in m.iter("uri")),
                 rep, path, {}, model_roots)

    text = ET.tostring(root, encoding="unicode")
    if "libgazebo_ros" in text:
        rep.note("uses Gazebo Classic plugins (libgazebo_ros*) - end of life, "
                 "needs porting for Gazebo Sim")
    if "gz-sim-" in text or "gz::sim" in text:
        rep.note("uses Gazebo Sim (gz-sim) plugins")
    if "ignition-gazebo" in text or "ignition::gazebo" in text:
        rep.note("uses Ignition-era plugin names; rename to gz-* for Harmonic+")
    return rep.print()


def check_inertia(link, rep: Report):
    name = link.get("name")
    inertial = link.find("inertial")
    if inertial is None:
        # A pure frame link with no visual/collision is legitimate.
        if link.find("visual") is None and link.find("collision") is None:
            return
        rep.warn(f"link '{name}' has visual/collision geometry but no <inertial>; "
                 f"Gazebo will drop it or give it a default mass")
        return

    mass_el = inertial.find("mass")
    mass = float(mass_el.get("value")) if mass_el is not None else 0.0
    if mass <= 0:
        rep.error(f"link '{name}' has mass {mass}")
        return

    i = inertial.find("inertia")
    if i is None:
        rep.error(f"link '{name}' has <inertial> with no <inertia>")
        return

    v = {k: float(i.get(k, 0.0)) for k in
         ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")}
    ixx, iyy, izz = v["ixx"], v["iyy"], v["izz"]

    if min(ixx, iyy, izz) <= 0:
        rep.error(f"link '{name}': diagonal inertia must be positive, got "
                  f"ixx={ixx} iyy={iyy} izz={izz}")
        return

    # Triangle inequality: any two principal moments must sum to at least the
    # third, or no rigid body has that tensor.
    tol = 1e-12
    for a, b, c, names in ((ixx, iyy, izz, "ixx+iyy >= izz"),
                           (iyy, izz, ixx, "iyy+izz >= ixx"),
                           (ixx, izz, iyy, "ixx+izz >= iyy")):
        if a + b + tol < c:
            rep.warn(f"link '{name}': inertia violates {names} "
                     f"({a:.3g}+{b:.3g} < {c:.3g}); no real body has this tensor")

    if mass > 0 and max(ixx, iyy, izz) / mass > 100:
        rep.warn(f"link '{name}': inertia/mass ratio looks implausible "
                 f"(max I={max(ixx, iyy, izz):.3g}, m={mass})")


def check_file(path: str, show_tree: bool, package_roots: dict[str, str],
               model_roots: list[str] | None = None,
               display_path: str | None = None) -> bool:
    rep = Report(display_path or path)

    try:
        tree = ET.parse(path)
    except ET.ParseError as e:
        rep.error(f"XML parse error: {e}")
        return rep.print()

    root = tree.getroot()
    if root.tag == "sdf":
        return check_sdf(root, rep, path, model_roots)
    if root.tag != "robot":
        rep.error(f"root element is <{root.tag}>, expected <robot> or <sdf>")
        return rep.print()

    links = root.findall("link")
    joints = root.findall("joint")
    link_names = [l.get("name") for l in links]
    joint_names = [j.get("name") for j in joints]

    for names, kind in ((link_names, "link"), (joint_names, "joint")):
        dupes = {n for n in names if names.count(n) > 1}
        for d in dupes:
            rep.error(f"duplicate {kind} name '{d}'")

    rep.note(f"robot '{root.get('name')}': {len(links)} links, {len(joints)} joints")

    # ---- kinematic tree ----
    parent_of: dict[str, str] = {}
    for j in joints:
        p = j.find("parent")
        c = j.find("child")
        if p is None or c is None:
            rep.error(f"joint '{j.get('name')}' missing parent or child")
            continue
        pl, cl = p.get("link"), c.get("link")
        for l in (pl, cl):
            if l not in link_names:
                rep.error(f"joint '{j.get('name')}' references undefined link '{l}'")
        if cl in parent_of:
            rep.error(f"link '{cl}' has two parents "
                      f"('{parent_of[cl]}' and '{j.get('name')}')")
        else:
            parent_of[cl] = j.get("name")

        jtype = j.get("type")
        axis = j.find("axis")
        if jtype in ("revolute", "continuous", "prismatic"):
            if axis is None:
                rep.warn(f"joint '{j.get('name')}' type={jtype} has no <axis>; "
                         f"defaults to (1,0,0)")
            else:
                xyz = [float(x) for x in axis.get("xyz", "1 0 0").split()]
                norm = math.sqrt(sum(x * x for x in xyz))
                if abs(norm - 1.0) > 1e-6:
                    rep.warn(f"joint '{j.get('name')}' axis is not unit length "
                             f"(|axis|={norm:.4f})")
        if jtype in ("revolute", "prismatic") and j.find("limit") is None:
            rep.error(f"joint '{j.get('name')}' type={jtype} requires <limit>")

    roots = [n for n in link_names if n not in parent_of]
    if not links:
        rep.warn("no <link> elements; this is probably a xacro include fragment "
                 "(properties or macros), not a standalone robot")
        roots = []
    elif len(roots) == 0:
        rep.error("no root link: the joint graph contains a cycle")
    elif len(roots) > 1:
        rep.error(f"{len(roots)} root links ({', '.join(sorted(roots))}); "
                  f"a URDF must be a single connected tree")
    else:
        rep.note(f"root link: {roots[0]}")

    # ---- inertials ----
    for l in links:
        check_inertia(l, rep)

    total_mass = sum(
        float(l.find("inertial/mass").get("value"))
        for l in links if l.find("inertial/mass") is not None)
    if total_mass:
        rep.note(f"total mass: {total_mass:.3f} kg")

    # ---- meshes ----
    check_meshes((m.get("filename", "") for m in root.iter("mesh")),
                 rep, path, package_roots, model_roots)

    # ---- plugin flavour, a common source of silent failure ----
    text = ET.tostring(root, encoding="unicode")
    if "libgazebo_ros" in text:
        rep.note("uses Gazebo Classic plugins (libgazebo_ros*) - end of life, "
                 "needs porting for Gazebo Sim")
    if "gz-sim-" in text or "gz::sim" in text:
        rep.note("uses Gazebo Sim (gz-sim) plugins")
    if "ignition-gazebo" in text or "ignition::gazebo" in text:
        rep.note("uses Ignition-era plugin names; rename to gz-* for Harmonic+")

    if show_tree and len(roots) == 1:
        children: dict[str, list[tuple[str, str]]] = {}
        for j in joints:
            p, c = j.find("parent"), j.find("child")
            if p is not None and c is not None:
                children.setdefault(p.get("link"), []).append(
                    (c.get("link"), f"{j.get('name')} [{j.get('type')}]"))
        print()

        def walk(node, prefix=""):
            kids = children.get(node, [])
            for idx, (child, label) in enumerate(kids):
                last = idx == len(kids) - 1
                print(f"       {prefix}{'`-- ' if last else '|-- '}{child}  {DIM}{label}{RESET}")
                walk(child, prefix + ("    " if last else "|   "))

        print(f"       {roots[0]}")
        walk(roots[0])
        print()

    return rep.print()


def gather(paths: list[str]) -> list[str]:
    out = []
    for p in paths:
        if os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in (".git", ".sources")]
                for f in sorted(filenames):
                    if f.endswith((".urdf", ".urdf.xacro", ".xacro", ".sdf")):
                        out.append(os.path.join(dirpath, f))
        else:
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="URDF/xacro files or directories")
    ap.add_argument("--tree", action="store_true", help="print the link tree")
    args = ap.parse_args()

    files = gather(args.paths)
    if not files:
        print("no .urdf, .xacro or .sdf files found")
        return 1

    common = (os.path.commonpath([os.path.abspath(f) for f in files])
              if len(files) > 1 else os.path.dirname(os.path.abspath(files[0])))
    package_roots = find_package_roots(common)
    model_roots = find_model_roots(common)

    have_xacro = shutil.which("xacro") is not None
    ok = True
    skipped = 0

    for f in files:
        needs_xacro = f.endswith(".xacro")
        if needs_xacro and not have_xacro:
            skipped += 1
            continue
        if needs_xacro:
            with tempfile.NamedTemporaryFile(suffix=".urdf", delete=False) as tmp:
                try:
                    subprocess.run(["xacro", f], stdout=tmp, check=True,
                                   stderr=subprocess.PIPE)
                except subprocess.CalledProcessError as e:
                    print(f"[{RED}FAIL{RESET}] {f}")
                    print(f"  {RED}error{RESET} xacro failed: "
                          f"{e.stderr.decode(errors='replace').strip()[:300]}")
                    ok = False
                    continue
                tmp_path = tmp.name
            ok &= check_file(tmp_path, args.tree, package_roots,
                             find_model_roots(f), display_path=f)
            os.unlink(tmp_path)
        else:
            ok &= check_file(f, args.tree, package_roots, find_model_roots(f))

    if skipped:
        print(f"\n{skipped} xacro file(s) skipped: `xacro` not on PATH "
              f"(source your ROS 2 setup.bash)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
