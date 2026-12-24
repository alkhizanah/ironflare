"""Paint the 2048 px Alpine prop atlas from CC0 photo scans.

Every cell shows its material at real size: boards joined end to end from whole
scanned planks, stone, slate, snow and steel lit softly from the top of the cell
by their own scanned relief. Run with the folder that holds the maps:

    Poly Haven (https://polyhaven.com/license), <asset>_<diff|nor|ao>.jpg, nor is the GL map
      4k  weathered_plank_siding weathered_brown_planks dark_wooden_planks old_planks_02
          weathered_planks wood_planks_grey brown_planks_03
      2k  beam_wall_01 pine_bark castle_wall_slates marble_cliff_03 marble_cliff_05
          rock_08 roof_slates_03 corrugated_iron rusty_metal_04
          green_metal_rust wood_peeling_paint_weathered hessian_230
    ambientCG (https://docs.ambientcg.com/license/), <asset>/<asset>_2K-JPG_<map>.jpg
          TreeEnd003 TreeEnd005 Snow010A Snow006 Ice003
"""
import functools
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SIZE = 2048
LUMA = np.array([.22, .66, .12])
RECT = {f"board{i}": (0, 768 + 32 * i, 1024, 32) for i in (0, 1, 2, 3, 6, 7)}
RECT.update(
    log=(0, 896, 1024, 64),
    masonry=(0, 0, 256, 192), bark=(256, 0, 128, 192), end=(384, 0, 128, 112), cut=(384, 112, 128, 80),
    panel=(512, 0, 512, 192), rock=(0, 192, 512, 192), slates=(512, 192, 256, 192), tin=(768, 192, 256, 128),
    beam0=(768, 320, 256, 32), beam1=(768, 352, 256, 32), front=(0, 384, 256, 96), lime=(0, 480, 256, 96),
    snow=(256, 384, 384, 144), lip=(256, 528, 384, 48), block=(640, 384, 128, 96), ice=(640, 480, 128, 96), glass=(768, 384, 256, 192),
    paint=(0, 576, 256, 128), slat0=(0, 704, 256, 32), slat1=(0, 736, 256, 32), shutter=(256, 576, 128, 192),
    tank=(384, 576, 256, 128), canvas=(384, 704, 128, 64), bough=(512, 704, 128, 64), plate=(640, 576, 128, 192),
    rail=(768, 576, 256, 96), liftglass=(768, 672, 128, 96), firn=(896, 672, 128, 96),
)
GUTTER = {name: 1.5 if w > 200 and h in (32, 64) else 4 for name, (_, _, w, h) in RECT.items()}
SEAMS = {
    "weathered_plank_siding": (177, 439, 736, 1014, 1312, 1615, 1911, 2208, 2483, 2783, 3068, 3370, 3670, 3959),
    "weathered_brown_planks": (160, 475, 786, 1105, 1421, 1738, 2052, 2362, 2676, 2992, 3306, 3626, 3947),
    "dark_wooden_planks": (239, 656, 1102, 1556, 2047, 2512, 2968, 3407, 3865),
    "old_planks_02": (496, 1065, 1650, 2226, 2811, 3427, 4010),
    "weathered_planks": (200, 648, 1108, 1570, 2031, 2483, 2950, 3407, 3846),
    "wood_planks_grey": (3, 818, 1637, 2455, 3276, 4090),
    "brown_planks_03": (2, 478, 920, 1381, 1801, 2215, 2663, 3104, 3592, 4090),
}
UPRIGHT = {"old_planks_02", "weathered_planks", "wood_planks_grey", "brown_planks_03"}
SID, BRN, DRK, OLD, WEA, GRY, PAL = SEAMS
MAPS = Path()


def fit(a, w, h):
    if a.ndim == 2:
        return np.asarray(Image.fromarray(np.float32(a)).resize((w, h), Image.Resampling.LANCZOS), float)

    return np.dstack([fit(a[..., k], w, h) for k in range(a.shape[2])])


def blur(a, radius):
    if a.ndim == 3:
        return np.dstack([blur(a[..., k], radius) for k in range(a.shape[2])])

    h, w = a.shape
    pad = int(min(3 * radius, h - 1, w - 1))
    soft = np.pad(a, pad, mode="reflect")
    fy, fx = np.fft.fftfreq(soft.shape[0])[:, None], np.fft.rfftfreq(soft.shape[1])[None]
    soft = np.fft.irfft2(np.fft.rfft2(soft) * np.exp(-2 * (np.pi * radius) ** 2 * (fx * fx + fy * fy)), soft.shape)

    return soft[pad:pad + h, pad:pad + w]


def noise(shape, cells, seed):
    small = Image.fromarray(np.uint8(np.random.default_rng(seed).integers(0, 256, cells)))

    return np.asarray(small.resize(shape[::-1], Image.Resampling.BICUBIC), float) / 127.5 - 1


@functools.lru_cache(4)
def scan(name, gain=1., cavity=.5):
    tags = ("diff", "nor", "ao") if (MAPS / f"{name}_diff.jpg").exists() else ("Color", "NormalGL", "AmbientOcclusion")
    path = lambda tag: MAPS / (f"{name}_{tag}.jpg" if tag in ("diff", "nor", "ao") else f"{name}/{name}_2K-JPG_{tag}.jpg")
    diff = Image.open(path(tags[0])).convert("RGB")
    size = diff.size
    diff = np.asarray(diff, float)
    n = np.asarray(Image.open(path(tags[1])).convert("RGB").resize(size), float) / 127.5 - 1
    ao = np.asarray(Image.open(path(tags[2])).convert("L").resize(size), float) / 255 if path(tags[2]).exists() else np.ones(size[::-1])

    if name in UPRIGHT:
        diff, ao, n = np.rot90(diff), np.rot90(ao), np.rot90(n)
        n = np.dstack((-n[..., 1], n[..., 0], n[..., 2]))

    light = n @ np.array([-.28, .62, .73])
    relief = np.clip(1 + gain * (light - np.median(light)), .35, 1.8)

    return np.float32(diff * (relief * (1 - cavity + cavity * ao ** 1.3))[..., None])


