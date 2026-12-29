"""Weathered siding, painted machinery, grating and winter surfaces for the lift terminal."""

from pathlib import Path
import os
import numpy as np
from PIL import Image

DEST = Path(os.environ["TMPDIR"]) / "top_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(297042)


def grid(w, h):
    global U, V, W, H
    W, H = w, h
    V, U = np.mgrid[:h, :w].astype("f")
    V = 1 - (V + 0.5) / h
    U = (U + 0.5) / w


def noise(w, h):
    g = rng.standard_normal((h, w)).astype("f")
    return np.asarray(
        Image.fromarray(np.pad(g, 2, mode="wrap")).transform(
            (W, H), Image.Transform.AFFINE, (w / W, 0, 2, 0, h / H, 2), Image.Resampling.BICUBIC
        )
    )


def fbm(w, h, n=5):
    return sum(noise(w * 2**i, h * 2**i) * 0.67**i for i in range(n))


def paint(c, t):
    return np.asarray(c, dtype="f") + t[..., None]


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[..., None]


def image(rgb):
    return Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))


def write(name, im):
    im.save(DEST / (name + ".jpg"), quality=95, subsampling=0)


def timber(length, fibres, tone, knots):
    """Peeling bark, old axe checks, pin knots and frost-silvered earlywood."""
    shift = 0.006 * fbm(4, 3, 3) + 0.004 * noise(17, 4) + 0.003 * noise(38, 7)
    knot = np.zeros_like(U)
    for i in range(knots):
        dx = (U - rng.uniform(0.015, 0.985)) * length * rng.uniform(5.6, 10.2)
        dy = (V - rng.uniform(0.04, 0.94)) * fibres * rng.uniform(5.2, 10.4)
        r2 = dx * dx + dy * dy
        shift += dy * 0.115 / fibres * np.exp(-0.85 * r2)
        knot += (np.sin(18 * np.sqrt(r2)) * 24 - 52) * np.exp(-1.2 * r2) + 15 * np.exp(-0.49 * r2)
    phase = (V + shift) * fibres
    early = np.sin(136 * phase + noise(8, 6) * 3)
    rough = fbm(8, 8)
    grit = noise(W, H)
    fine = fbm(23, 68, 3)
    splits = -np.maximum(0, noise(11, 85) + 0.3 * fine - 1.24) * 58
    f = (
        6 * noise(15, 123)
        + 4 * rough
        + grit * 13
        + 6 * fine
        + 6 * early
        + 5 * np.sin(249 * phase)
        + knot
        + splits
    )
    hue = np.array(tone, dtype="f")
    rgb = paint(hue, f)
    bleached = np.clip(0.23 * fbm(20, 104) + 0.07 * rough - 0.09, 0, 0.58)
    rgb = mix(rgb, paint([144, 128, 116], f * 0.68), bleached)
    skin = np.clip(0.45 * fbm(24, 98) + 0.21 * fine + 0.07 * rough - 0.79, 0, 0.8)
    return mix(rgb, paint([61, 43, 34], f * 0.43), skin)


def glass():
    grid(512, 512)
    sky = paint([49, 61, 76], V * 13 + fbm(4, 4) * 6)
    g = noise(W, H)
    for i in range(2):
        slope = (
            0.5
            - i * 0.24
            + abs(U - 0.56) * 0.53
            + 0.119 * np.sin(U * 11 + 2 * i)
            + 0.042 * noise(12, 1)
            + 0.019 * noise(41, 1)
        )
        snow = np.clip((V - slope) * 6 + fbm(13, 9) * 0.32 + 0.42, 0, 1)
        rock = paint([23 - i * 8, 30 - i * 8, 43 - i * 8], snow * 48 + fbm(12, 15) * 4)
        sky = mix(sky, rock, (slope - V) * 380)
    for i in range(38):
        x = rng.uniform(-0.22, 1.22)
        z = rng.uniform(0.21, 0.62) + (0.39 if i in (1, 2, 3, 4) else 0)
        h = z - V
        d = np.abs(U - x)
        w = (h * 0.217 + 0.006) * (0.89 + 0.2 * np.cos(168 * h) + 0.17 * noise(34, 146))
        branch = (h > 0) & (w > d)
        sky = mix(
            sky,
            paint([18, 26, 35], fbm(8, 14, 4) * 4 + np.maximum(0, np.sin(170 * h) + g * 0.54) * 9),
            branch * 0.79,
        )
    edge = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    sky *= (0.52 + 0.48 * np.clip(edge * 9, 0, 1))[..., None]
    write("Glass", image(sky + [24, 39, 58] + g[..., None] * 5.6))


