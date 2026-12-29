"""Alpine log cabin. UV strips for the individual trunks, quarter-sawn boards, glazing and roof."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "logcabin_asset"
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
    shift = 0.016 * fbm(4, 3, 3) + 0.008 * noise(17, 4) + 0.003 * noise(38, 7)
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
        11 * noise(9, 41)
        + 8 * rough
        + grit * 13
        + 8 * fine
        + 6 * early
        + 5 * np.sin(249 * phase)
        + knot
        + splits
    )
    hue = np.array(tone, dtype="f")
    rgb = paint(hue, f)
    bleached = np.clip(0.27 * fbm(9, 15) + 0.13 * rough - 0.09, 0, 0.58)
    rgb = mix(rgb, paint([144, 128, 116], f * 0.68), bleached)
    skin = np.clip(0.55 * fbm(9, 18) + 0.29 * fine + 0.12 * rough - 0.71, 0, 0.8)
    return mix(rgb, paint([61, 43, 34], f * 0.43), skin)


def trunks():
    grid(1536, 128)
    atlas = Image.new("RGB", (W, H * 12))
    for row in range(12):
        base = np.array([96, 70, 56]) + rng.uniform(-11, 8)
        rgb = timber(7, 0.7, base, 12)
        # Remnants of the cambium layer are darkest near the damp course edges, with honey wood showing through.
        flake = fbm(26, 9, 5)
        fissure = fbm(82, 20, 3)
        lit = fbm(20, 12, 4)
        dry = np.clip((flake * 0.89 + fissure * 0.66 + lit * 0.41 - 0.42) * 1.5, 0, 1)
        rough = noise(W, H) * 12 + 9 * lit + fissure * 8
        rgb = mix(rgb, paint([136, 95, 62], rough), dry * 0.79)
        rgb = mix(
            rgb,
            paint([60, 49, 48], rough * 0.72),
            np.clip(-0.45 * flake - fissure * 0.21 - 0.17, 0, 0.9),
        )
        rgb = mix(rgb, paint([79, 69, 64], rough), np.clip((V - 0.45) * 2 + lit * 0.16 - 0.22, 0, 0.52))
        # A narrow compression shadow where every saddle touches its neighbour.
        d = np.minimum(V, 1 - V)
        side = np.minimum(U, 1 - U)
        shed = 0.38 + 0.565 * np.clip((d - 0.032) * 3.3, 0, 1)
        shed *= 1 - 0.31 * np.exp(-(((side - 0.084) / 0.032) ** 2))
        rgb *= shed[..., None]
        rgb += (np.exp(-(((V - 0.48) / 0.145) ** 2)) * 14)[..., None]
        im = image(rgb)
        brush = ImageDraw.Draw(im, "RGBA")
        for i in range(60):
            x = rng.uniform(-80, W)
            y = rng.uniform(1, H - 1)
            l = rng.uniform(15, 225)
            h = rng.uniform(-4, 4)
            points = [
                (x, y),
                (x + l * 0.34, y + h),
                (x + l * 0.51, y + h - 0.67),
                (x + l, y + h * 0.18 + 1),
            ]
            brush.line(
                points,
                fill=(33, 19, 13, int(rng.uniform(100, 234))),
                width=int(rng.choice([1, 1, 2, 3])),
            )
            brush.line([(a, b + 1.8) for a, b in points[1:]], fill=(226, 179, 123, 94), width=1)
        atlas.paste(im, (0, (11 - row) * H))
    write("Pine", atlas)
    grid(160, 160)
    ends = Image.new("RGB", (W * 4, H * 4))
    for row in range(16):
        x = U - 0.5 + rng.uniform(-0.06, 0.054)
        y = V - 0.5 + rng.uniform(-0.05, 0.063)
        coarse = fbm(5, 5, 4)
        grit = noise(W, H)
        r = np.hypot(x, y) + coarse * 0.006
        a = np.arctan2(x, y)
        ring = r * 224 + 1.4 * np.sin(27 * r) + 0.68 * coarse
        f = (
            grit * 14
            + coarse * 6
            + 6 * np.sin(r * 115)
            - 26 * np.maximum(0, np.sin(ring) - 0.04)
            + rng.uniform(-15, 6)
        )
        f -= np.exp(-np.abs(r) * 22) * 53
        for j in range(5):
            q = a - rng.uniform(-3.14, 3.14)
            split = abs(np.sin(q) + 0.013 * coarse + 0.009 * grit)
            f -= (
                np.clip((0.046 - split) * 38, 0, 1)
                * np.clip((r - rng.uniform(0.039, 0.32)) * 19, 0, 1)
                * (np.cos(q) > 0)
                * 92
            )
        rgb = paint([117, 92, 71], f)
        rgb = mix(
            rgb,
            paint([65, 44, 33], f * 0.52),
            (np.hypot(U - 0.5, V - 0.5) + 0.008 * coarse - 0.388) * 20,
        )
        ends.paste(image(rgb), ((row % 4) * W, (3 - row // 4) * H))
    write("Heartwood", ends)


def trim():
    grid(1024, 512)
    rgb = timber(4, 1.42, [117, 86, 63], 13)
    write("Trim", image(rgb))
    # Long grain runs up each gable. Both roof verges throw a shadow on the top of the boards.
    for name, w, h, count, tone in (
        ("Gable", 1536, 768, 23, [111, 93, 82]),
        ("Door", 512, 896, 8, [130, 98, 72]),
    ):
        grid(h, w)
        raw = timber(h / 230, w / 230, tone, count)
        phase = (V + 0.0009 * noise(4, 14) + 0.00044 * noise(26, 31)) * count
        gap = np.minimum(phase % 1, 1 - phase % 1)
        tone = rng.uniform(-17, 15, count)[np.floor(phase).astype(int) % count]
        raw += (-108 * np.exp(-gap * 16) + 25 * np.exp(-(((gap - 0.086) / 0.03) ** 2)) + tone)[
            ..., None
        ]
        wear = fbm(17, 32, 4) * 7 + noise(W, H) * 12
        raw += wear[..., None]
        if name == "Gable":
            depth = (1 - 2 * abs(V - 0.5)) - U
            raw *= (0.46 + 0.43 * np.clip(depth * 3.05, 0, 1))[..., None]
            growth = noise(15, 207) * 14 + noise(6, 165) * 10
            raw += growth[..., None] * np.clip(depth[..., None] * 3.6, 0.31, 1)
        else:
            raw *= (0.68 + 0.32 * np.clip(np.minimum(V, 1 - V) * 18, 0, 1))[..., None]
            for x in [0.22, 0.80]:
                raw *= (1 - 0.42 * np.exp(-abs(U - x) * 37))[..., None]
                for y in (0.113, 0.28, 0.46, 0.66, 0.859):
                    dist = np.hypot((U - x) * 1.66, V - y)
                    raw -= (np.clip((0.012 - dist) * 505, 0, 1) * 91)[..., None]
        write(name, image(raw.transpose(1, 0, 2)[::-1, ::-1, :]))


def winter():
    grid(1024, 768)
    grit = noise(W, H)
    churn = fbm(39, 34, 5)
    ridge = fbm(5, 7)
    ski = fbm(14, 17, 5)
    fine = fbm(114, 72, 4)
    shade = 6.9 * churn + 4.55 * ski + 6.55 * grit + 2.1 * ridge + 5.2 * fine
    shade += np.clip(noise(128, 86) - 1.24, 0, 1) * 26
    wind = fbm(25, 68, 4)
    shade += np.clip(wind * 8 + noise(18, 140) * 6, -18, 19)
    edge = np.minimum(V, 1 - V)
    shade -= np.clip(1 - edge * 18, 0, 1) * (17 + wind * 5 + churn * 4)
    write("Snow", image(paint([198, 211, 247], shade)))
    grid(256, 256)
    g = noise(W, H)
    tint = fbm(8, 7, 5) * 5 + g * 7 + noise(52, 6) * 4
    write("Iron", image(paint([47, 45, 43], tint)))
    write("Zinc", image(paint([115, 122, 131], tint)))
    grid(1024, 384)
    fault = fbm(14, 6)
    fleck = fbm(61, 26, 4)
    grit = noise(W, H)
    y = V * 5.0 + fault * 0.052 + fleck * 0.026
    x = U * 7 + np.floor(y) * 0.438 + fault * 0.03 + fleck * 0.026
    seam = np.minimum(np.minimum(x % 1, 1 - x % 1) * 1.95, np.minimum(y % 1, 1 - y % 1))
    col = rng.uniform(-16, 15, (5, 7))[np.floor(y).astype(int) % 5, np.floor(x).astype(int) % 7]
    value = (
        grit * 16
        + 9 * fault
        + 8 * fleck
        + col
        - 48 * np.exp(-seam * 15)
        + 25 * np.exp(-(((y % 1 - 0.873) / 0.062) ** 2))
    )
    write("Sill", image(paint([91, 83, 76], value)))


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
    write("Glass", image(sky + g[..., None] * 1.6))


trunks()
trim()
winter()
glass()
