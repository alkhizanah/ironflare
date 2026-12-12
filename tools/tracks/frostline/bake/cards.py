import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path.home() / "ssd/frostline"
name = sys.argv[1]
views = int(sys.argv[2]) if len(sys.argv) > 2 else 2


def load(v, k):
    return np.asarray(Image.open(ROOT / f"tmp/{name}_{v}_{k}.png").convert("RGBA"), np.float32) / 255


def dilate(rgb, alpha, steps=24):
    filled = alpha > 0.02
    out = rgb.copy()

    for _ in range(steps):
        acc = np.zeros_like(out)
        cnt = np.zeros(alpha.shape, np.float32)

        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m = np.roll(filled, (dy, dx), (0, 1))
            acc += np.roll(out, (dy, dx), (0, 1)) * m[..., None]
            cnt += m

        grow = (~filled) & (cnt > 0)
        out[grow] = acc[grow] / cnt[grow][:, None]
        filled = filled | grow

    out[~filled] = out[filled].mean(0)

    return out


cols_a, cols_n = [], []

for v in range(views):
    a = load(v, "albedo")
    n = load(v, "normal")
    o = load(v, "ao")
    alpha = a[..., 3]
    rgb = np.where(alpha[..., None] > 0, a[..., :3] / np.maximum(alpha[..., None], 1e-3), 0)
    ao = np.where(alpha > 0, o[..., 0] / np.maximum(alpha, 1e-3), 1)
    rgb = rgb * (0.30 + 0.70 * np.clip(ao, 0, 1))[..., None]
    nn = np.where(alpha[..., None] > 0, n[..., :3] / np.maximum(alpha[..., None], 1e-3), 0.5)
    v3 = nn * 2 - 1
    v3[..., 2] = np.abs(v3[..., 2]) * 0.8 + 0.2
    v3 /= np.linalg.norm(v3, axis=-1, keepdims=True)
    nn = v3 * 0.5 + 0.5
    hard = np.clip((alpha - 0.35) * 3.0, 0, 1)
    rgb = dilate(rgb, hard)
    nn = dilate(nn, hard)
    cols_a.append(np.dstack([rgb, hard]))
    cols_n.append(nn)

atlas = np.concatenate(cols_a, 1)
lum = (atlas[..., :3] @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
atlas[..., :3] = (lum + (atlas[..., :3] - lum) * 0.75) * 0.62
nmap = np.concatenate(cols_n, 1)
Image.fromarray((np.clip(atlas, 0, 1) * 255).astype(np.uint8), "RGBA").save(ROOT / f"pack/props/{name}_albedo.png")
Image.fromarray((np.clip(nmap, 0, 1) * 255).astype(np.uint8)).save(ROOT / f"pack/props/{name}_normal.png")
print(name, atlas.shape)
