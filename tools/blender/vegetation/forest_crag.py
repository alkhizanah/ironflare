"""Sculpt a seamless 23 m cliff and bake it to the existing terrain channels.

    python3 tools/blender/vegetation/forest_crag.py src/client/assets/textures/terrain

The first texture axis points down the wall. The grain comes from the
checked-in ambientCG Rock022 scan. All joints, plates and deposits are procedural.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from forest_rock import SIDE, TERRAIN, WEIGHTS, smooth, soft


def noise(seed, radius):
    field = soft(np.random.default_rng(seed).standard_normal((SIDE, SIDE)), radius)
    return (field / field.std()).astype(np.float32)


def joints(seed, count, length, thickness, warp):
    # Max-composite intersecting, chisel-cut solids. The two nearest surfaces
    # define a joint, so a fracture ends when it runs under an adjacent slab.
    rng = np.random.default_rng(seed)
    top = np.full((SIDE, SIDE), -20.0, dtype=np.float32)
    second = top.copy()
    tilt = np.zeros_like(top)
    colour = np.zeros_like(top)
    reach = int(2.0 * length + 40)

    for _ in range(count):
        x, y = rng.integers(SIDE, size=2)
        theta = rng.normal(-0.56, 0.20)
        a, b = np.cos(theta), np.sin(theta)
        u = np.arange(x - reach, x + reach)
        v = np.arange(y - reach, y + reach)
        at = np.ix_(v % SIDE, u % SIDE)
        dx = (u - x)[None, :].astype(np.float32) + warp[0][at]
        dy = (v - y)[:, None].astype(np.float32) + warp[1][at]
        along = (dx * a + dy * b) / (length * rng.uniform(0.65, 1.3))
        over = (dy * a - dx * b) / (thickness * rng.uniform(0.7, 1.35))
        cut = np.maximum(
            np.abs(along + rng.uniform(-0.35, 0.35) * over),
            np.abs(over + rng.uniform(-0.28, 0.28) * along),
        )
        cut = np.maximum(cut, np.abs(along * rng.choice([-1, 1]) + over) * rng.uniform(0.58, 0.84))
        face = 0.23 * along * rng.normal() + 0.3 * over * rng.normal()
        wedge = 0.31 - np.abs(0.5 * along + 0.73 * over * rng.normal())
        form = 0.98 - cut + rng.uniform(-0.18, 0.18)
        z = top[at]
        second[at] = np.maximum(second[at], np.minimum(form, z))
        tilt[at] = np.where(form > z, np.minimum(face, wedge), tilt[at])
        colour[at] = np.where(form > z, rng.normal(), colour[at])
        top[at] = np.maximum(z, form)

    gap = top - second
    edge = smooth(0.005, 0.15, gap) * smooth(-1.08, 0.57, noise(seed + 20, 18))
    relief = 0.59 * np.minimum(top, 0.54) + 0.88 * tilt + 0.21 * edge
    return relief, colour, gap


def gradient(height, width):
    face = soft(height, width)
    du = np.roll(face, -1, 1) - np.roll(face, 1, 1)
    dv = np.roll(face, -1, 0) - np.roll(face, 1, 0)
    return du * 0.5, dv * 0.5


def build(out):
    out.mkdir(exist_ok=True, parents=True)
    # Both levels of joints follow the same displacement field. Vary the
    # secondary fractures in patches to leave some broad intact faces.
    warp = [
        7 * noise(k, 45) + 2.35 * noise(k + 1, 12) + 0.73 * noise(k + 2, 3.6) + 0.39 * noise(k + 3, 1)
        for k in (11, 21)
    ]
    mass, shade, seam = joints(73, 74, 131, 45, warp)
    chip, tint, fault = joints(74, 490, 50, 17, warp)
    split = smooth(-0.9, 0.9, noise(30, 39) + 0.35 * noise(31, 8))

    stone = np.array(Image.open(TERRAIN / "rock_quarry_a.jpg"), float) @ WEIGHTS / 255
    grit = np.clip(stone / np.maximum(soft(stone, 10), 0.1), 0.28, 1.8)
    scan = np.array(Image.open(TERRAIN / "rock_quarry_n.jpg"), float) / 255
    height = 34 * mass + 16 * split * chip + noise(40, 6) * 0.77 + 0.34 * noise(41, 2)
    du, dv = gradient(height, 1.06)
    nx, ny = gradient(height, 0.72)
    nx = -nx + 1.05 * (scan[..., 0] - 0.5)
    ny = ny + 1.05 * (scan[..., 1] - 0.5)
    size = np.sqrt(1 + nx * nx + ny * ny)
    light = (0.61 + 0.84 * du - 0.27 * dv) / np.sqrt(1 + du * du + dv * dv)
    ledge = smooth(0.1, 0.8, du) * smooth(-1.2, 0, dv)
    joint = (1 - smooth(0.0, 0.074, seam)) * smooth(-0.6, 0.7, noise(93, 18))
    deep = np.maximum(joint, split * (1 - smooth(0.005, 0.09, fault)) * 0.78)
    open_sky = 0.36 + 0.64 * smooth(-12, 3, height - soft(height, 14))
    cavity = np.clip((1 - 0.67 * deep) * open_sky * (0.65 + scan[..., 2] * 0.42), 0.16, 1)

    # Self-shadow short overhangs, avoiding long cast shadows that would fight
    # the time-of-day lighting on the larger terrain mesh.
    shadow = np.zeros_like(height)
    for step in (2, 4, 7, 11, 16, 24):
        upper = np.roll(height, (round(-0.4 * step), step), axis=(0, 1))
        shadow = np.maximum(shadow, (upper - height) / step)
    occlusion = smooth(0.36, 1.45, soft(shadow, 1.5))
    level = (0.55 + 0.68 * light + ledge * 0.25) * (1 - 0.58 * deep) * open_sky ** 0.36 * (1 - 0.51 * occlusion)
    level *= np.clip(1 + 0.11 * shade + 0.075 * tint + 0.11 * noise(43, 18), 0.5, 1.5)
    level *= grit ** 0.67

    # Ochre rims, moss caught on shelves and small quartz clusters.
    warm = smooth(-0.65, 1.6, noise(44, 31) + 0.4 * shade + 1.1 * ledge)
    rock = np.array([0.91, 0.98, 1.087]) + warm[..., None] * np.array([0.19, 0.03, -0.18])
    moss = smooth(0.85, 1.58, noise(45, 31) + noise(46, 4) * 0.4 + 0.47 * noise(47, 1.0))
    moss *= np.clip(soft(ledge, 3) * 2.7 + 0.3 * split, 0, 1)
    rock += moss[..., None] * (np.array([0.59, 0.78, 0.30]) - rock)
    glints = smooth(1.4, 2.05, noise(48, 2.4) * 0.72 + noise(49, 0.85) * 0.55 + noise(50, 16) * 0.48)
    rock += (glints * (0.23 + 0.61 * ledge))[..., None] * np.array([2.23, 1.89, 1.34])
    tone = np.maximum(level, 0.055)[..., None] * rock
    tone *= 0.149 / (tone @ WEIGHTS).mean()
    normal = np.stack([0.5 + 0.5 * nx / size, 0.5 + 0.5 * ny / size, cavity], -1)

    for channel, data, quality in [("a", tone, 87), ("n", normal, 77)]:
        sheet = Image.fromarray(np.uint8(np.clip(data, 0, 1) * 255 + 0.5))
        sheet.save(out / f"forest_crag_{channel}.jpg", quality=quality, optimize=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]))
