"""Bake Frontier rock materials.

The racing rock sheet, frontier_rock.jpg, comes from
tools/blender/desert_race_road/sandstone.py. This file only writes studies into
a staging directory and refuses the game's own assets.
The rock exporters below tools/blender/frontier use the same model-space UVs.
"""

import os
import struct
import sys

import numpy as np

TOP = 14.5
PERIOD_V = 16.0
PERIOD_U = 8.0
WIDTH = 256
HEIGHT = 1024

KINDS = {
    "massive": dict(colour=(186, 108, 68), hard=True),
    "red": dict(colour=(168, 92, 60), hard=True),
    "buff": dict(colour=(194, 128, 86), hard=True),
    "pale": dict(colour=(200, 138, 94), hard=True),
    "soft": dict(colour=(152, 92, 64), hard=False),
}

SEQUENCE = [
    ("soft", 0.35), ("massive", 1.55), ("soft", 0.3), ("red", 0.8), ("massive", 1.35), ("soft", 0.4),
    ("buff", 1.05), ("red", 0.7), ("soft", 0.3), ("massive", 1.75), ("soft", 0.35), ("red", 0.9),
    ("pale", 1.2), ("soft", 0.3), ("massive", 1.45), ("red", 0.75), ("soft", 0.3), ("buff", 1.25), ("massive", 0.95),
]


def beds():
    total = sum(t for _, t in SEQUENCE)
    scale = PERIOD_V / total
    out = []
    z = TOP - PERIOD_V

    for kind, t in SEQUENCE:
        out.append((z, z + t * scale, kind))
        z += t * scale

    return out


def bed_at(h):
    period = (h - (TOP - PERIOD_V)) % PERIOD_V + (TOP - PERIOD_V)

    for k, (lo, hi, kind) in enumerate(beds()):
        if lo <= period < hi:
            return k, lo + (h - period), hi + (h - period), kind

    lo, hi, kind = beds()[-1]
    return len(beds()) - 1, lo, hi, kind


def periodic(shape, cells, seed):
    from PIL import Image

    h, w = shape
    cy, cx = cells
    rng = np.random.default_rng(seed)
    grid = rng.random((cy, cx)).astype(np.float32)
    big = np.tile(grid, (3, 3))
    im = Image.fromarray(big, "F").resize((w * 3, h * 3), Image.BICUBIC)
    out = np.asarray(im)[h:2 * h, w:2 * w]

    return (out - out.mean()) / max(out.std(), 1e-6)


def fbm(shape, cells, seed, octaves=4):
    out = np.zeros(shape, np.float32)
    amp = 1.0
    cy, cx = cells

    for o in range(octaves):
        out += amp * periodic(shape, (min(cy, shape[0]), min(cx, shape[1])), seed + o * 31)
        amp *= 0.5
        cy, cx = cy * 2, cx * 2

    return out / 1.9


