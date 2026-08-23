#!/usr/bin/env python3
"""Heightmaps for the Romi demo world.

Two outputs:

  terrain_height.png    the surface the robot DRIVES on (collision + visual):
                        gentle rolling ground plus climbable mountains
  mountains_height.png  distant scenery, visual only, flat through the middle

WHAT GOVERNS THE NUMBERS HERE IS THE ROBOT. The Romi has 3.5 cm wheels on a
14 cm wheelbase.

An earlier version of this file constrained the terrain by "inter-sample height
difference vs wheel radius". That was WRONG, and it is worth recording why: a
heightmap is triangulated, so the height difference between adjacent samples is
a RAMP, not a step. Step-vs-wheel-radius is the right test for a discontinuity
like a curb, not for a continuous surface. The real limits on a heightmap are:

  * traction:  tan(slope) < mu, so 45 deg at mu = 1
  * torque:    whatever the drive can actually push up

Constraining by the step rule capped the terrain near 6 deg and made metre-scale
mountains impossible. Reasoning in slope terms instead, multi-metre climbable
mountains are entirely reasonable -- which is what MOUNTAINS below builds.

Gazebo/Ogre want heightmap images square with side 2^n+1, hence 1025.
"""

import math
import random
from PIL import Image, ImageChops, ImageFilter, ImageOps

TERRAIN_N = 1025          # 2^10 + 1 -> ~9.8 cm sample spacing over 100 m
MOUNTAIN_N = 1025

TERRAIN_METRES = 100.0    # arena size. Big enough that the heightmap collision's
                          # perimeter skirt (a hard wall, unavoidable in Gazebo)
                          # sits 50 m out and is not part of the demo.
BASE_RELIEF = 0.9         # gentle rolling underlay, metres

# Climbable mountains in the play field: (x, y, height_m, radius_m).
# Cosine domes: zero height AND zero slope at the rim, so they blend into the
# surrounding ground with no lip to catch a wheel. Steepest point is at half
# radius, where the slope is h*pi/(2r) -- sized here for roughly 12-14 deg, a
# real hill to climb but far inside the 45 deg slip limit. Kept away from the
# origin so the robot does not spawn on a slope, and away from the tapered rim.
# Heights x0.75 and radii x1.25 relative to the first sizing, which measured a
# worst slope of 26.6 deg. Individually those domes were ~13 deg, but they
# overlap each other and the base noise, and overlapping slopes ADD -- so the
# per-dome figure is not the number that matters. Re-measured after this change
# (see the worst-slope line the script prints), which is the only honest way to
# size them.
MOUNTAINS = [
    (26.0, 20.0, 2.25, 24.0),
    (-28.0, 14.0, 1.65, 19.0),
    (13.0, -29.0, 1.95, 21.0),
    (-21.0, -24.0, 1.30, 16.0),
    (34.0, -9.0, 1.80, 20.0),
]


# ── noise helpers ────────────────────────────────────────────────────────────

def periodic_noise(size, lattice, seed):
    """Value noise that tiles seamlessly.

    Laid out 3x3 before upsampling then cropped back to the centre: bicubic
    interpolation only reads nearby samples, so the centre tile wraps exactly.
    """
    rnd = random.Random(seed)
    small = Image.new("L", (lattice, lattice))
    small.putdata([rnd.randrange(256) for _ in range(lattice * lattice)])
    tiled = Image.new("L", (lattice * 3, lattice * 3))
    for i in range(3):
        for j in range(3):
            tiled.paste(small, (i * lattice, j * lattice))
    return tiled.resize((size * 3, size * 3), Image.BICUBIC).crop(
        (size, size, size * 2, size * 2))


def fbm(size, octaves, seed):
    total, wsum = None, 0.0
    for k, (lattice, weight) in enumerate(octaves):
        layer = periodic_noise(size, lattice, seed + k * 613)
        scaled = layer.point(lambda v, w=weight: int(v * w))
        total = scaled if total is None else ImageChops.add(total, scaled)
        wsum += weight
    return total.point(lambda v: min(255, int(v / wsum)))


def ridged_fbm(size, octaves, seed):
    """Ridged multifractal -- terrain that reads as rock rather than sand.

    Folding each octave through 1 - |2n - 1| creases it at the midpoint, so
    octaves accumulate into ridgelines and V-valleys instead of smooth domes.
    Only safe at COARSE octaves: applied to fine ones it amplifies the noise
    lattice into a regular chevron corrugation that looks like washboard metal.
    """
    total, wsum = None, 0.0
    for k, (lattice, weight) in enumerate(octaves):
        layer = periodic_noise(size, lattice, seed + k * 613)
        ridged = layer.point(lambda v: int((1.0 - abs(2.0 * v / 255.0 - 1.0)) * 255))
        scaled = ridged.point(lambda v, w=weight: int(v * w))
        total = scaled if total is None else ImageChops.add(total, scaled)
        wsum += weight
    return total.point(lambda v: min(255, int(v / wsum)))


# ── drivable surface ─────────────────────────────────────────────────────────