def siding():
    # A face-wide chart allows nail rows and worn runs to cross timber end joints.
    for name, tone, n, w, h in (
        ("Green", [60, 72, 66], 31, 1536, 1536),
        ("Gable", [103, 80, 59], 29, 1280, 384),
        ("Floor", [103, 78, 59], 27, 1024, 1024),
    ):
        grid(h, w)
        surf = timber(h / 168, w / 168, tone, n)
        base = fbm(11, 72, 4)
        cull = fbm(28, 162, 3)
        lane = V + 0.00054 * base
        row = np.floor(lane * n).astype(int) % n
        gap = np.minimum((lane * n) % 1, 1 - (lane * n) % 1)
        if name == "Green":
            surf = (surf - tone) * 0.56 + tone
            surf += (fbm(6, 137, 3) * 3 + noise(W, H) * 6)[..., None]
            # Bare wood slivers in sun-checked, dark green oil paint.
            worn = fbm(26, 185, 3) * 0.58 + fbm(53, 339, 3) * 0.44 + 0.28 * base + 0.14 * noise(W, H)
            decay = (np.exp(-gap * 11) * 0.41 + worn - 1.98) * 2.7
            surf = mix(surf, paint([172, 143, 113], 15 * cull + 20 * noise(W, H)), decay)
        surf += rng.uniform(-8, 9, n)[row][..., None]
        surf += (-58 * np.exp(-gap * 21) + 25 * np.exp(-abs(lane * n % 1 - 0.079) * 26))[..., None]
        if name == "Green":
            surf *= (0.66 + 0.34 * np.clip(np.minimum(U, 1 - U) * 12, 0, 1))[..., None]
        for u in (0.046, 0.567, 0.956):
            dist = np.hypot((lane * n % 1 - 0.24) / n, U - u)
            surf -= (np.clip((0.0037 - dist) * 891, 0, 1) * 49)[..., None]
        write(name, image(surf.transpose(1, 0, 2)[::-1, ::-1, :]))
    grid(1024, 384)
    write("Trim", image(timber(5.5, 1.13, [122, 89, 63], 11)))


def mechanics():
    grid(768, 256)
    for name, c in (
        ("Iron", [93, 97, 103]),
        ("Greensteel", [69, 92, 83]),
        ("Zinc", [149, 152, 155]),
        ("Blue", [94, 168, 222]),
        ("Yellow", [241, 179, 46]),
    ):
        speck = noise(W, H)
        pits = fbm(33, 16, 4)
        drawn = fbm(8, 64, 3)
        oxid = fbm(12, 6, 5)
        edge = np.minimum(V, 1 - V)
        dark = 6 * drawn + 5 * oxid + 6 * pits + 10 * speck
        raw = paint(c, dark)
        corrosion = np.clip(
            (pits * 0.63 + 0.3 * oxid + speck * 0.34 + 0.64 * np.exp(-edge * 17) - 1.65) * 2.6, 0, 1
        )
        raw = mix(raw, paint([78, 55, 40], dark * 0.73), corrosion * (0.28 if name == "Zinc" else 0.81))
        raw = mix(
            raw,
            paint([169, 160, 147], dark * 0.78),
            np.clip((-pits * 0.52 + drawn * 0.2 - speck * 0.42 - 1.61) * 2.4, 0, 1),
        )
        raw += (26 * np.exp(-abs(edge - 0.025) * 68) - 28 * np.exp(-edge * 18))[..., None]
        write(name, image(raw))
    grid(512, 64)
    rope = 2 * np.pi * (U * 27 + V * 1.5)
    write(
        "Cable",
        image(paint([137, 137, 138], np.sin(rope) * 33 + np.sin(rope * 3) * 14 + noise(W, H) * 9)),
    )
    grid(512, 384)
    block = paint([111, 104, 98], noise(W, H) * 21 + fbm(45, 34, 4) * 16 + fbm(6, 6) * 9)
    block -= np.clip(1 - V * 5, 0, 1)[..., None] * 36
    write("Concrete", image(block))
    grid(1024, 384)
    wear = fbm(9, 13, 5) * 5 + fbm(103, 6, 3) * 7
    swage = (
        abs(np.sin(U * 68 * np.pi + V * 23 * np.pi)) ** 24
        + abs(np.sin(U * 68 * np.pi - V * 23 * np.pi)) ** 24
    )
    ramp = paint([110, 111, 118], wear + swage * 25 + noise(W, H) * 14)
    ramp -= np.exp(-np.minimum(U, 1 - U) * 44)[..., None] * 52
    write("Ramp", image(ramp))


def snow():
    grid(1024, 768)
    grain = fbm(39, 34, 5) * 6 + fbm(14, 17, 4) * 4 + noise(W, H) * 8 + fbm(93, 53, 3) * 5
    grain += np.clip(noise(128, 86) - 1.02, 0, 1) * 18
    write("Snow", image(paint([241, 245, 255], grain)))


siding()
mechanics()
snow()
glass()