def paint():
    rng = np.random.default_rng(7)
    shape = (HEIGHT, WIDTH)
    rows = np.arange(HEIGHT)
    h = TOP - (rows + 0.5) / HEIGHT * PERIOD_V
    u = (np.arange(WIDTH) + 0.5) / WIDTH * PERIOD_U
    H = np.repeat(h[:, None], WIDTH, 1)
    U = np.repeat(u[None, :], HEIGHT, 0)
    table = beds()
    index = np.zeros(shape, np.int32)
    local = np.zeros(shape, np.float32)
    thick = np.zeros(shape, np.float32)

    wobble = fbm(shape, (8, 4), 11, 3) * 0.03

    for k, (lo, hi, kind) in enumerate(table):
        mask = (H + wobble >= lo) & (H + wobble < hi)
        index[mask] = k
        local[mask] = ((H + wobble - lo) / (hi - lo))[mask]
        thick[mask] = hi - lo

    base = np.array([KINDS[kind]["colour"] for _, _, kind in table], np.float32)[index]
    hard = np.array([KINDS[kind]["hard"] for _, _, kind in table])[index]

    col = base.copy()
    col *= (0.97 + 0.04 * local)[..., None]

    blotch = fbm(shape, (10, 3), 21, 4)
    col *= (1 + 0.11 * blotch + 0.06 * fbm(shape, (48, 12), 25, 3))[..., None]
    grey = np.clip(0.18 + 0.2 * fbm(shape, (12, 4), 27, 3), 0, 0.5)
    lum = col @ np.array([0.3, 0.55, 0.15], np.float32)
    col = col * (1 - grey[..., None]) + (lum[..., None] * np.array([1.06, 0.95, 0.86], np.float32)) * grey[..., None]
    warm = fbm(shape, (6, 2), 23, 3)
    col[..., 0] *= 1 + 0.035 * warm
    col[..., 2] *= 1 - 0.04 * warm

    bleach = np.clip(fbm(shape, (14, 4), 29, 3) - 0.9, 0, 1)
    col += (bleach * 26)[..., None] * np.array([1.0, 0.92, 0.8])

    sets = periodic(shape, (6, 2), 41) * 0.35
    lam_space = np.where(hard, 0.07, 0.035)
    lam = np.abs(np.sin(np.pi * (H + U * sets) / lam_space))
    lam = np.clip(1 - lam * 4, 0, 1) * (0.5 + 0.5 * periodic(shape, (40, 8), 43))
    col *= (1 - np.where(hard, 0.045, 0.08) * lam)[..., None]

    grain = periodic(shape, (512, 128), 51) * 0.5 + periodic(shape, (256, 64), 53) * 0.5
    col *= (1 + 0.045 * grain)[..., None]

    edge = np.minimum(local * thick, (1 - local) * thick)
    parting = np.clip(1 - edge / (0.02 + 0.015 * (periodic(shape, (2, 12), 61) + 1)), 0, 1) ** 1.5 * np.clip(0.6 + 0.5 * periodic(shape, (6, 8), 63), 0, 1)
    col = col * (1 - 0.5 * parting[..., None]) + np.array([70, 40, 30], np.float32) * 0.5 * parting[..., None]

    varnish = np.zeros(shape, np.float32)

    for k, (lo, hi, kind) in enumerate(table):
        if not KINDS[kind]["hard"]:
            continue

        top_row = int((TOP - hi) / PERIOD_V * HEIGHT)

        for s in range(int(rng.integers(10, 18))):
            cx = rng.random() * WIDTH
            width = rng.uniform(1.0, 4.5)
            length = rng.uniform(0.4, 2.6) * HEIGHT / PERIOD_V
            strength = rng.uniform(0.25, 0.7)
            du = np.abs(((np.arange(WIDTH) - cx + WIDTH / 2) % WIDTH) - WIDTH / 2)
            across = np.exp(-(du / width) ** 2)
            down = np.arange(HEIGHT) - top_row
            down = np.where(down < 0, down + HEIGHT, down).astype(np.float32)
            along = np.exp(-down / length) * (down < length * 3)
            varnish = np.maximum(varnish, strength * along[:, None] * across[None, :])

    varnish *= np.clip(0.7 + 0.45 * periodic(shape, (96, 64), 71), 0.1, 1.2)
    varnish = np.clip(varnish, 0, 0.85)
    col = col * (1 - 0.62 * varnish[..., None]) + np.array([58, 38, 30], np.float32) * 0.62 * varnish[..., None]

    cracks = np.zeros(shape, np.float32)

    for _ in range(18):
        cx = rng.random() * WIDTH
        top_row = rng.integers(0, HEIGHT)
        length = rng.integers(20, 90)
        du = np.abs(((np.arange(WIDTH) - cx + WIDTH / 2) % WIDTH) - WIDTH / 2)
        across = np.exp(-(du / 0.8) ** 2)
        rr = (np.arange(HEIGHT) - top_row) % HEIGHT
        along = (rr < length).astype(np.float32) * np.sin(np.clip(rr / length, 0, 1) * np.pi)
        cracks = np.maximum(cracks, along[:, None] * across[None, :])

    col *= (1 - 0.35 * cracks)[..., None]

    return np.clip(col, 0, 255).astype(np.uint8)


