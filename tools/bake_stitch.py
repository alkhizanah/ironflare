#!/usr/bin/env python3
import sys
from pathlib import Path

import numpy as np
from PIL import Image

FACES = {
    "px": ((1, 0, 0), (0, 1, 0)),
    "nx": ((-1, 0, 0), (0, 1, 0)),
    "py": ((0, 1, 0), (0, 0, 1)),
    "ny": ((0, -1, 0), (0, 0, 1)),
    "pz": ((0, 0, 1), (0, 1, 0)),
    "nz": ((0, 0, -1), (0, 1, 0)),
}


def stitch(stem, width=512):
    height = width // 2
    u = (np.arange(width) + 0.5) / width
    v = (np.arange(height) + 0.5) / height
    phi = (u - 0.5) * 2 * np.pi
    theta = v * np.pi
    phi, theta = np.meshgrid(phi, theta)
    d = np.stack([np.sin(theta) * np.cos(phi), np.cos(theta), np.sin(theta) * np.sin(phi)], -1)
    out = np.zeros((height, width, 3), np.float32)
    best = np.full((height, width), -1.0)

    for name, (f, up) in FACES.items():
        img = np.asarray(Image.open(f"{stem}_{name}.png").convert("RGB"), np.float32)
        h, w = img.shape[:2]
        f = np.array(f, np.float32)
        up = np.array(up, np.float32)
        right = np.cross(f, up)
        a = d @ f
        mask = a > best
        a_safe = np.where(a > 1e-4, a, 1e-4)
        s = (d @ right) / a_safe
        t = (d @ up) / a_safe
        x = np.clip((s + 1) / 2 * w - 0.5, 0, w - 1.001)
        y = np.clip((1 - t) / 2 * h - 0.5, 0, h - 1.001)
        x0 = x.astype(int)
        y0 = y.astype(int)
        fx = (x - x0)[..., None]
        fy = (y - y0)[..., None]
        c = (img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx) * (1 - fy) + (img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx) * fy
        out[mask] = c[mask]
        best = np.where(mask, a, best)

    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def main():
    work, game_map, dest = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    lines = (work / f"{game_map}.probes").read_text().split("\n")
    count = len([line for line in lines if line.strip()])

    for old in dest.glob(f"{game_map}.probe*.jpg"):
        old.unlink()

    for i in range(count):
        pano = stitch(str(work / f"{game_map}_p{i}"))
        pano.save(dest / f"{game_map}.probe{i}.jpg", quality=88)
        pano.save(work / f"{game_map}.probe{i}.png")

    (dest / f"{game_map}.probes").write_text((work / f"{game_map}.probes").read_text())
    print(f"{game_map}: {count} probes")


main()
