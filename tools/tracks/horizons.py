"""Bake four distant landscape panoramas for Ironflare's existing sky mesh."""
import os
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, os.environ.get('PYLIB', os.path.expanduser('~/.cache/battle/pylib')))
import etcpak

WIDTH, ROW = 1024, 64
OUT = Path(__file__).resolve().parents[2] / 'src/client/assets/sky'


def noise(x, y, grid):
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    n = len(grid)
    a = grid[iy % n, ix % n] * (1 - fx) + grid[iy % n, (ix + 1) % n] * fx
    b = grid[(iy + 1) % n, ix % n] * (1 - fx) + grid[(iy + 1) % n, (ix + 1) % n] * fx
    return a * (1 - fy) + b * fy


def forest_range(az, elevation):
    """Join the painted watershed at its saddles into a closed cylindrical strip."""
    src = np.asarray(Image.open(Path(__file__).with_name('roadkit') / 'forest_watershed.jpg').convert('RGB'))
    r, g, b = src.astype(float).transpose(2, 0, 1)
    chroma = np.minimum(r, b) - g
    ridge_top = np.argmax(chroma < 34, axis=0)
    angle = (az + np.pi) / (2 * np.pi)
    # The summit groups flank the lake. The opposite bank is lower, with
    # the prominent peaks mostly hidden by the local shoulders on the home straight.
    turn = np.mod(angle * 3 + .19 * np.sin(az * 2 - .3) + .29, 1)
    # Crossfade at a low saddle, aligning the two profiles vertically before
    # blending. Both faces keep the same illumination azimuth around the loop.
    overlap = .17
    across = turn * (1 - overlap)
    col = np.rint(across * (src.shape[1] - 1)).astype(int)
    other = np.rint(np.minimum(1, across + 1 - overlap) * (src.shape[1] - 1)).astype(int)
    fade = np.clip(across / overlap, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    rim = ridge_top[col] * fade + ridge_top[other] * (1 - fade)
    lift = .004 + .011 * np.cos(az - .54) + .005 * np.sin(az * 3)
    scale = .94 + .06 * np.cos(az * 2 + .51)
    # Place the complete useful range inside the sky shader's 0.165 upper fade.
    y = ((.143 - (elevation[:, None] - lift) / scale) / .21 *
         (src.shape[0] - int(ridge_top.min())) + int(ridge_top.min()) - 5)
    sky = y < rim
    depth = np.clip((y - rim) / (src.shape[0] - rim), 0, 1)
    def land(columns):
        top = ridge_top[columns] + 1
        rows = np.rint(top + (src.shape[0] - 1 - top) * depth).astype(int)
        return src[rows, columns].astype(float)
    surface = land(col) * fade[:, None] + land(other) * (1 - fade[:, None])
    # Distance desaturates the granite, with more haze on the upper watershed.
    fog = np.array([168, 184, 189])
    haze = .41 + .17 * np.clip(elevation[:, None] / .17, 0, 1)
    tone = surface * (1 - haze[..., None]) + fog * haze[..., None]
    out = np.empty((*sky.shape, 4), np.uint8)
    out[..., :3] = np.rint(tone).clip(0, 255)
    out[..., 3] = np.where(sky, 0, 255)
    return Image.fromarray(out).resize((WIDTH, ROW), Image.Resampling.LANCZOS)


def panorama(kind, index):
    # Project a distant height field onto a cylindrical strip. All distances
    # are kilometres. Each ray keeps its nearest terrain sample at each height.
    w, h = WIDTH * 2, ROW * 3
    az = ((np.arange(w) + 0.5) / w - 0.5) * (2 * np.pi)
    dx, dz = np.cos(az), np.sin(az)
    elevation = 0.18 - 0.21 * (np.arange(h) + 0.5) / h
    grid = np.random.default_rng(80479 + index).uniform(-1, 1, (128, 128))
    if kind == 'forest':
        return forest_range(az, elevation)
    fog = np.array([182, 193, 202])
    rock = {'alpine': [112, 124, 140], 'coast': [108, 135, 130],
            'desert': [168, 130, 106], 'forest': [91, 117, 113]}[kind]
    rock = np.array(rock)

    def terrain(x, z):
        macro = noise(x * 0.31, z * 0.31, grid)
        detail = noise(x * 1.4 + 2, z * 1.4 + 3, grid)
        fine = noise(x * 4 + 5, z * 4, grid)
        if kind == 'alpine':
            return 0.83 + macro * 0.67 + (0.5 - abs(detail)) * 0.49 + fine * 0.07
        if kind == 'coast':
            return 0.12 + macro * 0.47 + detail * 0.075 + fine * 0.016
        if kind == 'desert':
            cap = np.clip((macro + 0.12) * 4.4, 0, 1)
            return 0.18 + macro * 0.30 + cap * 0.52 + detail * (0.13 - 0.07 * cap) + fine * 0.026
        return 0.37 + macro * 0.43 + detail * 0.13 + fine * 0.035

    out = np.zeros((h, w, 4), dtype=np.uint8)
    highest = np.full(w, -1.0)
    for distance in np.linspace(7.0, 32.0, 230):
        x, z = dx * distance, dz * distance
        # The close foothills taper to the local plain, leaving high ranges behind them.
        recede = np.clip((distance - 6.7) / 4.5, 0, 1)
        height = recede * terrain(x, z)
        if kind == 'coast':
            height -= 0.38 + 0.51 * np.cos(az - 1.8)
        apparent = height / np.sqrt(height * height + distance * distance)
        occupied = (elevation[:, None] <= apparent) & (elevation[:, None] > highest)
        highest = np.maximum(highest, apparent)
        if not occupied.any():
            continue
        # +X is the azimuth of the sun in the panorama. Grade and fog tint it in game.
        slope = recede * (terrain(x + 0.025, z) - terrain(x - 0.025, z)) / 0.05
        light = np.clip(0.85 - 0.35 * slope, 0.58, 1.14)
        if kind == 'alpine':
            snow = np.clip((height - 0.79 - 0.25 * abs(slope)) * 2.6, 0, 0.83)
            surface = rock + (np.array([221, 228, 233]) - rock) * snow[:, None]
        else:
            surface = rock
        clarity = 0.70 * np.exp(-(distance - 7) / 18)
        rgb = fog + (surface * light[:, None] - fog) * clarity
        rows, cols = np.nonzero(occupied)
        out[rows, cols, :3] = np.rint(rgb[cols]).clip(0, 255).astype(np.uint8)
        out[rows, cols, 3] = 255
    return Image.fromarray(out).resize((WIDTH, ROW), Image.Resampling.LANCZOS)


def main():
    rows = [panorama(kind, i) for i, kind in enumerate(('alpine', 'coast', 'desert', 'forest'))]
    atlas = Image.new('RGBA', (WIDTH, ROW * len(rows)))
    for i, row in enumerate(rows):
        atlas.paste(row, (0, i * ROW))
    atlas.save(OUT / 'horizons.png', optimize=True)
    chain = []
    image = atlas
    while min(image.size) >= 4:
        chain.append(etcpak.compress_etc2_rgba(image.tobytes(), *image.size))
        image = image.resize((image.width // 2, image.height // 2), Image.Resampling.BOX)
    with (OUT / 'horizons.etc').open('wb') as packed:
        packed.write(b'DFE2' + struct.pack('<HHBB', *atlas.size, len(chain), 1))
        for level in chain:
            packed.write(struct.pack('<I', len(level)) + level)


if __name__ == '__main__':
    main()
