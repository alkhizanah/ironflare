"""Paint the midday cumulus sky shared by the clear daytime maps.

Cuts single clouds out of the kloofendal_48d_partly_cloudy_puresky panorama (noon_puffs.jpg), greys their
bases and lays them over a measured blue gradient, small and dense near the horizon and
large and spread out higher up. The disc around the sun stays clear.
"""
import argparse
import os
from pathlib import Path
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image

SKY = Path(__file__).resolve().parents[3] / "src/client/assets/sky"
SOURCE = Path(__file__).resolve().parent / "noon_puffs.jpg"
LUMA = np.array([0.2126, 0.7152, 0.0722])
TINT = np.array([0.84, 0.84, 0.82])
SATURATION = 1.07 * 0.9
REACH = np.radians(100.008)
SUN = (0.6005, 0.7509)
HORIZON = 921
PUFFS = (
    (694, 522, 1150, 698),
    (1446, 532, 1836, 722),
    (2, 706, 132, 804),
    (154, 706, 306, 788),
    (256, 756, 360, 836),
    (400, 690, 540, 740),
    (478, 730, 568, 782),
    (606, 746, 748, 814),
    (822, 736, 1026, 806),
    (1034, 680, 1200, 756),
    (1038, 752, 1202, 800),
    (1184, 804, 1350, 866),
    (1506, 768, 1760, 848),
    (3126, 626, 3670, 792),
    (3268, 586, 3362, 650),
    (3362, 746, 3486, 818),
    (3834, 742, 4018, 832),
    (3934, 640, 4086, 728),
    (3632, 774, 3826, 844),
)
BANDS = (
    (1.2, 3.4, 6, 0.33, 0.8),
    (3.2, 8, 11, 0.38, 0.95),
    (8, 17, 16.5, 0.425, 1),
    (17, 34, 20, 0.53, 1),
    (34, 62, 20, 0.80, 1),
)
AIR = (
    (0, (40, 82, 152)),
    (330, (48, 95, 166)),
    (560, (62, 114, 180)),
    (700, (76, 129, 190)),
    (800, (106, 153, 202)),
    (870, (140, 176, 207)),
    (921, (162, 188, 208)),
    (1023, (162, 188, 208)),
)


def shown(photo):
    linear = np.minimum(photo ** 2.2, 0.95)
    light = (linear @ LUMA)[..., None]
    linear = light + (linear - light) * 0.8
    light = (linear @ LUMA)[..., None]
    chroma = np.ptp(linear, axis=-1)[..., None]
    linear = light + (linear - light) * (SATURATION + (1 - chroma) * 0.12)
    warm = np.clip((light - 0.12) / 0.58, 0, 1)
    warm = warm * warm * (3 - 2 * warm)
    linear = linear * (np.array([0.99, 0.995, 1.012]) * (1 - warm) + np.array([1.01, 1.0, 0.988]) * warm)
    linear = linear + (linear * linear * (3 - 2 * linear) - linear) * 0.3
    linear = np.maximum(linear - 0.018, 0) * 1.018 * TINT

    return np.clip(linear, 0, 1) ** (1 / 2.2)


def source_for(goal):
    photo = goal.copy()

    for _ in range(60):
        photo = np.clip(photo + (goal - shown(photo)) * 0.7, 0, 1)

    return photo


def air(height):
    rows = np.arange(height)
    goal = np.stack([np.interp(rows, [r for r, _ in AIR], [c[k] for _, c in AIR]) for k in range(3)], -1) / 255

    return source_for(goal)


def ramp(low, high, value):
    value = np.clip((value - low) / (high - low), 0, 1)

    return value * value * (3 - 2 * value)