def drivable_terrain():
    """Returns (image, total_relief_metres, float_field).

    Built as a float field in metres, because the mountain heights are physical
    quantities; normalising to 8 bits only at the end keeps them honest and lets
    the caller print the exact <size> z the SDF needs.
    """
    noise = fbm(TERRAIN_N, [(3, 1.0), (5, 0.55), (8, 0.28)], seed=99001)
    noise = noise.filter(ImageFilter.GaussianBlur(TERRAIN_N / 96.0))
    noise = ImageOps.autocontrast(noise, cutoff=2)
    npx = noise.load()

    m_per_px = TERRAIN_METRES / (TERRAIN_N - 1)
    half = TERRAIN_METRES / 2.0

    field = [[0.0] * TERRAIN_N for _ in range(TERRAIN_N)]
    for iy in range(TERRAIN_N):
        wy = -half + iy * m_per_px
        row = field[iy]
        for ix in range(TERRAIN_N):
            wx = -half + ix * m_per_px
            h = npx[ix, iy] / 255.0 * BASE_RELIEF
            for (mx, my, mh, mr) in MOUNTAINS:
                d = math.hypot(wx - mx, wy - my)
                if d < mr:
                    h += mh * 0.5 * (1.0 + math.cos(math.pi * d / mr))
            row[ix] = h

    # Taper the border to zero so the terrain meets the surrounding apron plane
    # flush instead of ending in a cliff.
    edge_px = int(TERRAIN_N * 0.10)
    for iy in range(TERRAIN_N):
        for ix in range(TERRAIN_N):
            d = min(ix, iy, TERRAIN_N - 1 - ix, TERRAIN_N - 1 - iy)
            if d < edge_px:
                t = d / edge_px
                field[iy][ix] *= t * t * (3 - 2 * t)

    peak = max(max(r) for r in field) or 1.0
    img = Image.new("L", (TERRAIN_N, TERRAIN_N))
    ipx = img.load()
    for iy in range(TERRAIN_N):
        for ix in range(TERRAIN_N):
            ipx[ix, iy] = int(field[iy][ix] / peak * 255)

    # Gazebo reads heightmap rows with the y axis INVERTED relative to the
    # world. MEASURED by dropping the robot on each dome centre: the dome
    # written at (26, 20) landed at (26, -20), and the one at (13, -29) at
    # (13, 29). Flipping here rather than negating y in MOUNTAINS keeps that
    # table meaning literal world coordinates, which is what anyone reading it
    # will assume.
    return img.transpose(Image.FLIP_TOP_BOTTOM), peak, field


# ── distant scenery ──────────────────────────────────────────────────────────

def distant_mountains():
    """A range on the horizon, flat through the middle.

    The centre must stay exactly zero: this mesh is kilometres across and sits
    under everything, so any height near the middle would erupt through the
    ground the robot drives on.

    Ridged only at coarse scales, blended with smooth noise for detail -- pure
    ridged out to fine octaves corrugates, pure smooth looks like dunes. A
    low-frequency directional term varies height by bearing, so it reads as a
    range rather than a uniform bowl around the robot.
    """
    ridge = ridged_fbm(MOUNTAIN_N, [(3, 1.0), (6, 0.8), (12, 0.45)], seed=42424)
    detail = fbm(MOUNTAIN_N, [(9, 1.0), (19, 0.6), (37, 0.34)], seed=7777)
    peaks = ImageChops.add(ridge.point(lambda v: int(v * 0.72)),
                           detail.point(lambda v: int(v * 0.28)))
    peaks = peaks.filter(ImageFilter.GaussianBlur(1.4))
    vary = fbm(MOUNTAIN_N, [(4, 1.0), (7, 0.5)], seed=8181)

    px, vx = peaks.load(), vary.load()
    out = Image.new("L", (MOUNTAIN_N, MOUNTAIN_N))
    po = out.load()
    c = (MOUNTAIN_N - 1) / 2.0
    INNER = 0.30
    for y in range(MOUNTAIN_N):
        for x in range(MOUNTAIN_N):
            r = math.hypot(x - c, y - c) / c
            if r <= INNER:
                po[x, y] = 0
                continue
            t = min(1.0, (r - INNER) / (1.0 - INNER))
            ramp = t * t * (3 - 2 * t)
            d = 0.35 + 0.65 * (vx[x, y] / 255.0)
            po[x, y] = int(px[x, y] * ramp * d)

    hi = out.getextrema()[1] or 1
    # Same y flip as the drivable terrain, for consistency. Purely cosmetic here
    # (it just changes which bearing gets the tall peaks) but keeping one
    # convention avoids the next person rediscovering the inversion.
    return out.point(lambda v: min(255, int(v * 255 / hi))).transpose(
        Image.FLIP_TOP_BOTTOM)


def main():
    t, relief, field = drivable_terrain()
    t.save("terrain_height.png")
    distant_mountains().save("mountains_height.png")

    m_per_px = TERRAIN_METRES / (TERRAIN_N - 1)
    worst = 0.0
    for iy in range(TERRAIN_N - 1):
        row, nxt = field[iy], field[iy + 1]
        for ix in range(TERRAIN_N - 1):
            h = row[ix]
            dh = max(abs(row[ix + 1] - h), abs(nxt[ix] - h))
            if dh > worst:
                worst = dh
    slope = math.degrees(math.atan(worst / m_per_px))
    centre = field[(TERRAIN_N - 1) // 2][(TERRAIN_N - 1) // 2]

    print(f"terrain_height.png    {TERRAIN_N}x{TERRAIN_N}, spacing {m_per_px*100:.1f} cm")
    print(f"  SDF <size>          {TERRAIN_METRES:.0f} {TERRAIN_METRES:.0f} {relief:.3f}")
    print(f"  worst slope         {slope:.2f} deg  (slip limit at mu=1 is 45)")
    print(f"  climbable mountains {len(MOUNTAINS)}, tallest "
          f"{max(m[2] for m in MOUNTAINS):.1f} m")
    print(f"  spawn z             {centre + 0.06:.3f}")
    print(f"mountains_height.png  {MOUNTAIN_N}x{MOUNTAIN_N}, scenery only (no collision)")


main()
