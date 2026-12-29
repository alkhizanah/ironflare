"""Painted geranium and bougainvillea cells for the island climber sheet.

python3 tools/blender/islandkit/bloom_cells.py SHEET_PNG OUTPUT_FOLDER [--vines-only]

Use --vines-only to preserve every texel outside the two bougainvillea sprays.

Repaints the bloom_a, bloom_b, geranium and umbel cells of islands_climbers.png and keeps
every other cell as it is. Writes the sheet, its ETC2 copy and prints the etcgen entry.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(Path.home() / ".cache/battle/pylib"))
import climber_atlas

FINE = 8
LEAF = 64
PARTS = {
    "ball": (384, 128, 128, 128),
    "posy": (256, 128, 64, 64),
    "leaf_a": (320, 128, 64, 64),
    "leaf_b": (256, 192, 64, 64),
    "leaf_c": (320, 192, 64, 64),
    "bloom_a": (256, 0, 128, 128),
    "bloom_b": (384, 0, 128, 128),
}
VIEWS = {"ball": (7, 7, 114, 114), "posy": (1, 1, 62, 62), "leaf_a": (1, 1, 62, 62), "leaf_b": (1, 1, 62, 62), "leaf_c": (1, 1, 62, 62), "bloom_a": (1, 1, 126, 126), "bloom_b": (1, 1, 126, 126)}
SCARLET = (226, 34, 30), (208, 22, 26), (238, 54, 40), (196, 18, 30)
MAGENTA = (201, 12, 83), (233, 20, 109), (187, 7, 71), (242, 48, 130)


def unit(v):
    v = np.asarray(v, float)

    return v / max(np.linalg.norm(v), 1e-9)


def frame(normal, roll):
    side = unit(np.cross(normal, [0.13, 0.9, 0.31]))
    up = np.cross(normal, side)

    return np.cos(roll) * side + np.sin(roll) * up, np.cos(roll) * up - np.sin(roll) * side


class Page:
    def __init__(self, wide, tall, seed):
        self.size = wide, tall
        self.art = Image.new("RGBA", (wide * FINE, tall * FINE))
        self.rng = np.random.default_rng(seed)

    def lay(self, layer, shadow, spread=1.6, drop=1.4):
        box = layer.getbbox()
        if box is None:
            return
        pad = int(FINE * (spread * 3 + drop + 2))
        box = max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, self.art.width), min(box[3] + pad, self.art.height)
        part, base = layer.crop(box), np.asarray(self.art.crop(box), float).copy()
        cast = part.getchannel("A").filter(ImageFilter.GaussianBlur(FINE * spread))
        cast = np.roll(np.asarray(cast, float) / 255, int(FINE * drop), 0)
        base[..., :3] *= 1 - shadow * cast[..., None]
        base = Image.fromarray(np.uint8(base), "RGBA")
        base.alpha_composite(part)
        self.art.paste(base, box[:2])

    def layer(self):
        return Image.new("RGBA", self.art.size)

    def done(self):
        small = np.array(self.art.convert("RGBa").resize(self.size, Image.Resampling.LANCZOS).convert("RGBA"))
        small[:2], small[-2:], small[:, :2], small[:, -2:] = 0, 0, 0, 0

        return small


def fill(draw, points, colour):
    draw.polygon([tuple(p) for p in points], tuple(int(c) for c in np.clip(colour, 0, 255)) + (255,))


def petal(kind, count=26):
    t = np.linspace(0, 1, count)
    if kind == "round":
        half = 0.46 * np.sin(np.pi * t**1.35) ** 0.62
        tip = 1 - 0.05 * np.exp(-(((t - 1) / 0.05) ** 2))
    else:
        half = 0.31 * np.sin(np.pi * t**0.82) ** 1.12
        tip = np.ones(count)

    return np.concatenate((np.stack((t * tip, half), 1), np.stack((t * tip, -half), 1)[::-1]))


def blossom(page, at, normal, size, tone, light, kind, shadow=0.5):
    rng = page.rng
    layer = page.layer()
    draw = ImageDraw.Draw(layer)
    normal = unit(normal)
    right, ahead = frame(normal, rng.uniform(0, 6.28))
    count = 5
    shape = petal(kind)
    order = rng.permutation(count)
    cup = 0.22 if kind == "round" else 0.40

    def spot(u, v, turn, wave=0.0):
        a, b = u * np.cos(turn) - v * np.sin(turn), u * np.sin(turn) + v * np.cos(turn)
        lift = cup * u * u + wave - 0.35 * v * v
        flat = right * a + ahead * b + normal * lift

        return at + flat[:2] * [1, -1] * size

    for k in order:
        turn = 2 * np.pi * k / count + rng.uniform(-0.10, 0.10)
        long = rng.uniform(0.92, 1.06)
        way = right * np.cos(turn) + ahead * np.sin(turn)
        lit = light * (1 + 0.20 * way[1] * (1 if kind == "round" else 1.3)) * rng.uniform(*((0.94, 1.06) if kind == "round" else (0.80, 1.12)))
        base = np.array(tone, float) * lit
        rim = np.array([spot(u * long * 1.05, v * 1.07, turn) for u, v in shape])
        fill(draw, rim, base * 0.60)
        for step in np.linspace(0, 1, 7):
            s = 1 - 0.52 * step
            middle = 0.64
            ring = np.array([spot((middle + (u - middle) * s) * long, v * s, turn) for u, v in shape])
            glow = (0.90 + 0.22 * step) if kind == "round" else (0.86 + 0.26 * step)
            fill(draw, ring, base * glow + np.array([10, 12 if kind == "round" else 3, 10]) * step * lit)
        if kind == "point":
            half = len(shape) // 2
            side = shape[:half] if (right * np.cos(turn + 1.57) + ahead * np.sin(turn + 1.57))[1] < 0 else shape[half:]
            fill(draw, [spot(u * long, v * 0.96, turn) for u, v in side] + [spot(u * long, 0, turn) for u in (0.98, 0.5, 0.05)], base * 0.74)
            tipped = [spot(0.55 * long, 0, turn), spot(0.72 * long, 0.10, turn), spot(0.97 * long, 0, turn), spot(0.72 * long, 0.02, turn)]
            fill(draw, tipped, base * 1.12 + [12, 26, 22])
        for v in (-0.17, 0.0, 0.17) if kind == "round" else (-0.12, 0.0, 0.12):
            line = [tuple(spot(u * long, v * np.sin(np.pi * u) * 1.2, turn)) for u in np.linspace(0.12, 0.84, 6)]
            draw.line(line, tuple(int(c) for c in np.clip(base * (0.80 if kind == "round" else 1.22), 0, 255)) + (255,), width=max(1, int(size * 0.022)))
    if kind == "round":
        eye, pale = 0.115 * size, np.array([255, 206, 190]) * min(light, 1.0)
        c = spot(0.02, 0, 0)
        flat = 0.45 + 0.55 * abs(normal[2])
        draw.ellipse((c[0] - eye * 1.6, c[1] - eye * 1.6 * flat, c[0] + eye * 1.6, c[1] + eye * 1.6 * flat), fill=tuple(int(x) for x in np.clip(np.array(tone) * light * 0.62, 0, 255)) + (255,))
        draw.ellipse((c[0] - eye, c[1] - eye * flat, c[0] + eye, c[1] + eye * flat), fill=tuple(int(x) for x in np.clip(pale, 0, 255)) + (255,))
    else:
        for _ in range(3):
            c = spot(0.13, 0, rng.uniform(0, 6.28))
            r = size * 0.055
            draw.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), fill=tuple(int(x) for x in np.clip(np.array([252, 240, 204]) * min(light, 1.0), 0, 255)) + (255,))
    page.lay(layer, shadow, spread=size / FINE * 0.10, drop=size / FINE * 0.10)


def sphere(count, rng, low=-0.15):
    rows = []
    for k in range(count):
        z = 1 - (1 - low) * (k + 0.5) / count
        a = k * 2.39996 + rng.uniform(-0.16, 0.16)
        r = np.sqrt(max(1 - z * z, 0))
        rows.append(np.array([r * np.cos(a), r * np.sin(a), z]))

    return rows


def ball():
    page = Page(128, 128, 611)
    middle = np.array([64.0, 64.0]) * FINE
    reach = 45 * FINE
    under = page.layer()
    draw = ImageDraw.Draw(under)
    for n in sphere(30, page.rng, -0.3):
        p = middle + n[:2] * [1, -1] * reach * 0.84
        r = FINE * 9
        draw.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=(74, 8, 16, 255))
    page.lay(under, 0)
    for n in sorted(sphere(42, page.rng, -0.22), key=lambda v: v[2]):
        n = unit(n + page.rng.normal(0, 0.10, 3))
        far = reach * page.rng.uniform(0.94, 1.07)
        light = np.clip(0.56 + 0.30 * max(n[2], 0) + 0.26 * n[1], 0.42, 1.08)
        blossom(page, middle + n[:2] * [1, -1] * far, unit(n + [0, 0, 0.25]), FINE * 14.5 * page.rng.uniform(0.92, 1.08), SCARLET[int(page.rng.integers(4))], light, "round")

    return page.done()


def posy():
    page = Page(64, 64, 623)
    spots = (0, 0, 1.0), (-15, 8, 0.80), (14, 10, 0.86), (-10, -14, 0.92), (13, -12, 0.98), (1, 19, 0.70)
    for x, y, light in sorted(spots, key=lambda s: s[2]):
        p = np.array([32 + x, 31 + y], float) * FINE
        normal = unit(np.array([x, -y, 34.0]))
        blossom(page, p, normal, FINE * 12.0 * page.rng.uniform(0.95, 1.06), SCARLET[int(page.rng.integers(3))], light, "round")

    return page.done()


def geranium_leaf(seed, green, ring, lobes, gap):
    wide = LEAF * FINE
    y, x = np.mgrid[:wide, :wide]
    u, v = (x + 0.5) / wide * 2 - 1, (y + 0.5) / wide * 2 - 1
    rng = np.random.default_rng(seed)
    a, r = np.arctan2(u - v, -u - v), np.hypot(u, v)
    turn = a + 0.05 * np.sin(3 * a + seed)
    lobe = np.abs(np.sin(turn * lobes / 2 + np.pi / 2 * (lobes % 2)))
    edge = 0.79 + 0.115 * lobe**0.6 + 0.026 * np.abs(np.sin(turn * lobes * 1.5))
    edge = edge * (1 + 0.035 * np.cos(2 * a + rng.uniform(0, 6)))
    back = np.pi - np.abs(a)
    edge = edge * (1 - 0.90 * np.exp(-((back / gap) ** 2)))
    mask = np.clip((edge - r) * wide / 2 + 0.5, 0, 1)
    t = r / np.maximum(edge, 1e-3)
    fold = lobe
    light = 0.80 + 0.24 * fold * np.clip(t * 1.6, 0, 1) - 0.10 * (1 - np.clip(t * 3, 0, 1))
    light += 0.13 * np.clip((t - 0.72) / 0.28, 0, 1) - 0.24 * np.clip((t - 0.95) / 0.05, 0, 1)
    light += 0.09 * -v + 0.05 * -u
    light += 0.05 * np.sin(a * lobes * 4 + r * 9) * np.clip(t * 2 - 0.5, 0, 1)
    rgb = np.array(green, float) * light[..., None]
    band = 0.62 * np.exp(-(((t - 0.56 - 0.05 * lobe) / 0.10) ** 2))[..., None]
    rgb = rgb * (1 - band) + np.array(ring, float) * light[..., None] * band
    vein = np.exp(-(((1 - lobe * 0 - np.abs(np.cos(turn * lobes / 2 + np.pi / 2 * (lobes % 2)))) * 2 * np.clip(r, 0.05, 1) / 0.022) ** 1.0)) * np.clip(1.08 - t, 0, 1)
    rgb = rgb * (1 - 0.42 * vein[..., None]) + np.array([176, 200, 122], float) * 0.42 * vein[..., None]
    art = Image.fromarray(np.uint8(np.clip(np.dstack((rgb, mask * 255)), 0, 255)), "RGBA")
    small = np.array(art.convert("RGBa").resize((LEAF, LEAF), Image.Resampling.LANCZOS).convert("RGBA"))
    small[:1], small[-1:], small[:, :1], small[:, -1:] = 0, 0, 0, 0

    return small


def bougainvillea(seed, heads):
    """Grow small three-bract sprays on arched woody twigs, with gaps between heads."""
    spray = climber_atlas.Spray(seed)
    rng = spray.rng
    scale = climber_atlas.FINE
    foot = np.array([63., 115.]) * scale
    leaves = ((43, 57, 25), (66, 72, 29), (69, 86, 39), (51, 66, 32))
    buds = []
    for x, y, radius in heads:
        tip = np.array([x, y]) * scale
        t = np.linspace(0, 1, 10)[:, None]
        bend = np.array([rng.uniform(-11, 11), -rng.uniform(3, 14)]) * scale
        twig = foot + t * (tip - foot) + 4 * t * (1 - t) * bend
        spray.stem(twig, 1.6 * scale, (77, 49, 32))
        spray.stem(twig[3:] - [scale * 0.5, 0], 0.6 * scale, (137, 91, 47))
        for j in (3, 5, 7, 8):
            root = twig[j]
            step = twig[j + 1] - twig[j]
            angle = np.arctan2(step[0], step[1]) + (1 if j % 2 else -1) * rng.uniform(0.6, 1.7)
            length = scale * rng.uniform(13, 21)
            leaf = climber_atlas.blade(length, length * 0.60, leaves[rng.integers(4)], vein=0.055)
            spray.stamp(leaf, root, angle)
        for j in range(7):
            turn = j * 2.4 + seed
            delta = np.array([np.cos(turn), np.sin(turn)]) * radius * np.sqrt(j / 7.0)
            at = tip + (delta + rng.normal(0, 1.1, 2)) * scale
            length = scale * radius * rng.uniform(0.47, 0.78)
            depth = rng.uniform(0.52, 0.83) if j > 3 else rng.uniform(0.83, 1.10)
            buds.append((depth, at, length))
    for depth, at, length in sorted(buds, key=lambda v: v[0]):
        tone = np.array(MAGENTA[rng.integers(4)]) * depth
        climber_atlas.triad(spray, at, length, tone)
    art = np.array(spray.done())
    art[:2], art[-2:], art[:, :2], art[:, -2:] = 0, 0, 0, 0
    return art


def bloom_a():
    return bougainvillea(705, ((26, 56, 15), (45, 27, 16), (78, 24, 13),
                               (99, 50, 16), (66, 54, 18), (45, 84, 17), (85, 91, 15)))


def bloom_b():
    return bougainvillea(733, ((35, 40, 16), (72, 26, 15), (99, 52, 14),
                               (58, 59, 17), (76, 86, 15), (45, 101, 13)))


ART = {
    "ball": ball,
    "posy": posy,
    "leaf_a": lambda: geranium_leaf(3, (96, 138, 58), (74, 62, 34), 9, 0.13),
    "leaf_b": lambda: geranium_leaf(8, (76, 118, 50), (58, 54, 30), 8, 0.09),
    "leaf_c": lambda: geranium_leaf(5, (118, 156, 70), (98, 92, 44), 7, 0.17),
    "bloom_a": bloom_a,
    "bloom_b": bloom_b,
}


def limited(page, fresh):
    flat = page.reshape(-1, 4).astype(float)
    mask = fresh.ravel()
    old = np.unique(flat[~mask], axis=0)
    pool, weight = np.unique(flat[mask], axis=0, return_counts=True)
    clear = pool[:, 3] == 0
    scale = np.array([1.0, 1.3, 0.8, 0.8])
    rng = np.random.default_rng(5)

    def cluster(points, mass, count):
        middle = points[rng.choice(len(points), count, replace=False, p=mass / mass.sum())]
        for _ in range(30):
            owner = np.array([((q - middle) ** 2).sum(1).argmin() for q in points])
            total = np.bincount(owner, mass, count)
            middle = np.stack([np.bincount(owner, mass * points[:, k], count) / np.maximum(total, 1e-9) for k in range(4)], 1)
            lost = total == 0
            middle[lost] = points[rng.choice(len(points), lost.sum())]
        return middle, np.array([((q - middle) ** 2).sum(1).argmin() for q in points])

    room = 256 - len(old)
    swap = pool.copy()
    for part, count in ((clear, max(room // 10, 4)), (~clear, room - max(room // 10, 4))):
        middle, owner = cluster(pool[part] * scale, np.sqrt(weight[part]), count)
        swap[part] = np.rint(middle[owner] / scale)
    swap[clear, 3] = 0
    table = {tuple(k): v for k, v in zip(pool, swap)}
    out = flat.copy()
    out[mask] = [table[tuple(v)] for v in flat[mask]]

    return np.uint8(out.clip(0, 255).reshape(page.shape))


def main():
    import etcgen

    source, folder = Path(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    page = np.array(Image.open(source).convert("RGBA"))
    before = page.copy()
    fresh = np.zeros(page.shape[:2], bool)
    vines_only = "--vines-only" in sys.argv[3:]
    for name, (x, y, w, h) in PARTS.items():
        if vines_only and not name.startswith("bloom_"):
            continue
        art = ART[name]()
        art[art[..., 3] < 10] = 0
        page[y : y + h, x : x + w] = np.array(etcgen.dilate(Image.fromarray(art, "RGBA")))
        fresh[y : y + h, x : x + w] = True
    truth = Image.fromarray(page, "RGBA")
    truth.save(folder / "full.png")
    png = folder / "islands_climbers.png"
    if vines_only:
        truth.save(png, optimize=True)
    else:
        page = limited(page, fresh)
        colours, index = np.unique(page.reshape(-1, 4), axis=0, return_inverse=True)
        if len(colours) > 256:
            raise ValueError(f"{len(colours)} colours")
        order = np.argsort(colours[:, 3], kind="stable")
        rank = np.argsort(order)
        sheet = Image.fromarray(np.uint8(rank[index.ravel()].reshape(page.shape[:2])), "P")
        sheet.putpalette(colours[order][:, :3].astype("u1").tobytes())
        sheet.save(png, optimize=True, transparency=bytes(colours[order][:, 3].astype("u1")))
    check = np.array(Image.open(png).convert("RGBA"))
    if (check != page).any() or (check[~fresh] != before[~fresh]).any():
        raise ValueError("cells outside the flowers changed")
    entry = {"p": climber_atlas.ETC, "src": [climber_atlas.ETC.replace(".etc", ".png")], "w": 512, "h": 256, "n": 7, "flag": 1, "rgba": True, "rf": "-", "mf": "F"}
    data = etcgen.encode_chain(etcgen.mip_chain(Image.open(png).convert("RGBA"), entry["n"], entry["mf"]), True, 1)
    (folder / "islands_climbers.etc").write_bytes(data)
    entry["s"] = hashlib.sha256(png.read_bytes()).hexdigest()
    entry["o"] = hashlib.sha256(data).hexdigest()
    print(json.dumps(entry, separators=(",", ":")))


if __name__ == "__main__":
    main()
