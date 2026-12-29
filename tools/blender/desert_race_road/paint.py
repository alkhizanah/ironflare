import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from sandstone import sandstone, spectrum

HERE = Path(__file__).resolve().parent
SS = 4
BRUSH = 512
CELLS = {
    "sage_a": (0, 0, 256, 128),
    "sage_b": (256, 0, 256, 128),
    "sage_c": (0, 128, 256, 128),
    "straw": (256, 128, 256, 128),
    "crown_a": (0, 256, 256, 256),
    "crown_b": (256, 256, 256, 256),
}
SAGE = [(46, 48, 36), (72, 84, 69), (110, 124, 100), (151, 160, 135), (193, 195, 167)]
SAGE_WARM = [(68, 60, 43), (93, 94, 63), (130, 131, 91), (167, 166, 119), (201, 191, 150)]
STRAW = [(104, 86, 56), (142, 120, 80), (172, 150, 106), (196, 176, 132)]
CROWN = [(38, 42, 28), (58, 63, 42), (82, 86, 58), (108, 109, 74), (134, 132, 94)]
TWIG = (86, 72, 58)


def pick(palette, light, rng):
    k = np.clip(light * (len(palette) - 1) + rng.normal(0, 0.45), 0, len(palette) - 1)
    a = int(k)
    b = min(a + 1, len(palette) - 1)
    f = k - a
    j = rng.uniform(0.93, 1.07)

    return tuple(int(min(255, (palette[a][c] * (1 - f) + palette[b][c] * f) * j)) for c in range(3)) + (255,)


def shrub(size, palette, seed, density=1.0):
    """Sage clump: stems fan out of one root and carry upright leaf blades."""
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    ground = h - 2 * SS
    boughs = []

    for k in range(int(118 * density)):
        turn = rng.normal(0.49, 0.54) if seed == 21 else rng.normal(0, 0.80)
        turn = float(np.clip(turn, -1.42, 1.42))
        reach = h * rng.uniform(0.52, 0.93) * (1 - 0.10 * abs(turn))
        boughs.append((rng.random(), turn, reach, w / 2 + rng.normal(0, 0.085) * w))

    boughs.sort()

    for depth, turn, reach, root in boughs:
        bend = rng.uniform(-0.22, 0.10) * turn
        line = []

        for s in range(9):
            q = s / 8
            a = turn + bend * q * 2
            line.append((root + math.sin(a) * reach * q * 1.30, ground - math.cos(a) * reach * q))

        for s in range(8):
            draw.line(line[s : s + 2], fill=tuple(int(c * (0.55 + 0.3 * depth)) for c in TWIG) + (255,), width=max(2, int((1.7 - 0.13 * s) * SS)))

        for s in range(int(rng.uniform(30, 46))):
            q = rng.uniform(0.45 if seed == 21 else 0.07, 1.0) ** 0.75
            at = q * 8
            i = min(int(at), 7)
            f = at - i
            x = line[i][0] * (1 - f) + line[i + 1][0] * f + rng.normal(0, 1.7) * SS
            y = line[i][1] * (1 - f) + line[i + 1][1] * f + rng.normal(0, 1.4) * SS
            lean = turn * 0.72 + rng.normal(0, 0.46)
            n = rng.uniform(5.5, 11.5) * SS * (1.05 - 0.35 * q)
            dx, dy = math.sin(lean), -math.cos(lean)
            r = rng.uniform(0.62, 1.10) * SS
            light = 0.10 + 0.40 * q**1.5 + 0.30 * depth + 0.16 * (ground - y) / h - 0.10 * turn
            base = pick(palette, min(1, max(0, light - 0.10)), rng)
            tip = pick(palette, min(1, max(0, light + 0.12)), rng)
            mx, my = x + dx * n * 0.55, y + dy * n * 0.55
            draw.polygon([(x, y), (mx - dy * r, my + dx * r), (mx + dy * r, my - dx * r)], fill=base)
            draw.polygon([(mx - dy * r, my + dx * r), (x + dx * n, y + dy * n), (mx + dy * r, my - dx * r)], fill=tip)

    if seed == 21:
        # Old grey snag in front of the windward gap.
        stem = [(w * x, h * y) for x, y in ((.47, 1), (.435, .79), (.425, .62), (.33, .44), (.32, .35))]
        for j in range(4):
            draw.line(stem[j:j+2], fill=(150, 121, 79, 255), width=(5 - j) * SS)
        draw.line([stem[2], (.41 * w, .36 * h), (.43 * w, .28 * h)], fill=(122, 106, 82, 255), width=6)
    return im