def joined(cover):
    solid = cover > 0.25
    height, width = solid.shape
    seed = np.zeros_like(solid)
    seed[height * 2 // 5 : height * 3 // 5, width * 2 // 5 : width * 3 // 5] = True
    seed &= solid

    while True:
        grown = seed.copy()
        grown[1:] |= seed[:-1]
        grown[:-1] |= seed[1:]
        grown[:, 1:] |= seed[:, :-1]
        grown[:, :-1] |= seed[:, 1:]
        grown &= solid

        if (grown == seed).all():
            break

        seed = grown

    for _ in range(4):
        seed[1:] |= seed[:-1].copy()
        seed[:-1] |= seed[1:].copy()
        seed[:, 1:] |= seed[:, :-1].copy()
        seed[:, :-1] |= seed[:, 1:].copy()

    return cover * seed


def blur(plane, reach):
    kernel = np.hanning(2 * reach + 3)[1:-1]
    kernel /= kernel.sum()

    for axis in (0, 1):
        pad = [(reach, reach) if k == axis else (0, 0) for k in (0, 1)]
        plane = np.apply_along_axis(np.convolve, axis, np.pad(plane, pad), kernel, "valid")

    return plane


def border(height, width):
    down, across = np.arange(height)[:, None], np.arange(width)[None]

    return np.minimum(np.minimum(down, height - 1 - down), np.minimum(across, width - 1 - across))


def puffs(photo, first=500):
    found = []
    blue = (photo[..., 2] - photo[..., 0]) / np.maximum(photo.max(-1), 1e-3)

    for left, top, right, bottom in PUFFS:
        area = np.s_[top - first : bottom - first, left:right]
        clear = np.percentile(blue[area], 88)
        cover = ramp(0.16, 0.74, 1 - (blue[area] - 0.085) / (clear - 0.085))
        edge = border(bottom - top, right - left)
        shape = joined(cover * ramp(0, 6, edge))
        rows, columns = np.nonzero(shape > 0.05)
        tight = np.s_[rows.min() : rows.max() + 1, columns.min() : columns.max() + 1]
        shape, tone = shape[tight], (photo[area] @ LUMA)[tight]
        firm = shape ** 3
        tone = np.where(shape > 0.9, tone, blur(tone * firm, 4) / np.maximum(blur(firm, 4), 1e-3))
        found.append((shape, shaded(shape, np.clip(tone, 0.3, 1))))

    return found


def shaded(shape, light):
    under = np.cumsum(shape, 0) / np.maximum(shape.sum(0), 1e-3)
    reach = max(shape.shape[1] // 14, 2)
    kernel = np.hanning(2 * reach + 3)[1:-1]
    under = np.apply_along_axis(lambda row: np.convolve(np.pad(row, reach, mode="edge"), kernel / kernel.sum(), "valid"), 1, under)
    solid = shape > 0.6
    level = np.median(light[solid])
    body = 0.885 + (light - level) * 1.35

    return np.clip(body - 0.19 * ramp(0.45, 1.0, under) * ramp(0, 0.3, shape), 0.42, 1)


def strewn(parts, height, width, horizon, seed=5):
    rng = np.random.default_rng(seed)
    out, shade = np.zeros((height, width)), np.zeros((height, width))
    lane = height / np.degrees(REACH)

    for low, high, size, gap, share in BANDS:
        taken = []

        for _ in range(4000):
            up = np.exp(rng.uniform(np.log(low), np.log(high)))
            across = rng.uniform(0, 360)
            wide = size * (up / np.sqrt(low * high)) ** 0.7 * rng.uniform(0.62, 1.35)
            near = np.degrees(SUN[1]) - up, (across - SUN[0] * 360 + 180) % 360 - 180

            if np.hypot(near[0], near[1] * np.cos(np.radians(up))) < 9 + wide * 0.62:
                continue

            if any(np.hypot((up - a) * 2.0, ((across - b + 180) % 360 - 180) * np.cos(np.radians(up))) < (wide + c) * gap for a, b, c in taken):
                continue

            taken.append((up, across, wide))
            columns = max(int(wide / 360 * width / np.cos(np.radians(up))), 6)
            fit = [part for part in parts if part[0].shape[1] > columns * 0.62] or parts[:2]
            shape, tone = fit[rng.integers(len(fit))]
            rows = max(int(wide * lane * shape.shape[0] / shape.shape[1] * rng.uniform(0.95, 1.25) * np.interp(up, (3, 14), (0.62, 1))), 4)
            shape, tone = (np.asarray(Image.fromarray(q.astype(np.float32)).resize((columns, rows), Image.LANCZOS if rows < q.shape[0] else Image.BICUBIC)) for q in (shape, tone))

            if rng.random() < 0.5:
                shape, tone = shape[:, ::-1], tone[:, ::-1]

            shape = np.clip(shape, 0, 1) * share
            top = int(horizon - up * lane - rows / 2)

            if top < 0 or top + rows > horizon + 2:
                continue

            at = np.arange(top, top + rows)[:, None], (int(across / 360 * width) + np.arange(columns)) % width
            shade[at] = shade[at] * (1 - shape) + tone * shape
            out[at] = 1 - (1 - out[at]) * (1 - shape)

    return out, shade / np.maximum(out, 1e-3)


def sunlight(height, width):
    polar = (np.arange(height)[:, None] + 0.5) / height * REACH
    around = ((np.arange(width)[None] + 0.5) / width - SUN[0]) * 2 * np.pi

    return np.cos(polar) * np.sin(SUN[1]) + np.sin(polar) * np.cos(SUN[1]) * np.cos(around)


def paint(photo, height=1024, width=4096):
    cover, light = strewn(puffs(photo), height, width, HORIZON)
    lit = ramp(0.55, 0.95, light)[..., None]
    cloud = light[..., None] * (np.array([0.915, 1.0, 1.12]) * (1 - lit) + np.array([1.0, 0.995, 0.985]) * lit)
    near = sunlight(height, width)[..., None]
    sky = air(height)[:, None] * np.ones((1, width, 1))
    glow = 0.42 * np.exp((near - 1) * 26) + 0.55 * np.exp((near - 1) * 420)
    sky = sky + (np.array([1.0, 0.985, 0.94]) - sky) * glow
    cloud = cloud + (1 - cloud) * 0.7 * np.exp((near - 1) * 60)
    cover = cover[..., None]
    shown_sky = sky * (1 - cover) + cloud * cover

    return shown_sky + (1 - shown_sky) * ramp(0.99985, 0.99994, near)


def pack(image):
    chain = []
    level = image

    while min(level.size) >= 4:
        chain.append(etcpak.compress_etc2_rgb(level.convert("RGBA").tobytes(), *level.size))
        level = level.resize((level.size[0] // 2, level.size[1] // 2), Image.BOX)

    blob = bytearray(b"DFE2") + struct.pack("<HHBB", *image.size, len(chain), 0)

    for part in chain:
        blob += struct.pack("<I", len(part)) + part

    return blob


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=SKY)
    parser.add_argument("--source", type=Path, default=SOURCE)
    args = parser.parse_args()

    source = np.asarray(Image.open(args.source).convert("RGB"), np.float64) / 255
    image = Image.fromarray(np.rint(np.clip(paint(source), 0, 1) * 255).astype(np.uint8))

    image.save(args.output / "noon_cumulus.jpg", quality=92, subsampling=2)
    (args.output / "noon_cumulus.etc").write_bytes(pack(image))