def bend_atlas():
    # A square repeating grain tile gives all three planar projections
    # the same texel density. The mesh carries the colors of the beds.
    shape = (256, 256)
    rows = np.arange(256, dtype=np.float32)[:, None] / 256
    weather = fbm(shape, (11, 8), 153, 4)
    sheets = fbm(shape, (43, 8), 119, 4)
    pores = np.clip(fbm(shape, (111, 92), 166, 3) - 0.41, 0, 0.60)
    flakes = np.clip(fbm(shape, (57, 37), 129, 4) + weather * 0.43, -0.70, 0.72)
    phase = rows * 19 + 0.25 * weather + 0.14 * sheets
    bedding = np.maximum(0, 1 - np.abs(np.sin(np.pi * phase)) * 2.8)
    bedding *= np.clip(0.50 + 0.49 * weather + 0.18 * sheets, 0, 1)
    height = 0.25 * flakes + 0.23 * sheets - 0.37 * pores - 0.23 * bedding
    shade = np.clip((np.roll(height, 2, 0) - height) * 0.71
                    + (height - np.roll(height, 1, 1)) * 0.28, -0.28, 0.18)
    pigment = 217 + 103 * shade + 24 * flakes + 16 * weather + 13 * sheets - 46 * bedding - 35 * pores
    gray = np.uint8(np.clip(pigment, 0, 255))
    return np.repeat(gray[..., None], 3, axis=2)


# Width, height and phase of one repeat in model space. Broad beds stay
# legible on skyline LODs, while rubble retains much finer mineral detail.
ROCK_TILES = {
    "bend_cliff": (6.2, 6.5, 0.21),
    "bend_shelf": (4.2, 4.6, 0.65),
    "bend_block": (1.7, 2.2, 0.47),
    "mesa": (14.2, 18.7, 0.32),
    "escarpment": (11.6, 13.7, 0.68),
    "broken_cliff": (7.1, 8.5, 0.17),
    "spire": (7.0, 9.2, 0.42),
    "shelf": (5.6, 6.5, 0.81),
    "fracture": (4.6, 5.1, 0.53),
}


def dip(x, z):
    return 0.052 * x - 0.028 * z + 0.48 * np.sin(x * 0.21 + z * 0.14)


def race_uv(name, pos, projection):
    # All sides use the same bed height, including across projection seams.
    width, height, phase = ROCK_TILES[name]
    x, y, z = pos.T
    u, v = projection.T
    u = (u + y * 0.053) / width
    v = (v - dip(x, z)) / height + phase
    return np.round(np.column_stack((u, v)) * 1024) / 1024