def straw(size, seed):
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    ground = h - 2 * SS

    for k in range(310):
        depth = k / 310
        root = rng.choice([-0.30, -0.14, -0.04, 0.16, 0.28]) + rng.normal(0, 0.045)
        lean = np.clip(rng.normal(root * 1.85, 0.36), -1.2, 1.2)
        n = rng.uniform(0.30, 0.95) * h * (1 - 1.09 * abs(root + 0.05)) * (1 - 0.18 * abs(lean))
        x = w / 2 + root * w
        points = []

        curl = (abs(root) * 1.75 + 0.05) * rng.uniform(0.69, 1.41)
        for s in range(6):
            q = s / 5
            run = n * q * math.sin(lean) * (0.43 + 0.76 * q)
            rise = n * q * (1 - 0.17 * abs(lean) - curl * q ** 2)
            points.append((x + run, ground - max(0, rise)))

        for s in range(5):
            draw.line(points[s : s + 2], fill=pick(STRAW, 0.1 + 0.45 * s / 5 + 0.45 * depth, rng), width=max(1, int((2.0 - 0.22 * s) * SS * 0.62)))

    return im


def crown(size, seed):
    w, h = size[0] * SS, size[1] * SS
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    puffs = []

    for _ in range(15):
        a = rng.uniform(0, math.tau)
        r = math.sqrt(rng.random()) * 0.30
        puffs.append((0.5 + math.cos(a) * r * 1.12, 0.5 + math.sin(a) * r * 0.92, rng.uniform(0.067, 0.145)))

    for x, y, r in puffs:
        for _ in range(3):
            a = rng.uniform(0, math.tau)
            draw.line([(w / 2, h * 0.62), ((x + math.cos(a) * r * 0.6) * w, (y + math.sin(a) * r * 0.6) * h)], fill=(64, 52, 40, 255), width=int(rng.uniform(1.2, 2.6) * SS))

    puffs.sort(key=lambda p: -p[1])

    for x, y, r in puffs:
        for _ in range(470):
            a = rng.uniform(0, math.tau)
            d = math.sqrt(rng.random())
            px = (x + math.cos(a) * d * r * 1.15) * w
            py = (y + math.sin(a) * d * r * 0.85) * h
            lit = 0.46 - 0.40 * math.sin(a) * d - 0.12 * math.cos(a) * d + 0.32 * (0.5 - y)
            size_leaf = rng.uniform(1.5, 3.1) * SS
            b = rng.uniform(0, math.pi)
            c, s = math.cos(b) * size_leaf, math.sin(b) * size_leaf
            draw.polygon([(px - c, py - s), (px + s * 0.42, py - c * 0.42), (px + c, py + s), (px - s * 0.42, py + c * 0.42)], fill=pick(CROWN, min(1, max(0, lit)), rng))

    return im


def spread(rgba):
    a = rgba[..., 3:4].astype(np.float32) / 255
    rgb = rgba[..., :3].astype(np.float32)
    colour, weight = rgb * a, a.copy()
    out = rgb.copy()
    known = a[..., 0] > 0.02

    for _ in range(9):
        for axis in (0, 1):
            colour = colour + np.roll(colour, 1, axis) + np.roll(colour, -1, axis)
            weight = weight + np.roll(weight, 1, axis) + np.roll(weight, -1, axis)

        fill = (~known) & (weight[..., 0] > 1e-4)
        out[fill] = (colour / np.maximum(weight, 1e-6))[fill]
        known |= fill
        peak = max(1.0, float(weight.max()))
        colour, weight = colour / peak, weight / peak

    done = rgba.copy()
    done[..., :3] = np.clip(out, 0, 255)

    return done