def even(a, radius, amount=.8):
    value = a @ LUMA
    soft = blur(value, radius)

    return a * ((value.mean() / np.maximum(soft, 4)) ** amount)[..., None]


def grade(a, tone, gain=1., keep=.4, spread=None):
    value = a @ LUMA
    hue = a / np.maximum(value, 2)[..., None]
    hue = hue / hue.mean((0, 1))
    level = value / value.mean() - 1
    gain = spread / level.std() if spread else gain
    level = gain * level
    level = np.where(level > 0, np.tanh(level * .9) / .9, -np.tanh(-level * 1.1) / 1.1)
    out = np.maximum(1 + level, .06)[..., None] * np.clip(hue, .6, 1.6) ** keep

    return out / out.mean((0, 1)) * np.asarray(tone, float)


def crisp(a, radius=.8, amount=.6):
    return a + amount * (a - blur(a, radius))


@functools.lru_cache(None)
def plank(name, k, height, flip=False):
    seams = SEAMS[name]
    inset = 13
    a = scan(name)[seams[k] + inset:seams[k + 1] - inset]
    a = fit(a, round(a.shape[1] * height / a.shape[0]), height)

    return a[:, ::-1] if flip else a


def joined(parts, width, overlap, seed):
    rng = np.random.default_rng(seed)
    height = parts[0].shape[0]
    out = np.zeros((height, width, 3))
    at, k = 0, 0

    while at < width:
        part = parts[k % len(parts)]
        part = np.roll(part, int(rng.integers(0, part.shape[1])), 1) if k >= len(parts) else part
        part = part / (part @ LUMA).mean()
        n = min(part.shape[1], width - at)

        if at:
            m = min(overlap, n)
            y = np.arange(height)[:, None]
            edge = m * (.5 + .32 * noise((height, 1), (7, 1), seed + k)[:, :1])
            t = np.clip((np.arange(m)[None] - edge) / 5 + .5, 0, 1)[..., None]
            out[:, at:at + m] = out[:, at:at + m] * (1 - t) + part[:, :m] * t
            out[:, at + m:at + n] = part[:, m:n]
        else:
            out[:, :n] = part[:, :n]

        at += n - (overlap if at + n < width else 0)
        k += 1

        if n == width - at or at + 1 >= width:
            break

    return out * 100


def lipped(a, points, values):
    y = (np.arange(a.shape[0]) + .5) * 64 / a.shape[0]

    return a * np.interp(y, points, values)[:, None, None]


