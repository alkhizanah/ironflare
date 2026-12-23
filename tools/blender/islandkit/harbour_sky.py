"""Midday sky of the islands: the photographed cumulus of the kloofendal panorama on a deep clear blue.

python3 tools/blender/islandkit/harbour_sky.py SOURCE_JPG OUTPUT_FOLDER

SOURCE_JPG is tools/blender/islandkit/plates/kloofendal_clouds.jpg.
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "midkit")]
from clear_noon import backdrop, enclosed
from noon_cumulus import pack
from weathered_atlas import blur, step

SUN = (0.60, 0.4646)
TURN = 0
SIZE = 0.54
AIR = (
    (0.0, (38, 88, 167)),
    (0.30, (51, 107, 187)),
    (0.55, (67, 130, 207)),
    (0.70, (80, 146, 216)),
    (0.80, (118, 176, 229)),
    (0.87, (146, 194, 234)),
    (0.90, (168, 206, 237)),
    (1.0, (168, 206, 237)),
)


def sunward(height, width):
    polar = (np.arange(height)[:, None] + 0.5) / height * np.radians(100.008)
    around = ((np.arange(width)[None] + 0.5) / width - SUN[0]) * 2 * np.pi
    level = SUN[1] * np.radians(100.008)

    return np.cos(polar) * np.cos(level) + np.sin(polar) * np.sin(level) * np.cos(around)


def shrunk(planes, cover):
    high, wide = cover.shape
    turn = int(np.argmin(blur(cover[int(high * 0.5) : int(high * 0.8)], 3).max(0)))
    cover, planes = np.roll(cover, -turn, 1), [np.roll(plane, -turn, 1) for plane in planes]
    marks, _ = ndimage.label(ndimage.binary_dilation(cover > 0.06, iterations=2))
    out = [np.zeros_like(plane) for plane in planes]
    veil = np.zeros_like(cover)
    rng = np.random.default_rng(8)

    def put(parts, top, left):
        rows, cols = np.arange(top, top + parts[0].shape[0])[:, None], np.arange(left, left + parts[0].shape[1])[None] % wide
        wins = parts[0] > veil[rows, cols]
        for plane, part in zip(out, parts[1:]):
            plane[rows, cols] = np.where(wins, part, plane[rows, cols])
        veil[rows, cols] = np.maximum(veil[rows, cols], parts[0])

    for k, box in enumerate(ndimage.find_objects(marks), 1):
        mine = marks[box] == k
        if mine.sum() < 160:
            continue

        def drawn(size, flip):
            shape = [max(4, round(n * size)) for n in mine.shape]
            parts = [np.asarray(Image.fromarray(p.astype("f4")).resize(shape[::-1], Image.Resampling.LANCZOS)) for p in (cover[box] * mine, *(plane[box] for plane in planes))]
            parts[0] = np.clip(parts[0], 0, 1)

            return [part[:, ::-1] for part in parts] if flip else parts

        parts = drawn(0.40 if mine.sum() > 60000 else SIZE if mine.sum() > 2600 else 0.9, False)
        middle = [(edge.start + edge.stop) / 2 for edge in box]
        put(parts, round(middle[0] - parts[0].shape[0] / 2), round(middle[1] - parts[0].shape[1] / 2))
        if mine.sum() < 1200 or box[0].start < high * 0.45:
            continue
        for shift, low in ((0.37, 0.785),):
            parts = drawn(min(0.38, 130 / mine.shape[1]), True)
            put(parts, round(high * (low + rng.uniform(-0.035, 0.012)) - parts[0].shape[0]), round(middle[1] + wide * (shift + rng.uniform(-0.03, 0.03))))

    return np.roll(veil, turn, 1), [np.roll(plane, turn, 1) for plane in out]


def settled(glow):
    return np.rint(glow * 24) / 24


def paint(rgb):
    high, wide = rgb.shape[:2]
    y = (np.arange(high) + 0.5)[:, None] / high
    x = (np.arange(wide) + 0.5)[None] / wide
    old = backdrop(rgb)
    chroma = (rgb[..., 2] - rgb[..., 0]) / np.maximum(old[..., 2] - old[..., 0], 0.05)
    cover = step(1 - chroma, 0.10, 0.92)
    cover = np.maximum(cover, 0.90 * step(blur(enclosed(step(1 - chroma, 0.12, 0.70), 3), 7), 0.40, 0.85))
    mass = step(x, 0.50, 0.545) * (1 - step(x, 0.955, 0.985)) * (1 - step(y, 0.525, 0.555))
    cover = cover * (1 - mass) * step(y, 0.225, 0.262) * (1 - step(y, 0.815, 0.862))

    red = rgb[..., 0]
    fine = red - blur(red, 5)
    wide_form = red - blur(red, 26)
    cover, (fine, wide_form) = shrunk((fine, wide_form), cover)
    drop = 9
    above = np.clip(blur(np.vstack([np.repeat(cover[:1], drop, 0), cover[:-drop]]), 5), 0, 1)
    solid = np.clip(blur(cover, 4), 0, 1)
    lift = np.clip(1.0 - 0.80 * (above * solid) ** 1.6 + 1.5 * wide_form + 2.6 * fine, 0, 1)[..., None]
    cloud = np.array([0.56, 0.67, 0.84]) * (1 - lift) + np.array([1.0, 0.998, 0.99]) * lift

    rows = np.stack([np.interp(y[:, 0], [r for r, _ in AIR], [c[k] for _, c in AIR]) for k in range(3)], -1) / 255
    near = np.clip(np.roll(sunward(high, wide), -TURN, 1), 0, 1)[..., None]
    clear = rows[:, None] + (1 - rows[:, None]) * (0.10 * settled(near**6) + 0.30 * near**60 + 0.55 * near**900)
    out = clear * (1 - cover[..., None]) + cloud * cover[..., None]

    return np.clip(np.roll(out, TURN, 1), 0, 1)


def main():
    source, folder = Path(sys.argv[1]), Path(sys.argv[2])
    painted = paint(np.asarray(Image.open(source).convert("RGB"), float) / 255)
    dots = np.random.default_rng(4).uniform(-0.5, 0.5, (painted.shape[0], 4, 3))
    grain = np.tile(dots, (1, painted.shape[1] // 4, 1))
    image = Image.fromarray(np.clip(np.rint(painted * 255 + grain), 0, 255).astype("u1"))
    image.save(folder / "harbour_noon.jpg", quality=90, subsampling=0, optimize=True)
    (folder / "harbour_noon.etc").write_bytes(pack(image))


if __name__ == "__main__":
    main()