def race_sandstone(size, seed, *, broad):
    """Bake repeating, shallow relief for cliffs that only sample diffuse RGB."""
    shape = (size, size)
    y, x = (np.indices(shape, dtype=np.float32) + 0.5) / size
    rng = np.random.default_rng(seed)
    mass = fbm(shape, (5, 3), seed, 4)
    scour = fbm(shape, (37, 9), seed + 1, 4)
    chip = fbm(shape, (53, 49), seed + 2, 4)
    grain = periodic(shape, shape, seed + 3)
    varnish = fbm(shape, (6, 39), seed + 4, 4)
    seam = fbm(shape, (11, 7), seed + 5, 4)

    # Independent breaks in each bed. Both coordinates wrap, including
    # joints that cross either edge of the diffuse tile.
    part = np.zeros(shape, np.float32)
    joint = np.zeros_like(part)
    lift = np.zeros_like(part)
    mineral = np.zeros_like(part)
    count = 14 if broad else 9
    spans = rng.uniform(0.35, 1.8, count)
    spans /= spans.sum()
    if broad:
        v = (y + 0.018 * mass + 0.006 * seam + 0.0028 * chip) % 1
        u = x + 0.008 * varnish + 0.003 * chip + 0.019 * mass
    else:
        v = (y + 0.011 * mass + 0.004 * seam + 0.0028 * chip) % 1
        u = x + 0.007 * varnish + 0.003 * chip + 0.003 * mass
    for start, span in zip(np.cumsum(spans) - spans, spans):
        delta = (v - start + 0.5) % 1 - 0.5
        width = rng.uniform(0.002, 0.0065) * np.clip(1.1 + 0.6 * seam, 0.45, 1.65)
        strong = np.clip(rng.uniform(0.45, 1.1) + 0.48 * scour + 0.17 * mass, 0.07, 1.0)
        part = np.maximum(part, strong * np.exp(-np.abs(delta) / width))
        inside = (delta >= 0) & (delta < span)
        mineral[inside] = rng.uniform(-0.75, 0.8)
        lift[inside] = rng.uniform(-0.34, 0.36) + 0.16 * delta[inside] / span

        # A few joints continue through more than one bed, with spalled
        # edges and narrow shadowed cores tapering towards both ends.
        for _ in range(rng.integers(3, 7)):
            length = span * rng.uniform(0.57, 2.5)
            depth = np.clip(1.0 - np.abs(delta - 0.45 * span) / length, 0, 1)
            dx = (u - rng.random() + delta * rng.uniform(-0.48, 0.48) + 0.5) % 1 - 0.5
            joint = np.maximum(joint, np.exp(-np.abs(dx) / rng.uniform(0.0015, 0.006)) * depth)

    # Drainage stains and scoured facets interrupt the longest seams.
    if broad:
        erosion = fbm(shape, (9, 5), seed + 6, 4)
        wash = np.clip(0.64 + 0.59 * erosion - 0.31 * mass + 0.17 * chip, 0.04, 1.0)
        joint *= np.clip(0.73 - 0.49 * erosion + 0.28 * varnish, 0.05, 1.0)
        part *= wash
        lift *= wash
        mineral *= 0.42 + wash * 0.58

    # Cross-beds and wind erosion leave shallow flakes and broad flat faces.
    lamina = np.sin(2 * np.pi * (v * 37 + 0.56 * mass + 0.20 * scour))
    flakes = np.clip(scour * 0.8 + chip * 0.57 + lamina * 0.23, -0.85, 0.82)
    terraces = np.floor(2.4 * (scour + 0.74 * mass) + 0.46 * chip) / 2.4
    flakes = 0.56 * flakes + 0.44 * terraces
    if broad:
        height = 0.36 * flakes + 0.12 * chip + lift - 1.18 * part - 1.08 * joint
        shade = 226 + 34 * mineral + 13 * mass + 24 * flakes + 4 * grain + 15 * varnish
    else:
        height = 0.43 * flakes + 0.08 * chip + lift - 1.21 * part - 1.13 * joint
        shade = 229 + 32 * mineral + 11 * mass + 23 * flakes + 4 * grain + 10 * varnish

    # Evaluate local occlusion from the horizon at several radii.
    cavity = np.zeros_like(height)
    for axis in (0, 1):
        for direction in (-1, 1):
            horizon = np.zeros_like(height)
            for radius in (1, 3, 8, 15):
                rise = np.roll(height, direction * radius, axis=axis) - height
                horizon = np.maximum(horizon, rise / np.sqrt(radius))
            cavity += horizon * 0.25
    rim = np.roll(height, -1, 0) - np.roll(height, 1, 0)
    shade += 79 * np.clip(rim, -0.55, 0.55) - 92 * cavity - 58 * part - 59 * joint
    if broad:
        # Bleached calcite shelves contrast with the iron-rich host rock.
        calcite = np.clip(mineral * 1.60 + 0.38 * erosion - 0.36, 0, 1)
        shade = shade[..., None] + calcite[..., None] * [-2, 37, 43]
    return np.uint8(np.clip(shade, 48, 255))


def levels(im):
    from PIL import Image

    chain = [im]

    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    return chain


def write_etc(path, im, alpha=False):
    import etcpak

    chain = levels(im.convert("RGBA"))
    w, h = chain[0].size
    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", w, h, len(chain), 1 if alpha else 0)

    for level in chain:
        data = (etcpak.compress_etc2_rgba if alpha else etcpak.compress_etc2_rgb)(level.tobytes(), level.size[0], level.size[1])
        out += struct.pack("<I", len(data)) + data

    with open(path, "wb") as f:
        f.write(out)


def staging(path):
    assets = os.path.realpath(os.path.join(os.path.dirname(__file__), "../../../src/client/assets"))

    if os.path.commonpath([assets, os.path.realpath(path)]) == assets:
        sys.exit("Choose a staging directory outside src/client/assets.")

    return path


def main():
    from PIL import Image

    out = staging(sys.argv[1])
    os.makedirs(out, exist_ok=True)
    if sys.argv[2:] == ["--race"]:
        for stem, size, seed in (("strata_bend_study", 256, 345), ("strata_race_study", 512, 769)):
            tile = Image.fromarray(race_sandstone(size, seed, broad=stem == "strata_race_study")).convert("RGB")
            tile.save(os.path.join(out, stem + ".jpg"), quality=84, subsampling=2, optimize=True)
    elif len(sys.argv) > 2:
        stem = sys.argv[2]
        Image.fromarray(bend_atlas(), "RGB").save(os.path.join(out, f"{stem}.jpg"), quality=89, subsampling=0)
    else:
        im = Image.fromarray(paint(), "RGB")
        im.save(os.path.join(out, "strata_study.jpg"), quality=86, subsampling=0)
        write_etc(os.path.join(out, "strata_study.etc"), im)


if __name__ == "__main__":
    main()