def brush_atlas():
    jobs = {
        "sage_a": lambda s: shrub(s, SAGE, 3),
        "sage_b": lambda s: shrub(s, SAGE_WARM, 8),
        "sage_c": lambda s: shrub(s, SAGE, 21, 0.35),
        "straw": lambda s: straw(s, 5),
        "crown_a": lambda s: crown(s, 12),
        "crown_b": lambda s: crown(s, 31),
    }
    sheet = np.zeros((BRUSH, BRUSH, 4), np.uint8)

    for name, job in jobs.items():
        x, y, w, h = CELLS[name]
        big = np.asarray(job((w, h))).astype(np.float32)
        a = big[..., 3:4] / 255
        pre = np.concatenate([big[..., :3] * a, a], -1).reshape(h, SS, w, SS, 4).mean((1, 3))
        rgb = pre[..., :3] / np.maximum(pre[..., 3:4], 1e-6)
        alpha = np.clip((pre[..., 3:4] - 0.5) * 1.7 + 0.55, 0, 1) * 255
        sheet[y : y + h, x : x + w] = np.clip(np.concatenate([rgb, alpha], -1), 0, 255).astype(np.uint8)

    # This hidden gutter sits beyond the reach of the leaves. Clamp both
    # crown UVs to the interior so it cannot appear beside a cluster.
    # A coarse, uninterrupted strip of fluted bark. The full height of
    # the gutter allows fibres to follow the fork instead of a flat sample.
    rng = np.random.default_rng(172)
    y, x = np.mgrid[:224, :24]
    grain = np.cos(x * 1.82 + .84 * np.sin(y * .075 + x * .73))
    tone = 1 + .21 * grain + .11 * np.sin(x * .72 + y * .026) + rng.normal(0, .09, x.shape)
    sheet[272:496, 244:268, :3] = np.clip(tone[..., None] * [96, 83, 71], 0, 255)
    sheet[272:496, 244:268, 3] = 255
    return Image.fromarray(spread(sheet), "RGBA")


