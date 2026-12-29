"""Weathered construction surfaces. No source pixels."""

import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(os.environ["TMPDIR"]) / "if-sand072-asset"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(90919)


def space(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    x = (x + 0.5) / w
    y = 1 - (y + 0.5) / h


def noise(u, v=None):
    v = v or max(1, round(u * H / W))
    arr = np.pad(rng.standard_normal((v, u)).astype("f"), 2, mode="wrap")
    image = Image.fromarray(arr).transform(
        (W, H), Image.Transform.AFFINE, (u / W, 0, 2, 0, v / H, 2), Image.Resampling.BICUBIC
    )
    return np.asarray(image)


def fbm(n, count):
    return sum(noise(n * 2**i) * 0.68**i for i in range(count))


def sat(f):
    return np.clip(f, 0, 1)


def rgb(col, v):
    return np.array(col, dtype="f") + v[..., None]


def mix(a, b, m):
    return a + (b - a) * sat(m)[..., None]


def save(name, c):
    Image.fromarray(np.clip(c, 0, 255).astype("uint8")).save(
        OUT / (name + ".jpg"), quality=96, subsampling=0
    )


def aggregates(c, count, size):
    # A field of small tilted, grit-encrusted stones with a short undercut
    # below each. Draw locally so no floor radiance gets baked in.
    grit = noise(W, H)
    for _ in range(count):
        r = rng.uniform(*size)
        cx, cy = rng.integers(int(2 * r) + 1, [W - int(2 * r) - 1, H - int(2 * r) - 1])
        w = int(r * 1.72) + 1
        t = np.s_[cy - w : cy + w, cx - w : cx + w]
        v, u = np.mgrid[-w:w, -w:w].astype("f") / r
        a = rng.random() * np.pi
        i, j = u * np.cos(a) - v * np.sin(a), (u * np.sin(a) + v * np.cos(a)) * rng.uniform(1, 1.57)
        d = np.maximum(np.abs(i) * rng.uniform(0.85, 1.14), np.hypot(i, j) * 0.95) + grit[t] * 0.052
        slope = -0.56 * u - 0.82 * v
        c[t] *= 1.0 - 0.49 * sat((1.34 - d - slope * 0.31) * 3.0)[..., None]
        base = rng.choice(
            (
                (163, 142, 114),
                (191, 167, 136),
                (127, 95, 72),
                (87, 66, 51),
                (174, 158, 143),
                (153, 125, 94),
            )
        )
        rock = rgb(base, slope * 53 + grit[t] * 18 + 10 - 29 * sat((d - 0.60) * 4.0))
        c[t] = mix(c[t], rock, sat((0.97 - d) * r))
    return c


def fall(name, base, factor):
    space(1024, 1024)
    hard = noise(1024)
    grain = hard * 29 + noise(417) * 22 + fbm(75, 4) * 15 + fbm(4, 4) * 8
    body = rgb(base, grain * factor)
    body += sat((hard + noise(376) - 1.45) * 2.0)[..., None] * np.array([46, 44, 40])
    body = aggregates(body, int(3100 * factor**3), (1.2, 4.9))
    body = aggregates(body, int(300 * factor**3), (4.0, 10.0))
    body = aggregates(body, int(28 * factor**4), (10.0, 15.0))
    save(name, body)
    return body


loose = fall("loose", (109, 83, 60), 1.0)
fall("slice", (97, 73, 52), 0.60)
space(256, 256)
save("chip", rgb((139, 115, 93), 15 * fbm(5, 4) + noise(256) * 20))
space(1024, 256)
# A porous, feathered apron. Inner edge anchors into the opaque bank.
wind = 0.1 * noise(9, 1) + 0.047 * noise(32, 3) + 0.03 * noise(120, 6)
dust = 0.17 * noise(117, 31) + 0.31 * noise(512, 128) + 0.30 * noise(W, H)
mask = sat((y - 0.59 + wind + dust * 0.62) * 3 + 0.16)
mask = np.maximum(mask, sat((y - 0.87) * 13))
mask *= sat((y - 0.028) * 29)
c = loose[:256] + np.array([7, 7, 6])
Image.fromarray(np.concatenate([np.clip(c, 0, 255), 255 * mask[..., None]], axis=-1).astype("uint8")).save(
    OUT / "fines.png"
)
