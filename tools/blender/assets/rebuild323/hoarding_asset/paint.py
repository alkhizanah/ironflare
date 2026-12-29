"""Embedded material charts for the construction hoarding."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "hoarding_asset"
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


def sat(v):
    return np.clip(v, 0, 1)


def fines(k):
    grid(256, 256)
    grit = fbm(56, 56, 3)
    n = fbm(7, 8)
    grain = noise(W, H)
    r = np.hypot((U - 0.5) * 2, (V - 0.5) * 2)
    dust = sat((0.58 - r + 0.085 * n + 0.052 * grit + 0.092 * grain) * 14)
    rgb = paint([113, 88, 63], 17 * grit + 7 * n + 29 * grain)
    rgb += np.exp(-abs(r - 0.46) * 14)[..., None] * 31
    rgba = image(rgb).convert("RGBA")
    rgba.putalpha(Image.fromarray((dust * 255).astype("uint8")))
    p = ImageDraw.Draw(rgba)
    # Broken chips fall off rapidly into pin grains at each patch margin.
    for j in range(456):
        a = rng.uniform(0, 6.2832)
        d = rng.uniform(0.09, 0.95)
        x, y = 128 + 124 * np.cos(a) * d, 128 + 124 * np.sin(a) * d
        size = 0.44 + 5.8 * rng.uniform() ** 6 * (1.16 - d)
        coords = [
            (
                x + np.cos(a + t) * size * rng.uniform(0.6, 1.7),
                y + np.sin(a + t) * size * rng.uniform(0.53, 1.27),
            )
            for t in [0, 1.4, 2.6, 4.6]
        ]
        value = int(rng.uniform(54, 170))
        p.polygon([(a + 0.6, b + 1.1) for a, b in coords], (47, 30, 16))
        p.polygon(coords, (value + 12, value, value - 16))
        if size > 2:
            p.line(coords[:2], (197, 182, 161), width=1)
    p.rectangle((0, 0, W - 1, H - 1), outline=(113, 88, 63, 0), width=5)
    return rgba


def timber(length, fibres, tone, knots):
    """Grain along a sawn stud, nail splits and heart knots."""
    shift = 0.006 * fbm(4, 3, 3) + 0.004 * noise(17, 4) + 0.003 * noise(38, 7)
    knot = np.zeros_like(U)
    for i in range(knots):
        dx = (U - rng.uniform(0.015, 0.985)) * length * rng.uniform(5.6, 10.2)
        dy = (V - rng.uniform(0.04, 0.94)) * fibres * rng.uniform(5.2, 10.4)
        r2 = dx * dx + dy * dy
        shift += dy * 0.115 / fibres * np.exp(-0.85 * r2)
        knot += (np.sin(18 * np.sqrt(r2)) * 22 - 34) * np.exp(-1.2 * r2) + 15 * np.exp(-0.49 * r2)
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


def plywood(index, rear):
    grid(416, 852)
    grit = noise(W, H)
    whisker = fbm(83, 9)
    dark = fbm(19, 4, 4)
    body = fbm(9, 16)
    fleck = fbm(86, 154, 3)
    phase = U + 0.008 * fbm(9, 6, 3) + 0.002 * noise(17, 28) + 0.004 * noise(27, 4)
    scar = np.zeros_like(U)
    for count in range(7):
        dx = (U - rng.uniform(0.05, 0.95)) * rng.uniform(19, 47)
        dy = (V - rng.uniform(0.07, 0.965)) * rng.uniform(30, 62)
        d = np.hypot(dx, dy + 0.13 * np.sin(3 * dx)) + 0.073 * body
        phase += dx * 0.031 * np.exp(-0.232 * d * d)
        scar += (-38 + 21 * np.sin(14 * d)) * np.exp(-d * d * 0.7) - 27 * np.exp(-abs(d - 0.945) * 9)
    vein = np.sin(phase * 175 + body * 0.27)
    ring = np.sin(phase * 395 + dark * 0.75)
    fibre = grit * 13 + whisker * 4.8 + dark * 3.45 + vein * 5 + ring * 3 + body * 3 + scar - 0.8
    fibre -= sat((noise(140, 13) + 0.23 * whisker - 1.39) * 3.7) * 24
    raw = paint([153, 118, 90] if not rear else [170, 131, 99], fibre + (-4, 3, 0, -2)[index])
    blue = paint([36, 59, 91] if not rear else [43, 75, 105], fibre * 0.44 + whisker * 0.84)
    stripe = paint([149, 139, 126] if not rear else [163, 153, 141], fibre * 0.58)
    edge = np.minimum(U, 1 - U)
    white = 0.412 + (0.001, -0.004, 0.003, -0.002)[index] + 0.00066 * whisker + 0.00075 * dark
    rgb = mix(blue, stripe, (V - white) * 1277)
    rgb = mix(rgb, raw, (V - white - 0.037 - 0.0008 * whisker) * 1233)
    loss = sat(
        (0.53 * fleck + 0.27 * grit + 0.61 * whisker + 0.25 * body - 3.23 + 1.04 * np.exp(-edge * 23))
        * 2.2
    )
    rgb = mix(rgb, raw, loss)
    rgb -= np.exp(-edge * 103)[..., None] * 34
    rgb -= np.exp(-(1 - V) * 79)[..., None] * 54
    rgb -= np.exp(-V * 38)[..., None] * 23
    # Keep the buildup most pronounced at the bottom and around the wheel spray.
    drips = Image.new("L", (W, H))
    mark = ImageDraw.Draw(drips)
    for j in range(140 if rear else (500, 585, 1155, 220)[index]):
        x = rng.uniform(-0.01, 1.01)
        plume = np.exp(-(((x - [0.76, 0.89, 0.24, 0.31][index]) / 0.29) ** 2))
        z = rng.exponential((0.032 if rear else 0.067) + 0.026 * plume)
        if z > 0.4:
            continue
        x = x * W
        y = (1 - z) * H
        r = 0.49 + rng.uniform() ** 4 * (2.6 + 5.9 * plume) * np.exp(-z * 4)
        a = np.arange(9) * np.pi * 2 / 9
        radii = r * rng.uniform(0.57, 1.39, 9)
        mark.polygon(
            list(zip(x + np.cos(a) * radii, y + np.sin(a) * radii)), int(rng.integers(130, 256))
        )
    mud = paint([165, 126, 82], whisker * 7 + fleck * 19 + grit * 21)
    rgb = mix(rgb, mud, np.asarray(drips) / 255)
    for x in (0.072, 0.928):
        for z in (0.057, 0.35, 0.641, 0.938):
            rr = np.hypot(U - x, 2.047 * (V - z))
            rgb -= np.exp(-abs(rr - 0.011) * 370)[..., None] * 67
            rgb = mix(rgb, paint([103, 88, 74], grit * 11 + (V - z) * 7651), sat((0.009 - rr) * 758))
    return image(rgb)


def stone():
    grid(512, 512)
    grit = noise(W, H)
    f = fbm(21, 21)
    n = fbm(95, 95, 3)
    d = np.minimum(np.minimum(U, 1 - U), np.minimum(V, 1 - V))
    val = grit * 21 + f * 8 + n * 10 - 54 * np.exp(-V * 7) - 12 * np.exp(-d * 43)
    val += sat((n + 0.29 * f - 0.95) * 1.4) * 32
    val -= sat((n + f * 0.4 + 0.32 * grit - 1.7) * 2.1) * 89
    rock = image(paint([114, 100, 87], val))
    p = ImageDraw.Draw(rock)
    for i in range(1056):
        x, y = rng.uniform(0, W, 2)
        r = 0.2 + 3.4 * rng.uniform() ** 5
        p.ellipse((x - r, y - r, x + r, y + r + 1.2), (186, 156, 128))
        p.ellipse((x - r, y - r, x + r, y + r), (67, 48, 34))
    write("Concrete", rock)


def lumber():
    grid(1024, 128)
    atlas = Image.new("RGB", (1024, 1024))
    for i in range(6):
        board = timber(4.15, 0.51, [174, 137, 102] if i != 1 else [140, 107, 79], 3)
        board -= (np.exp(-np.minimum(V, 1 - V) * 37) * 37)[..., None]
        if i == 1:
            board -= np.exp(-V * 6)[..., None] * 32
        if i in (2, 3, 4):
            board += 30
        atlas.paste(image(board), (0, (7 - i) * 128))
    grid(256, 256)
    for j in range(4):
        radial = np.hypot(U - rng.uniform(0.13, 0.83), V - rng.uniform(-0.15, 0.41))
        vein = np.sin(117 * radial + fbm(4, 4) * 1.43)
        value = 11 * noise(W, H) + fbm(21, 12) * 6 + 22 * vein
        chip = paint([160, 124, 91], value)
        if j == 3:
            r = np.hypot(U - 0.5, V - 0.5)
            chip = paint(
                [71, 60, 48], noise(W, H) * 13 + np.exp(-abs(r - 0.41) * 40) * 62 + (V - 0.5) * 76
            )
            chip -= sat((0.053 - abs(U - 0.5 + (V - 0.5) * 0.32)) * 71)[..., None] * 66
        atlas.paste(image(chip), (256 * j, 0))
    write("Studs", atlas)


def main():
    wall = Image.new("RGB", (1664, 1704))
    for i in range(4):
        for rear in (0, 1):
            wall.paste(plywood(i, rear), (416 * i, 852 * rear))
    write("MarinePly", wall)
    lumber()
    stone()
    fines(0).save(DEST / "Dust.png")


main()
