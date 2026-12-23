"""Midday sky of Forest Camp: crisp white cumulus with grey-blue bases over a clean blue gradient.

python3 tools/blender/midkit/forest_noon.py KLOOFENDAL_48D_HDR OUTPUT_FOLDER

The clouds come from the 4k kloofendal_48d_partly_cloudy_puresky panorama by Poly Haven (CC0).
"""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "islandkit"), str(HERE.parent / "suburb")]
from clear_noon import blur, step
from noon_sky import pack

TOP = np.array([40, 98, 178]) / 255
MIDDLE = np.array([80, 146, 214]) / 255
RIM = np.array([156, 200, 234]) / 255
BASE = np.array([0.545, 0.61, 0.70])
CREST = np.array([1.0, 0.99, 0.965])
SIZE = (4096, 1024)
REACH = 100.008
TURN = 0.628


def upper(p):
    d = open(p, 'rb').read()
    i = d.index(b'\n\n') + 2
    j = d.index(b'\n', i)
    _, h, _, w = d[i:j].split()
    h = int(h)
    w = int(w)
    o = j + 1
    out = np.zeros((h, w, 4), np.uint8)
    b = d

    for y in range(h):
        o += 4

        for c in range(4):
            x = 0
            row = out[y, :, c]

            while x < w:
                n = b[o]
                o += 1

                if n > 128:
                    row[x:x + n - 128] = b[o]
                    o += 1
                    x += n - 128
                else:
                    row[x:x + n] = np.frombuffer(b, np.uint8, n, o)
                    o += n
                    x += n

    out = out[: h // 2].astype(np.float64)

    return out[:, :, :3] * np.exp2(out[:, :, 3:] - 136)


def islands(mask, unit=4):
    small = mask.reshape(mask.shape[0] // unit, unit, mask.shape[1] // unit, unit).any((1, 3))
    marks = np.where(small, np.arange(1, small.size + 1).reshape(small.shape), 0)

    while True:
        wide = np.pad(marks, 1)
        near = np.max([wide[1 + a:wide.shape[0] - 1 + a, 1 + b:wide.shape[1] - 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], 0)
        near = np.where(small, near, 0)

        if (near == marks).all():
            break

        marks = near

    full = np.kron(marks, np.ones((unit, unit), int))

    for mark in np.unique(marks[marks > 0]):
        rows, columns = np.nonzero(marks == mark)
        box = (slice(rows.min() * unit, (rows.max() + 1) * unit), slice(columns.min() * unit, (columns.max() + 1) * unit))

        yield box, full[box] == mark


def bent(planes, rng):
    h, w = planes[0].shape
    pad = ((h // 5, h // 5), (w // 10, w // 10))
    planes = [np.pad(plane, pad, mode="edge" if k else "constant") for k, plane in enumerate(planes)]
    h, w = planes[0].shape
    rows, columns = np.mgrid[0:h, 0:w].astype(float)
    push = []

    for reach in (h * 0.075, w * 0.045):
        coarse = Image.fromarray(rng.uniform(-1, 1, (3, 4)).astype(np.float32))
        push.append(np.asarray(coarse.resize((w, h), Image.Resampling.BICUBIC)) * reach)

    down = np.clip(rows + push[0], 0, h - 1).round().astype(int)
    over = np.clip(columns + push[1], 0, w - 1).round().astype(int)

    return [plane[down, over] for plane in planes]


def relit(mask, detail):
    size = max(1.0, mask.shape[0] / 26)
    inside = np.pad(mask, 24)
    under = np.cumsum(inside, 0) / np.maximum(inside.sum(0), 1e-3)
    under = (blur(under * inside, size * 1.6) / np.maximum(blur(inside, size * 1.6), 1e-3))[24:-24, 24:-24]
    level = np.pad(detail, 24, mode="edge")
    crisp = (level - blur(level, size * 1.5))[24:-24, 24:-24]
    thick = blur(inside, size)[24:-24, 24:-24]
    lift = np.clip(1.02 - 0.86 * step(under, 0.12, 0.95) * step(thick, 0.3, 0.95) + crisp * 2.3, 0, 1)[..., None]

    return BASE * (1 - lift) + CREST * lift


def scatter(cover, ink):
    found = []

    for box, own in islands(blur(cover, 3) > 0.12):
        rows, columns = box
        wide, tall = columns.stop - columns.start, rows.stop - rows.start

        if 60 < wide < 900 and 26 < tall < 300 and rows.start > 380 and rows.stop < 885:
            firm = blur(own.astype(float), 9) > 0.92

            if (cover[rows, columns][firm] < 0.8).mean() > 0.35:
                continue

            found.append((wide * tall, rows, columns, own))

    found.sort(key=lambda item: -item[0])
    rng = np.random.default_rng(6)
    paper, tone = cover.copy(), ink.copy()
    hearts = rng.uniform(0, SIZE[0], 15)
    broad = found[: max(6, len(found) // 2)]
    print("clouds", len(found))

    for picks, widths, tries, crowd, apart in ((broad, (190, 320), 10, 0.04, 900), (found, (95, 185), 38, 0.05, 420), (found, (40, 90), 70, 0.05, 160)):
        used = {}

        for turn in range(tries):
            _, rows, columns, own = picks[turn % len(picks)]
            base = int(rng.uniform(0, 1) ** 0.75 * 330) + 540
            flat = np.interp(base, (540, 870), (1.0, 0.62))
            size = rng.uniform(*widths) / own.shape[1]
            shape = (max(8, round(own.shape[1] * size * rng.uniform(0.85, 1.25))), max(6, round(own.shape[0] * size * flat)))
            planes = [cover[rows, columns] * own, *np.moveaxis(ink[rows, columns], -1, 0)]
            planes = [np.asarray(Image.fromarray(plane.astype(np.float32)).resize(shape, Image.Resampling.LANCZOS)) for plane in planes]

            if rng.random() < 0.5:
                planes = [plane[:, ::-1] for plane in planes]

            planes = bent(planes, rng)
            shape = planes[0].shape[::-1]
            planes[0] = np.clip(planes[0], 0, 1)
            planes[0] = np.clip(np.maximum(blur(planes[0], 0.8), step(blur(planes[0], shape[1] / 11), 0.5, 0.8)), 0, 1)

            for _ in range(40):
                top = int(np.clip(base - shape[1] + rng.integers(-60, 1), 380, 868 - shape[1]))
                left = int(rng.choice(hearts) + rng.normal(0, 150)) % SIZE[0]
                gaps = [abs((left - one + SIZE[0] // 2) % SIZE[0] - SIZE[0] // 2) for one in used.get(turn % len(picks), [])]

                if gaps and min(gaps) < apart:
                    continue

                at = np.ix_(np.arange(shape[1]) + top, (np.arange(shape[0]) + left) % SIZE[0])
                mask = np.clip(planes[0], 0, 1)

                if (paper[at] * mask).sum() / max(mask.sum(), 1) < crowd:
                    over = mask[..., None]
                    fill = relit(mask, planes[1])
                    tone[at] = tone[at] * (1 - over) + fill * over
                    paper[at] = 1 - (1 - paper[at]) * (1 - mask)
                    used.setdefault(turn % len(picks), []).append(left)
                    break

    return paper, tone


def repaint(sky):
    rows = (np.arange(SIZE[1]) + 0.5) / SIZE[1] * REACH / 90 * sky.shape[0] - 0.5
    rows = np.clip(rows, 0, sky.shape[0] - 1)
    top = np.floor(rows).astype(int)
    part = (rows - top)[:, None, None]
    sky = sky[top] * (1 - part) + sky[np.minimum(top + 1, sky.shape[0] - 1)] * part
    light = sky @ np.array([0.2126, 0.7152, 0.0722])
    sun = np.argmax(blur(np.minimum(light, np.percentile(light, 99.99)), 6).max(0))
    ratio = sky[..., 0] / np.maximum(sky[..., 2], 1e-6)
    air = np.array([np.percentile(row, 12) for row in ratio])
    air = np.convolve(np.pad(air, 24, mode="edge"), np.ones(49) / 49, "valid")[:, None]
    y = (np.arange(SIZE[1]) + 0.5)[:, None] / SIZE[1]
    cover = step((ratio - air) / np.maximum(0.86 - air, 0.12), 0.16, 0.62)
    glow = np.log2(np.maximum(light, 1e-6))
    body = cover > 0.6
    low, high = np.percentile(glow[body], 6), np.percentile(glow[body], 95)
    level = np.clip((glow - low) / (high - low), 0, 1.15)
    near = blur(np.where(body, level, 0).astype(float), 26) / np.maximum(blur(body.astype(float), 26), 0.02)
    lift = np.clip(0.55 * level + 0.45 * (0.62 + (level - near) * 2.4), 0, 1)
    lift = step(lift, 0.02, 0.9)[..., None]
    ink = BASE * (1 - lift) + CREST * lift
    haze = 0.4 * step(y, 0.70, 0.89)[..., None]
    ink = ink * (1 - haze) + np.array([0.88, 0.925, 0.965]) * haze
    cover, ink = scatter(cover, ink)
    drop = np.clip(y / 0.89, 0, 1)[..., None]
    out = TOP + (MIDDLE - TOP) * step(drop, 0.05, 0.72) + (RIM - MIDDLE) * step(drop, 0.58, 1.04)
    cover = (cover * (1 - step(y, 0.885, 0.9)))[..., None]
    out = out * (1 - cover) + ink * cover
    print("cover", cover[int(SIZE[1] * 0.5) : int(SIZE[1] * 0.86)].mean().round(3), "sun", sun / SIZE[0])

    return np.roll(np.clip(out, 0, 1), round(TURN * SIZE[0]) - sun, axis=1)


def main():
    sky, folder = upper(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    image = Image.fromarray(np.uint8(repaint(sky) * 255 + 0.5))
    image.save(folder / "islands_cumulus.jpg", quality=86, subsampling=2, optimize=True)
    (folder / "islands_cumulus.etc").write_bytes(pack(image))


if __name__ == "__main__":
    main()