def cliff(size=(1024, 512)):
    """Mesa wall over a talus fan. The strata stay level and the joints fall."""
    w, h = size
    shape = (h, w)
    v = np.linspace(1, 0, h)[:, None] * np.ones((1, w))
    noise = lambda seed, low, high, stretch=1.0, slope=1.6: spectrum(seed, low, high, stretch, slope, shape)
    sheet = np.asarray(Image.fromarray(sandstone(83, False)).resize((w, h), Image.LANCZOS), np.float32) / 205
    grit = sheet.mean(-1)
    sway = noise(40, 1, 9, 0.5)
    chips = noise(41, 14, 160)
    beds = v + sway * 0.012 + noise(43, 4, 40, 0.6) * 0.006 + chips * 0.0016
    edges = np.array([0.0, 0.36, 0.43, 0.445, 0.53, 0.545, 0.60, 0.61, 0.70, 0.715, 0.735, 0.745, 0.84, 0.85, 0.885, 0.895, 1.0])
    value = np.array([0.84, 0.86, 0.92, 0.70, 1.00, 0.62, 0.90, 1.14, 1.08, 0.66, 0.78, 1.20, 1.10, 0.62, 0.80, 1.24, 1.16])
    rust = np.array([0.4, 0.6, 0.62, 1.0, 0.50, 1.0, 0.92, 0.16, 0.22, 1.0, 0.95, 0.05, 0.18, 0.95, 0.80, 0.0, 0.08])
    # Some beds pinch out entirely. Keep the light cap discontinuous so
    # the long-distance mips still read as rock instead of bright stripes.
    intact = np.clip(0.56 + 0.26 * noise(48, 2, 14, 0.72), 0.16, 1)
    band = 1 + (np.interp(beds, edges, value) - 1) * intact
    warm = np.interp(beds, edges, rust)
    ledges = edges[[2, 4, 6, 8, 10, 12, 14]]
    under = np.zeros(shape)

    for k, ledge in enumerate(ledges):
        drop = (ledge + 0.004 - beds) * h
        reach = 5 + 4 * (k % 3)
        under = np.maximum(under, np.where(drop > 0, np.exp(-drop / reach), 0) * np.clip(0.8 + 0.35 * noise(60 + k, 2, 30, 0.1), 0.25, 1))

    laminae = np.sin(beds * 2 * np.pi * 34 + chips * 0.7)
    lines = np.exp(-(((laminae - 1) / 0.12) ** 2)) * np.clip(0.5 + 0.4 * noise(70, 2, 40, 0.4), 0, 1)
    x = (np.arange(w)[None] + 0.5) / w + 0.004 * noise(94, 1, 12) + 0.0011 * chips

    def pillars(seed, count, bevel):
        rng = np.random.default_rng(seed)
        cuts = np.sort((np.arange(count) + rng.uniform(-0.42, 0.42, count)) / count)
        after = np.searchsorted(cuts, x % 1) % count
        ahead = (cuts[after] - x) % 1 * w
        behind = (x - cuts[after - 1]) % 1 * w
        tone = rng.uniform(-1, 1, count)[after]
        lit = np.exp(-behind / bevel) - 1.15 * np.exp(-ahead / bevel)

        return np.exp(-((np.minimum(ahead, behind) / 1.1) ** 2)), tone, lit

    big, big_tone, big_lit = pillars(91, 21, 9)
    small, small_tone, small_lit = pillars(92, 74, 3.5)
    broken = np.clip(0.55 + 0.45 * noise(93, 2, 24), 0, 1)
    shade = (1 + 0.075 * big_tone + 0.05 * small_tone * broken + 0.19 * big_lit + 0.10 * small_lit * broken)
    shade *= (1 - 0.52 * big * np.clip(broken + 0.35, 0, 1)) * (1 - 0.36 * small * broken) * (1 - 0.44 * under) * (1 - 0.22 * lines)
    pale, iron = np.array([188, 123, 91.0]), np.array([152, 80, 59.0])
    stone = (pale + (iron - pale) * np.clip(warm * 0.88 + 0.12 * noise(44, 1, 12, 0.7), 0, 1)[..., None]) * (band * shade * (0.45 + 0.55 * grit))[..., None]
    gully = noise(131, 1.4, 11, 0.16, 1.6)
    fan = np.clip(1 + (np.roll(gully, -3, 1) - np.roll(gully, 3, 1)) * 0.11 - np.clip(-gully - 0.8, 0, 1) * 0.08, 0.75, 1.2)
    rubble = noise(132, 60, 300, 1.0, 0.3)
    stones = np.clip(rubble - 1.25, 0, 1) - np.roll(np.clip(rubble - 1.25, 0, 1), -2, 0) * 0.9
    weathering = 0.06 * noise(139, 3, 45) + 0.055 * chips
    dust = np.array([169, 109, 83.0]) * (fan * (1 + stones * 0.43 + weathering) * (1.08 - 0.20 * np.clip(v / 0.42, 0, 1)))[..., None]
    slope = np.clip((0.40 + gully * 0.030 + chips * 0.006 - v) / 0.018, 0, 1)[..., None]
    rgb = stone * (1 - slope) + dust * slope
    scrub = np.clip((noise(303, 40, 170, 1.0, 0.8) - 1.75) / 0.3, 0, 1)[..., None] * slope * np.clip(1.1 - v / 0.34, 0, 1)[..., None]
    rgb = rgb * (1 - scrub * 0.6) + np.array([104, 101, 78]) * scrub * 0.6

    return Image.fromarray(np.uint8(np.clip(rgb, 0, 255)), "RGB")


if __name__ == "__main__":
    import sys

    brush_atlas().save(sys.argv[1] + "/brush.png")
    cliff().save(sys.argv[1] + "/cliff.png")
