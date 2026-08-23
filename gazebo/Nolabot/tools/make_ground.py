#!/usr/bin/env python3
"""Generate a seamless concrete/tarmac ground texture for the Gazebo demo world.

Nothing usable ships with gz-sim (its only images are world thumbnails) and the
model collection's textures live inside .glb binaries, so there is no loose
image to reuse -- hence generating one. PIL only: numpy on this machine is a
broken stub (no .fft, __file__ is None).

Seamlessness matters because the ground is tiled: any discontinuity at the tile
edge shows up as a visible grid across the floor. The trick used here is to lay
the random lattice out 3x3, upsample the whole thing, then crop the centre tile
-- bicubic interpolation only reads nearby samples, so the centre crop wraps
exactly.

Outputs an albedo map and a matching normal map. The normal map is what makes a
dead-flat plane read as a real surface under a directional light; without it,
flat ground looks like coloured paper no matter how good the albedo is.
"""

import math
import random
from PIL import Image, ImageChops, ImageFilter, ImageOps

SIZE = 1024          # texture resolution
TILE_METRES = 4.0    # world size one tile covers -> 256 px/m of detail


def periodic_noise(size: int, lattice: int, seed: int) -> Image.Image:
    """Value noise that tiles seamlessly, built by upsampling a 3x3 lattice."""
    rnd = random.Random(seed)
    small = Image.new("L", (lattice, lattice))
    small.putdata([rnd.randrange(256) for _ in range(lattice * lattice)])

    tiled = Image.new("L", (lattice * 3, lattice * 3))
    for i in range(3):
        for j in range(3):
            tiled.paste(small, (i * lattice, j * lattice))

    big = tiled.resize((size * 3, size * 3), Image.BICUBIC)
    return big.crop((size, size, size * 2, size * 2))


def fbm(size: int, octaves, seed: int) -> Image.Image:
    """Weighted sum of octaves. Each stays periodic, so the sum does too."""
    total = None
    wsum = 0.0
    for k, (lattice, weight) in enumerate(octaves):
        layer = periodic_noise(size, lattice, seed + k * 977)
        if total is None:
            total = layer.point(lambda v, w=weight: int(v * w))
        else:
            total = ImageChops.add(total, layer.point(lambda v, w=weight: int(v * w)))
        wsum += weight
    flat = total.point(lambda v: min(255, int(v / wsum)))

    # Averaging the octaves leaves everything hugging mid-grey (attempt 1: looked
    # like blank paper). autocontrast overcorrects, because it stretches on the
    # extreme outliers -- a handful of very dark pixels drags the whole image
    # light and leaves harsh isolated blobs that read as mould (attempt 2).
    #
    # So: stretch on PERCENTILES, not min/max, and only into a mid-tone band
    # rather than the full range. Concrete is a narrow-range material; the
    # realism comes from the fine grain, not from big tonal swings.
    hist = flat.histogram()
    n = sum(hist)
    lo_target, hi_target = int(n * 0.02), int(n * 0.98)
    run = 0
    lo = hi = 0
    for v, c in enumerate(hist):
        run += c
        if run <= lo_target:
            lo = v
        if run <= hi_target:
            hi = v
    span = max(1, hi - lo)
    return flat.point(
        lambda v: max(0, min(255, int(72 + (v - lo) / span * (196 - 72)))))


def normal_from_height(height: Image.Image, strength: float = 2.0) -> Image.Image:
    """Derive a tangent-space normal map from a height field.

    ImageChops.offset wraps around the edges, which keeps the normal map
    seamless in exactly the same way the albedo is.
    """
    h = height.filter(ImageFilter.GaussianBlur(1.0))
    dx = ImageChops.difference(ImageChops.offset(h, -1, 0), ImageChops.offset(h, 1, 0))
    dy = ImageChops.difference(ImageChops.offset(h, 0, -1), ImageChops.offset(h, 0, 1))

    px_h, px_dx, px_dy = h.load(), dx.load(), dy.load()
    out = Image.new("RGB", h.size)
    px_out = out.load()
    w, ht = h.size
    for y in range(ht):
        for x in range(w):
            # difference images are unsigned; recover sign from the neighbours
            gx = (px_h[(x + 1) % w, y] - px_h[(x - 1) % w, y]) / 255.0 * strength
            gy = (px_h[x, (y + 1) % ht] - px_h[x, (y - 1) % ht]) / 255.0 * strength
            nz = 1.0
            ln = math.sqrt(gx * gx + gy * gy + nz * nz)
            px_out[x, y] = (
                int((-gx / ln * 0.5 + 0.5) * 255),
                int((-gy / ln * 0.5 + 0.5) * 255),
                int((nz / ln * 0.5 + 0.5) * 255),
            )
    return out


def main():
    # Large blotches down to fine aggregate. The coarse octaves give the
    # patchiness of a poured floor; the finest one is the grit.
    height = fbm(SIZE,
                 [(4, 0.30), (8, 0.45), (16, 0.70), (32, 0.80),
                  (64, 0.60), (128, 0.40), (512, 0.22)],
                 seed=20260823)

    # Concrete: near-neutral mid grey, very slightly warm, low contrast. Wide
    # swings look like camouflage rather than a floor, so amplitude stays small.
    base = (139, 139, 136)
    amp = 40.0

    def channel(idx):
        b = base[idx]
        return height.point(lambda v: max(0, min(255, int(b + (v - 128) / 128.0 * amp))))

    albedo = Image.merge("RGB", (channel(0), channel(1), channel(2)))

    # Aggregate grit: independent per pixel, so it tiles trivially. Without it
    # the floor reads as smooth plastic no matter how good the blotching is.
    rnd = random.Random(4242)
    grain = Image.new("L", (SIZE, SIZE))
    grain.putdata([rnd.randrange(256) for _ in range(SIZE * SIZE)])
    grain = grain.point(lambda v: 128 + int((v - 128) * 0.30))
    albedo = ImageChops.overlay(albedo, Image.merge("RGB", (grain, grain, grain)))
    albedo.save("ground_albedo.png", optimize=True)

    normal_from_height(height, strength=1.6).save("ground_normal.png", optimize=True)

    print(f"ground_albedo.png / ground_normal.png  {SIZE}x{SIZE}, "
          f"one tile = {TILE_METRES} m ({SIZE / TILE_METRES:.0f} px/m)")


main()