def aged(a, seed, streak=.16, depth=1.3, checks=0, thick=1.7):
    h, w = a.shape[:2]
    rng = np.random.default_rng(seed)
    value = a @ LUMA
    fine = np.clip(value / np.maximum(blur(value, 5), 2), .3, 1.5)
    run = noise((h, w), (max(4, h // 9), max(3, w // 240)), seed) + .5 * noise((h, w), (max(6, h // 3), max(4, w // 120)), seed + 1)
    run = np.where(run < 0, 1.25 * run, .8 * run)
    a = a * (np.where(fine < 1, fine ** depth, fine ** (.6 * depth)) * (1 + streak * run))[..., None]
    a = a * (1 + .05 * run[..., None] * [-.4, 0, .7])
    y = np.arange(h)[:, None] + .5

    for _ in range(checks):
        length = int(rng.uniform(.06, .24) * 2048)
        start = int(rng.integers(-length // 3, max(1, w - length // 2)))
        x = np.arange(max(0, start), min(w, start + length))

        if len(x) < 12:
            continue

        t = (x - start) / length
        bend = np.interp(t, np.linspace(0, 1, 9), rng.normal(0, h * .012, 9).cumsum())
        mid = rng.uniform(.16, .84) * h + bend
        wide = rng.uniform(.6, thick) * np.sin(np.pi * np.clip(t, .02, .98)) ** .6 * h / 128 + .35
        gap = np.exp(-((y - mid) / wide) ** 2)
        lip = np.exp(-((y - mid - 2.2 * wide) / (1.3 * wide)) ** 2)
        a[:, x] = a[:, x] * (1 - .82 * gap + .22 * lip)[..., None]

    return a


def nailed(a, spots, size, streak):
    h, w = a.shape[:2]
    y, x = np.mgrid[:h, :w] + .5

    for cx, cy in spots:
        x0, x1 = max(0, int(cx - 14)), min(w, int(cx + 14))
        py, px = y[:, x0:x1], x[:, x0:x1]
        r = np.hypot(px - cx, py - cy)
        run = np.exp(-((px - cx) / 2.4) ** 2) * np.clip((py - cy) / 3, 0, 1) * np.exp(-np.maximum(py - cy, 0) / 20)
        a[:, x0:x1] *= (1 - streak * run)[..., None] ** [.8, 1., 1.15]
        a[:, x0:x1] *= np.interp(r, [0, size, size + .9, size * 2.6], [.42, .30, .62, 1])[..., None]
        glint = np.exp(-((px - cx + .5) ** 2 + (py - cy + .7) ** 2) / .7)
        a[:, x0:x1] += (46 * glint)[..., None]

    return a


def boards():
    out = {}
    plan = {
        0: ((SID, 3, 0), (SID, 11, 0), (BRN, 9, 0), (SID, 6, 1)),
        1: ((BRN, 0, 0), (SID, 8, 0), (BRN, 3, 1), (SID, 1, 0)),
        2: ((BRN, 6, 0), (BRN, 11, 0), (WEA, 2, 0), (WEA, 6, 0), (BRN, 4, 1)),
        3: ((DRK, 4, 0), (WEA, 1, 0), (DRK, 3, 0), (WEA, 7, 0), (DRK, 6, 1)),
        6: ((PAL, 1, 0), (PAL, 5, 0), (PAL, 3, 1), (PAL, 6, 0), (PAL, 2, 0)),
        7: ((PAL, 8, 0), (PAL, 6, 1), (GRY, 1, 0), (PAL, 4, 0), (GRY, 3, 0)),
    }
    tones = {0: (132, 101, 68), 1: (112, 82, 54), 2: (126, 95, 63), 3: (98, 74, 51), 6: (150, 143, 134), 7: (158, 150, 140)}

    for i, parts in plan.items():
        a = joined([plank(n, k, 64, f) for n, k, f in parts], 2048, 70, 40 + i)
        a = aged(crisp(even(a, 90, .55), .8, .5), 700 + 9 * i, .40, .9, 12)
        a = grade(a, tones[i], keep=.3, spread=.52)
        a = lipped(a, [0, 3, 5.5, 8, 12, 18, 46, 51, 55, 59, 64], [.07, .2, 1.05, 1.4, 1.24, 1.04, 1, .86, .6, .18, .06])
        rng = np.random.default_rng(300 + i)
        spots = [(x + rng.uniform(-9, 9), y + rng.uniform(-2, 2)) for x in range(110, 2048, 262) for y in (17, 47)]
        out[f"board{i}"] = nailed(a, spots, 1.9, .34)

    logs = [scan("beam_wall_01", 1.1)[a:b] for a, b in ((22, 325), (366, 655), (985, 1285), (1330, 1600))]
    parts = [fit(logs[k], 850, 128)[:, ::turn] for k, turn in ((1, 1), (3, -1), (2, 1))]
    parts = [grade(even(p, 60, .7), (100, 100, 100), keep=.05, spread=.27) for p in parts]
    a = joined(parts, 2048, 240, 61)
    a = crisp(even(a, 70, .75), .9, .5)
    a *= (1 + .10 * noise((128, 2048), (4, 22), 62))[..., None] + .035 * noise((128, 2048), (3, 15), 63)[..., None] * [1, 0, -1]
    a = grade(aged(a, 640, .55, 1.3, 30, 3.), (134, 105, 73), keep=.3, spread=.5)
    out["log"] = lipped(a, [0, 4, 12, 40, 52, 60, 64], [.86, 1.06, 1.08, 1, .82, .56, .42])

    return out


def slats():
    out = {}

    for i, (n, k) in enumerate(((BRN, 5), (BRN, 10))):
        a = plank(n, k, 58)[:, 60:60 + 506]
        a = grade(aged(crisp(fit(a, 506, 58), .8, .5), 760 + i, .36, 1., 4), ((146, 108, 62), (133, 95, 55))[i], keep=.4, spread=.25)
        a = lipped(a, [0, 2, 4, 8, 14, 50, 57, 61, 64], [.5, .8, 1.28, 1.12, 1, 1, .86, .56, .4])
        y, x = np.mgrid[:58, :506] + .5

        for at in (32, 474):
            r = np.hypot(x - at, y - 29)
            a *= (1 - .62 * np.exp(-r * r / 90))[..., None]
            a *= (1 - .34 * np.exp(-((x - at) / 4) ** 2) * np.clip((y - 29) / 20, 0, 1))[..., None] ** [.7, 1, 1.2]
            head = r < 6
            steel = 118 - 44 * (y - 29) / 6 + 10 * noise((58, 506), (30, 200), 5 + i)
            a[head] = (steel[..., None] * [.98, 1., 1.02])[head]
            slot = head & (np.abs((x - at) * .8 + (y - 29) * .6) < 1.1)
            a[slot] *= .4

        out[f"slat{i}"] = a

    return out


def upright_boards(width, height, count, source, tone, seed, vary, nails, spread=.24, keep=.35):
    rng = np.random.default_rng(seed)
    edges = np.linspace(0, width, count + 1).round().astype(int)
    out = np.zeros((height, width, 3))
    last = None

    for left, right in zip(edges, edges[1:]):
        pick = source[rng.integers(len(source))]

        while pick == last:
            pick = source[rng.integers(len(source))]

        last = pick
        wide = right - left
        a = plank(pick[0], pick[1], wide, bool(rng.integers(2)))
        need = height
        a = a if a.shape[1] >= need + 2 else fit(a, need + 2, wide)
        at = rng.integers(0, a.shape[1] - need)
        a = aged(a[:, at:at + need].copy(), int(rng.integers(1 << 30)), .5, 1.35, int(rng.integers(2, 6))).transpose(1, 0, 2)
        a = a / (a @ LUMA).mean()
        x = (np.arange(wide) + .5)[None, :, None]
        a = a * np.interp(x, [0, 1.4, 2.6, 5, wide - 6, wide - 3.4, wide - 1.8, wide], [.03, .12, .5, 1.06, .8, .42, .12, .03])
        bow = (np.arange(wide) + .5) / wide
        a = a * (.62 + .56 * np.sqrt(np.clip(1 - (1.9 * (bow - .44)) ** 2, 0, 1)))[None, :, None]
        out[:, left:right] = a * rng.uniform(1 - vary, 1 + vary) * (1 + rng.uniform(-.045, .045, 3) * [1, .3, -1])

    out = grade(crisp(out * 100, .8, .55), tone, keep=keep, spread=spread)
    y, x = np.mgrid[:height, :width] + .5

    for row in nails:
        for left, right in zip(edges, edges[1:]):
            for k in (.27, .73):
                cx, cy = left + (right - left) * k + rng.uniform(-.8, .8), row + rng.uniform(-1.5, 1.5)
                ys, xs = slice(max(0, int(cy - 5)), int(cy + 34)), slice(max(0, int(cx - 5)), int(cx + 6))
                px, py = x[ys, xs] - cx, y[ys, xs] - cy
                run = np.exp(-(px / 1.7) ** 2) * np.clip(py / 2, 0, 1) * np.exp(-np.maximum(py, 0) / 13)
                out[ys, xs] *= (1 - .32 * run)[..., None] ** [.75, 1, 1.2]
                out[ys, xs] *= np.interp(np.hypot(px, py), [0, 1.1, 1.8, 4], [.3, .4, .78, 1])[..., None]

    return out


def panels():
    mixed = [(SID, k) for k in (0, 2, 4, 5, 7, 9, 10, 12)] + [(BRN, k) for k in (0, 1, 3, 4, 7, 9, 10)] + [(OLD, k) for k in range(5)] + [(WEA, k) for k in (1, 2, 3, 5, 6)] + [(DRK, k) for k in (1, 2, 4, 5)] + [(PAL, k) for k in (0, 2, 7)]
    rail = [(BRN, k) for k in (0, 3, 4, 5, 6, 9, 10)] + [(SID, k) for k in (1, 3, 8)]

    return {
        "panel": upright_boards(1008, 368, 32, mixed, (128, 108, 87), 77, .24, (24, 184, 344), .5, .46),
        "rail": upright_boards(496, 176, 30, rail, (137, 100, 58), 21, .2, (18, 158), .4, .4),
    }


def shaped(a, inner, values, seed, wobble):
    h, w = a.shape[:2]
    y, x = np.mgrid[:h, :w] + .5
    edge = np.minimum.reduce((x, w - x, y, h - y)) + wobble * (noise((h, w), (h // 14, w // 14), seed) + .5 * noise((h, w), (h // 6, w // 6), seed + 1))

    return a * np.interp(edge, inner, values)[..., None]


def stone():
    wall = scan("castle_wall_slates", 1.25, .72)
    wall = fit(wall[330:330 + 1180, 160:160 + 1610], 496, 368)
    wall = grade(crisp(even(wall, 60, .5), .8, .55), (134, 132, 129), keep=.4, spread=.36)
    halves = [fit(scan("marble_cliff_03", 1.1, .55)[a:a + 860, b:b + 1270], 544, 368) for a, b in ((330, 0), (1130, 700))]
    halves = [half / half.mean((0, 1)) * 100 for half in halves]
    mix = np.clip((np.arange(80)[None] - 40 - 26 * noise((368, 1), (12, 1), 95)) / 10 + .5, 0, 1)[..., None]
    joint = halves[0][:, 464:] * (1 - mix) + halves[1][:, :80] * mix
    cliff = np.concatenate((halves[0][:, :464], joint, halves[1][:, 80:]), axis=1)
    broad, fine = blur(cliff, 7), cliff / np.maximum(blur(cliff, 7), 6)
    cliff = blur(even(broad, 120, .5), 1.5) * np.where(fine < .80, fine, np.clip(fine, .5, 1.5) ** .55)
    grain = scan("rock_08", 1.4, .7)[:736, :2016]
    grain = fit(grain, 1008, 368) @ LUMA
    cliff *= (1 + .5 * (grain / blur(grain, 5) - 1) + .10 * noise((368, 1008), (4, 11), 96))[..., None]
    cliff = grade(crisp(cliff, .9, .5), (128, 128, 128), keep=.10, spread=.30)
    face = fit(scan("rock_08", 1.4, .7)[200:1100, 300:1530], 240, 176)
    chips = fit(scan("marble_cliff_05", 1.3, .6)[900:1900, 400:1764], 240, 176)
    face = grade(crisp(face, .8, .7), (150, 148, 144), keep=.2, spread=.19) * (chips / blur(chips, 14)) ** .35
    face = shaped(face, [0, 3, 7, 13, 26], [.42, .7, 1.14, 1.06, 1], 8, 3.2)
    slate = fit(scan("roof_slates_03", 1.25, .7)[120:120 + 1536, 0:2048], 496, 368)
    slate = grade(crisp(slate, .8, .5), (96, 99, 104), keep=.5, spread=.4)

    return {"masonry": wall, "rock": cliff, "block": grade(face, (150, 148, 144), spread=.23, keep=.5), "slates": slate}


def timber_ends():
    disc = np.asarray(Image.open(MAPS / "TreeEnd003/TreeEnd003_2K-JPG_Color.jpg").convert("RGB"), float)
    lum = disc @ LUMA
    inside = lum > 9
    rows, cols = np.flatnonzero(inside.mean(1) > .12), np.flatnonzero(inside.mean(0) > .12)
    disc = disc[rows[0]:rows[-1], cols[0]:cols[-1]]
    ring = np.asarray(Image.open(MAPS / "TreeEnd005/TreeEnd005_2K-JPG_Color.jpg").convert("RGB"), float)[330:1750, 330:1750]
    ring = fit(ring, *disc.shape[1::-1])
    fine = ring / blur(ring, 40)
    disc = fit(disc * np.clip(fine, .4, 1.4) ** .9, 240, 208)
    bark = fit(scan("pine_bark", 1.3, .7)[0:700, 0:800], 240, 208)
    bark = grade(bark, (58, 47, 40), spread=.4)
    y, x = np.mgrid[:208, :240] + .5
    r = np.hypot((x - 120) / 120, (y - 104) / 104)
    mask = np.clip((disc @ LUMA - 14) / 20, 0, 1) * np.clip((1.02 - r) / .06, 0, 1)
    disc = disc / blur(disc @ LUMA, 9)[..., None] ** .5
    rings = np.sin(r * 74 + 1.6 * noise((208, 240), (5, 6), 44) + 5 * noise((208, 240), (2, 3), 45))
    disc *= (1 + .10 * rings + .14 * noise((208, 240), (9, 10), 46))[..., None]
    turn = np.arctan2(y - 104, x - 120)

    for at, wide, reach in ((.4, .034, .97), (2.5, .022, .55), (-1.7, .026, .72)):
        gap = np.abs(np.angle(np.exp(1j * (turn - at - .05 * noise((208, 240), (7, 8), 47))))) * r
        disc *= (1 - .75 * np.exp(-(gap / (wide * .6 * (1.1 - r))) ** 2) * np.clip((reach - r) / .2, 0, 1))[..., None]

    disc = grade(crisp(disc, .9, .6), (176, 140, 90), keep=.4, spread=.34)
    disc *= np.interp(r, [0, .7, .88, 1], [1.04, 1, .86, .62])[..., None]
    end = disc * mask[..., None] + bark * (1 - mask[..., None])
    cut = np.asarray(Image.open(MAPS / "TreeEnd005/TreeEnd005_2K-JPG_Color.jpg").convert("RGB"), float)[560:1400, 420:1800]
    cut = grade(crisp(fit(cut, 240, 144), .8, .9), (164, 123, 73), keep=.35, spread=.26)
    husk = fit(scan("pine_bark", 1.35, .75)[0:1853, 200:1127], 240, 368)

    return {"end": end, "cut": cut, "bark": grade(crisp(husk, .8, .5), (99, 84, 72), keep=.5, spread=.36)}


def rusted(shape, box, tone, amount, seed, spread=.09):
    h, w = shape
    x, y, bw, bh = box
    flake = fit(scan("rusty_metal_04", 1., .5)[y:y + bh, x:x + bw], w, h)
    red = np.clip((flake[..., 0] - flake[..., 2]) / np.maximum(flake.max(-1), 8), 0, 1)
    paint = fit(scan("green_metal_rust", 1., .4)[(y // 2):(y // 2) + bh // 2, (x // 2):(x // 2) + bw // 2], w, h) @ LUMA
    paint = paint / blur(paint, 30) - 1
    grit = flake @ LUMA
    grit = grit / blur(grit, 12) - 1
    level = 1 + spread * (paint / max(paint.std(), 1e-3) * .6 + grit / max(grit.std(), 1e-3) * .5) + .06 * noise(shape, (5, 9), seed)
    steel = np.asarray(tone, float) * level[..., None]
    order = np.argsort(np.argsort(blur(red, .7), axis=None)).reshape(shape) / red.size
    mask = np.clip((order - 1 + amount) / .05, 0, 1)
    rim = np.clip(blur(mask, 1.2) - mask, 0, 1)
    rust = np.array([98, 70, 52.]) * np.clip(1 + .5 * grit, .4, 1.6)[..., None]

    return (steel * (1 - .28 * rim)[..., None]) * (1 - mask[..., None]) + rust * mask[..., None]


def steel():
    out = {}

    for i in range(2):
        a = rusted((61, 508), ((0, 900)[i], (60, 1150)[i], 2000, 250), (190, 195, 201), (.035, .05)[i], 3 + i)
        x, y = np.arange(508) + .5, np.arange(61) + .5
        streak = np.clip(noise((61, 508), (1, 130), 9 + i), 0, 1) * np.interp(y, [0, 20, 61], [.2, .6, 1])[:, None]
        a *= (1 - .20 * streak)[..., None] ** [.8, 1, 1.12]
        a = lipped(a, [0, 1.6, 3.4, 7, 12, 50, 57, 61, 64], [.55, 1.2, 1.24, 1.06, 1, .98, .84, .56, .4])

        for at in (18, 490):
            seam = np.interp(np.abs(x - at), [0, 1.2, 3, 8], [.46, .66, 1.12, 1])[None, :, None]
            a *= seam

            for row in (16, 44):
                yy, xx = np.mgrid[:61, :508] + .5
                r = np.hypot(xx - at - (13 if at < 200 else -13), yy - row)
                a *= np.interp(r, [0, 3, 4.2, 7], [1.16, .94, .46, 1])[..., None]
                run = np.exp(-((xx - at - (13 if at < 200 else -13)) / 3) ** 2) * np.clip((yy - row) / 5, 0, 1)
                a *= (1 - .22 * run)[..., None] ** [.6, 1, 1.25]

        out[f"beam{i}"] = a

    a = rusted((368, 240), (100, 60, 1100, 1690), (186, 191, 197), .055, 21)
    y, x = np.mgrid[:368, :240] + .5
    a = shaped(a, [0, 2, 5, 11, 26], [.42, 1.12, 1.14, .92, 1], 12, .6)

    for cx in (20, 220):
        for cy in (20, 129, 239, 348):
            r = np.hypot(x - cx, y - cy)
            a *= np.interp(r, [0, 3.6, 5, 10], [1.2, 1, .42, 1])[..., None]
            run = np.exp(-((x - cx) / 3.4) ** 2) * np.exp(-np.maximum(y - cy, 0) / 44) * (y > cy)
            a *= (1 - .3 * run)[..., None] ** [.62, 1, 1.25]

    out["plate"] = a
    sheet = rusted((240, 496), (0, 200, 2000, 968), (170, 177, 184), .045, 31, .07)
    ribs = fit(scan("corrugated_iron", 1.7, .85)[300:300 + 960, 0:2048], 496, 240) @ LUMA
    ribs = np.tile(fit(ribs, 248, 240), (1, 2))
    ribs = ribs / ribs.mean()
    base = noise((240, 496), (1, 170), 6)
    out["tin"] = sheet * (np.clip(ribs, .3, 1.7) ** 1.15 * (1 - .07 * np.clip(base, 0, 1)))[..., None]

    return out


def frost(name, box, shape, gain, tone, lump, seed):
    h, w = shape
    x, y, bw, bh = box
    a = fit(scan(name, gain, .55)[y:y + bh, x:x + bw], w, h) @ LUMA
    a = a / blur(a, 46) - 1
    big = fit(scan("Snow006", 1.6, .4)[0:1024, 0:2048], w, h) @ LUMA
    big = big / blur(big, 90) - 1
    level = lump * a / a.std() + .28 * lump * big / big.std()
    level += .020 * np.random.default_rng(seed).normal(0, 1, shape)
    level = np.where(level > 0, np.tanh(level * 9) / 9, np.tanh(level * 6) / 6)
    value = np.asarray(tone, float) * (1 + level)[..., None]
    cold = np.clip(-level * 3.2, 0, 1)[..., None]
    value *= 1 - cold * [.13, .05, -.03]
    spark = np.random.default_rng(seed + 1).random(shape) > .9955

    return np.where(spark[..., None], np.minimum(value * 1.12, 255), value)


def winter():
    snow = frost("Snow010A", (0, 0, 2048, 1002), (368, 752), 1.9, (240, 239, 240), .036, 4)
    chunk = frost("Snow010A", (300, 1000, 900, 690), (176, 240), 1.8, (236, 236, 239), .034, 14)
    chunk = shaped(chunk, [0, 4, 9, 18, 36], [.68, .86, 1.04, 1.02, 1], 18, 4)
    y, x = np.mgrid[:176, :240] + .5
    cut = np.abs((y + .1 * x + 4 * noise((176, 240), (5, 7), 3)) % 58 - 29)
    chunk *= np.interp(cut, [0, 2, 5], [.9, 1.02, 1])[..., None]
    ice = fit(scan("Ice003", 1.3, .4)[300:1448, 200:1764], 240, 176)
    ice = grade(crisp(ice, .8, .5), (118, 164, 178), keep=.25, spread=.26)

    return {"snow": snow, "lip": snow[-80:], "firn": np.clip(chunk, 0, 250), "ice": ice}


def lip(snow, rock):
    h, w = snow.shape[:2]
    y = np.arange(h)[:, None] + .5
    edge = 40 + 8 * noise((1, w), (1, 9), 71) + 4 * noise((1, w), (1, 31), 72) + 1.5 * noise((1, w), (1, 110), 73)
    under = y - edge
    rolled = np.interp(-under, [0, 3, 8, 16], [.66, .86, 1.03, 1])[..., None] ** [1.15, 1.05, .9]
    shade = np.interp(under, [0, 3, 9, 20], [.34, .42, .74, 1])[..., None]
    cover = np.clip(.5 - under / 1.6, 0, 1)[..., None]

    return snow * rolled * cover + rock * shade * (1 - cover)


def window_glass(shape, seed, bars):
    h, w = shape
    y, x = (np.mgrid[:h, :w] + .5) / np.array([h, w])[:, None, None]
    ridge = .47 + .13 * noise((1, w), (1, 5), seed)[0] + .05 * noise((1, w), (1, 17), seed + 1)[0] + .02 * noise((1, w), (1, 60), seed + 2)[0]
    ripple = .006 * noise(shape, (9, 13), seed + 3)
    t = y + ripple - ridge[None]
    sky = np.array([98, 130, 180.]) + np.array([84, 84, 62.]) * (np.clip(y / .5, 0, 1) ** 1.4)[..., None]
    fold = np.modf(np.abs(x * 5.2 + t * 2.4 + .35 * noise(shape, (7, 9), seed + 4)))[0]
    crag = np.clip((np.abs(fold - .5) * 2.6 - .55 + .7 * noise(shape, (70, 90), seed + 5)) * 1.8, 0, 1)[..., None]
    slope = np.array([176, 194, 226.]) * (1 - crag) + np.array([62, 74, 98.]) * crag
    snow = slope * (1 - .72 * np.clip(t / .34, 0, 1))[..., None]
    m = np.clip(t * h / 1.6 + .5, 0, 1)[..., None]
    pane = sky * (1 - m) + snow * m
    rng = np.random.default_rng(seed + 6)
    pines = np.zeros(shape, bool)

    for at in np.sort(rng.uniform(-.02, 1.02, 15 if bars else 7)):
        tip = rng.uniform(.5, .74)
        wide = rng.uniform(.045, .075)
        fall = y - tip
        tier = np.modf(np.maximum(fall, 0) * rng.uniform(17, 24))[0]
        pines |= (fall > 0) & (np.abs(x - at) < wide * np.clip(fall / .34, 0, 1) * (.5 + .6 * tier) + .002)

    pines |= y > .9 + .03 * noise((1, w), (1, 24), seed + 7)[0][None]
    pane = np.where(pines[..., None], np.array([13, 18, 20.]) * (1 + .3 * noise(shape, (60, 90), seed + 8))[..., None], pane)
    streak = np.exp(-(((x * 1.3 + y - .62) / .07) ** 2)) + .6 * np.exp(-(((x * 1.3 + y - .84) / .025) ** 2))
    pane = pane + (streak * 20)[..., None] * [.8, .95, 1.15]
    dust = np.clip(1 - np.minimum.reduce((x * w, (1 - x) * w, (1 - y) * h * .6)) / 16, 0, 1) ** 2
    pane += (dust * (16 + 10 * noise(shape, (40, 60), seed + 8)))[..., None]

    if not bars:
        scratch = np.clip(noise(shape, (3, 90), seed + 9) - .72, 0, 1) + np.clip(noise(shape, (70, 5), seed + 10) - .8, 0, 1)

        return pane + (scratch * 60)[..., None]

    timber = plank(BRN, 5, 26)
    timber = grade(crisp(timber, .7, .5), (158, 108, 64), spread=.24)
    stiles = np.concatenate([timber, timber[:, ::-1]], axis=1)[:, :w].copy()
    posts = np.concatenate([timber, timber[:, ::-1]], axis=1)[:, 300:300 + h].transpose(1, 0, 2).copy()
    profile = np.interp(np.arange(26) + .5, [0, 1.5, 4, 8, 13, 19, 23, 26], [.4, .8, 1.36, 1.12, 1, .82, .5, .28])
    cy, cx = int(.46 * h) - 13, w // 2 - 13
    shade = lambda d: 1 - .55 * np.exp(-np.maximum(d, 0) / 5)
    pane *= np.where(y > .46, shade((y - .46) * h - 13), 1)[..., None]
    pane *= np.where((x - .5) > 0, shade((x - .5) * w - 13), 1 - .3 * np.exp(-np.maximum((.5 - x) * w - 13, 0) / 3))[..., None]
    border = np.minimum.reduce((x * w, (1 - x) * w * 1.6, y * h * .7, (1 - y) * h * 1.6))
    pane *= np.interp(border, [0, 3, 10, 22], [.42, .55, .84, 1])[..., None]
    pane[cy:cy + 26] = stiles * profile[:, None, None]
    pane[:, cx:cx + 26] = posts * profile[None, :, None]
    corner = np.clip(1 - np.hypot(np.minimum(x, 1 - x) * w / 70, (1 - y) * h / 15), 0, 1)
    white = np.clip((corner + .06 * noise(shape, (50, 60), 4)) * 7 - .6, 0, 1)[..., None]

    return pane * (1 - white) + np.array([214, 222, 232.]) * white


def coated():
    a = rusted((240, 496), (300, 300, 1500, 726), (214, 214, 214), .035, 2, .035)
    chip = fit(scan("rusty_metal_04", 1., .5)[500:1500, 0:2000], 496, 240)
    red = (chip[..., 0] - chip[..., 2]) / np.maximum(chip.max(-1), 8)
    order = np.argsort(np.argsort(red, axis=None)).reshape(red.shape) / red.size
    y, x = np.mgrid[:240, :496] + .5
    edge = np.minimum.reduce((x, 496 - x, y, 240 - y))
    mask = np.clip((order - .985 + .30 * np.exp(-edge / 7)) / .03, 0, 1)
    rim = np.clip(blur(mask, 1.3) - mask, 0, 1)
    a = a * (1 + .14 * rim)[..., None]
    a = a * (1 - mask[..., None]) + np.array([92, 76, 68.]) * (1 + .25 * noise((240, 496), (60, 120), 7))[..., None] * mask[..., None]
    a *= np.interp(edge, [0, 2, 5, 12], [.66, 1.05, 1.03, 1])[..., None]
    grime = np.clip(noise((240, 496), (2, 120), 6), 0, 1) * np.interp(y, [0, 240], [.03, .12])

    return a * (1 - grime)[..., None] ** [.85, 1, 1.1]


def drum_side():
    h, w = 240, 496
    a = scan("green_metal_rust", 1.2, .5)
    a = fit(a[200:200 + 990, 0:2048], w, h)
    a = grade(crisp(a, .8, .5), (62, 104, 82), keep=.5, spread=.16)
    chips = rusted((h, w), (200, 700, 1700, 822), (0, 0, 0), .05, 5)
    rust = (chips.sum(-1) > 30)[..., None]
    a = np.where(rust, chips * .9, a)
    x = np.arange(w) + .5
    band = np.ones(w)

    for at in (18, 166, 330, 478):
        band *= np.interp(x - at, [-9, -6, -3, 0, 3, 6, 9], [1, .7, 1.3, 1.36, 1.02, .55, 1])

    a *= band[None, :, None]
    label = Image.new("RGB", (96, 56), (196, 192, 178))
    ink = ImageDraw.Draw(label)
    ink.rectangle((0, 0, 95, 13), fill=(196, 108, 40))
    ink.rectangle((0, 0, 95, 55), outline=(58, 56, 52), width=2)

    for k, wide in enumerate((70, 58, 64, 40)):
        ink.rectangle((10, 20 + 8 * k, 10 + wide, 22 + 8 * k), fill=(62, 60, 58))

    for cx, cy in ((6, 7), (89, 7), (6, 49), (89, 49)):
        ink.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(70, 70, 68))

    tag = np.asarray(label, float) * (1 + .07 * noise((56, 96), (14, 24), 3))[..., None]
    a[92:148, 200:296] = tag * np.interp(noise((56, 96), (20, 34), 9), [-1, .62, .75], [1, 1, .6])[..., None]
    a[88:92, 198:298] *= .7
    a[148:153, 198:298] *= .6

    for k in range(14):
        a[56 + 9 * k:58 + 9 * k, 60:60 + (36 if k % 4 == 0 else 20)] = [186, 184, 170]

    return a


def shutters():
    h, w = 368, 240
    wood = fit(scan("wood_peeling_paint_weathered", 1., .5)[0:1800, 0:1174], w, h)
    blue = wood[..., 2] / np.maximum(wood[..., 0], 4)
    bare = np.clip((np.percentile(blue, 9) - blue) / .12 + .5, 0, 1)[..., None]
    fine = wood @ LUMA
    fine = fine / blur(fine, 10)
    paint = np.array([128, 162, 140.]) * (np.clip(fine, .6, 1.4) ** .55)[..., None]
    a = paint * (1 - bare) + np.array([122, 106, 90.]) * np.clip(fine, .5, 1.5)[..., None] * bare
    y, x = np.mgrid[:h, :w] + .5
    inside = (x > 32) & (x < w - 32) & (y > 30) & (y < h - 34)
    t = ((y - 30) % 38) / 38
    a *= np.where(inside, np.interp(t, [0, .06, .14, .3, .72, .9, 1], [.3, .55, 1.16, 1.08, .92, .62, .3]), 1)[..., None]
    side = np.interp(np.minimum(x - 32, w - 32 - x), [0, 3, 9], [.5, .8, 1])
    a *= np.where(inside, side, 1)[..., None]
    lip = np.maximum.reduce((32 - x, x - w + 32, 30 - y, y - h + 34))
    a *= np.where(inside, 1, np.interp(lip, [0, 2, 5], [.62, 1.12, 1]))[..., None]
    edge = np.minimum.reduce((x, w - x, y, h - y))

    return a * np.interp(edge, [0, 2, 5], [.5, 1.08, 1])[..., None]


def render_wall(shape, box, tone, seed):
    h, w = shape
    x, y, bw, bh = box
    rough = fit(scan("rock_08", 1.4, .4)[y:y + bh, x:x + bw], w, h) @ LUMA
    rough = rough / blur(rough, 16) - 1
    worn = np.clip(noise(shape, (7, 16), seed) + .55 * noise(shape, (20, 44), seed + 1) - .86, 0, 1) * 4
    worn = np.clip(worn, 0, 1)
    rim = np.clip(blur(worn, 1.4) - worn, 0, 1)
    a = np.asarray(tone, float) * (1 + .045 * rough / rough.std() + .035 * noise(shape, (5, 12), seed + 2))[..., None]
    a *= (1 - .30 * rim)[..., None]
    base = np.array([146, 136, 122.]) * (1 + .11 * rough / rough.std())[..., None]
    drip = np.clip(noise(shape, (2, 90), seed + 3) - .2, 0, 1) * .10

    return (a * (1 - .8 * worn[..., None]) + base * .8 * worn[..., None]) * (1 - drip)[..., None]


def plaster(old):
    lime = render_wall((176, 496), (0, 300, 2048, 727), (248, 224, 202), 41)
    front = render_wall((176, 496), (0, 1100, 2048, 727), (248, 224, 202), 57)
    x, y, w, h = RECT["front"]
    shade = blur(fit(old[y + 4:y + h - 4, x + 4:x + w - 4], 496, 176) @ LUMA, 5)
    shade = np.clip(shade / np.percentile(shade, 78), .88, 1)

    return {"lime": lime, "front": front * shade[..., None]}


def cloth():
    weave = fit(np.tile(scan("hessian_230", 1.2, .6)[:1024, :1024], (1, 2, 1)), 240, 112) @ LUMA
    weave = weave / weave.mean() - 1
    y, x = np.mgrid[:112, :240] + .5
    fold = .05 * np.sin(x * .06 + 1.4 * np.sin(y * .045)) + .05 * noise((112, 240), (4, 7), 8)

    return (212 * (1 + .55 * weave + fold))[..., None] * [1, .995, .97]


def branches(old):
    x, y, w, h = RECT["bough"]
    a = fit(old[y + 4:y + h - 4, x + 4:x + w - 4], 240, 112)

    return crisp(a, 1.4, 1.1)


def compose(maps, old):
    global MAPS
    MAPS = Path(maps)
    old = np.asarray(old, float)
    tiles = {**boards(), **slats(), **panels(), **stone(), **timber_ends(), **steel(), **winter(), **plaster(old)}
    tiles.update(glass=window_glass((368, 496), 12, True), liftglass=window_glass((176, 240), 31, False), paint=coated(),
                 tank=drum_side(), shutter=shutters(), canvas=cloth(), bough=branches(old))
    tiles["lip"] = lip(tiles["lip"], tiles["rock"][120:200, 60:812])
    sheet = np.zeros((SIZE, SIZE, 3), np.uint8)
    now = {}

    for name, (x, y, w, h) in RECT.items():
        pad = 0 if GUTTER[name] < 4 else 8
        tile = np.clip(tiles[name], 0, 255)
        want = (2 * w - 2 * pad, 2 * h - 2 * pad)

        if tile.shape[1::-1] != want:
            tile = np.clip(fit(tile, *want), 0, 255)

        now[name] = tile.mean((0, 1))
        sheet[2 * y:2 * y + 2 * h, 2 * x:2 * x + 2 * w] = np.pad(np.uint8(tile + .5), ((pad, pad), (pad, pad), (0, 0)), mode="edge")

    return Image.fromarray(sheet), now
