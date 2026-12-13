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


def main():
    from PIL import Image

    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    if len(sys.argv) > 2:
        stem = sys.argv[2]
        Image.fromarray(bend_atlas(), "RGB").save(os.path.join(out, f"{stem}.jpg"), quality=89, subsampling=0)
    else:
        im = Image.fromarray(paint(), "RGB")
        im.save(os.path.join(out, "frontier_rock.jpg"), quality=86, subsampling=0)
        write_etc(os.path.join(out, "frontier_rock.etc"), im)


if __name__ == "__main__":
    main()
