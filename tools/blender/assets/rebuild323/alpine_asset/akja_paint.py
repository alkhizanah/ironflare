"""Albedo swatches painted from scratch in sRGB for a mountain rescue akja.
The reference sheet is a design cue only. UV charts follow the actual components.
"""

from pathlib import Path
from os import environ
from PIL import Image, ImageDraw
import numpy as np

out = Path(environ["TMPDIR"]) / "alpine_asset_akja"
out.mkdir(exist_ok=True)
R = np.random.default_rng(1402)


def setup(w, h):
    global W, H, U, V
    W, H = w, h
    V, U = np.mgrid[:h, :w].astype("f")
    U = (U + 0.5) / w
    V = 1 - (V + 0.5) / h


def noise(w, h=None):
    h = h or w
    buf = R.standard_normal((h, w)).astype("f")
    return np.asarray(
        Image.fromarray(np.pad(buf, 2, mode="wrap")).transform(
            (W, H), Image.Transform.AFFINE, (w / W, 0, 2, 0, h / H, 2), Image.Resampling.BICUBIC
        )
    )


def fBm(w, h):
    return sum(noise(w * 2**i, h * 2**i) * 0.69**i for i in range(5))


def paint(c, g):
    return np.array(c, dtype="f") + g[..., None]


def mix(a, b, f):
    return a + (b - a) * np.clip(f, 0, 1)[..., None]


def save(name, img):
    if not isinstance(img, Image.Image):
        img = Image.fromarray(np.clip(img, 0, 255).astype("uint8"))
    img.save(out / (name + ".jpg"), quality=95, subsampling=0)


def orange():
    # The complete hull strip unwraps from the aft left radius. V stations correspond to the mould profile.
    setup(2048, 384)
    grit = noise(W, H)
    haze = fBm(22, 4)
    scour = fBm(160, 27)
    drag = noise(48, 120)
    smut = (0.74 - V) * (0.83 + noise(32, 7) * 0.25)
    base = paint([202, 75, 26], haze * 5 + grit * 6 + drag * 2.7 + scour * 2.7)
    base = mix(base, paint([106, 44, 18], haze * 7), smut * 0.34)
    # Embedded grit, chipped edge paint and fine score marks.
    exposed = np.exp(-(((V - 0.55) / 0.026) ** 2)) + np.exp(-(((V - 0.12) / 0.12) ** 2)) * 0.65
    chip = scour * 0.67 + grit * 0.47 + noise(552, 58) * 0.35 + exposed * 0.45 - 2.04
    base = mix(base, paint([61, 44, 31], grit * 9), chip * 2)
    base = mix(base, paint([237, 196, 152], grit * 16), np.roll(chip, 2, axis=0) * 0.67)
    for y, dark, thickness in [
        (0.47, 51, 0.025),
        (0.52, -19, 0.018),
        (0.562, -14, 0.019),
        (0.72, 21, 0.012),
        (0.994, 48, 0.14),
    ]:
        base -= dark * np.exp(-(((V - y) / thickness) ** 2))[..., None]

    fleck = 0.048 - abs(V - 0.647) + noise(23, 2) * 0.035 + scour * 0.017 + grit * 0.016
    edge = np.minimum(np.minimum(V - 0.565, 0.732 - V), fleck)
    base = mix(base, paint([226, 233, 240], scour * 4 + grit * 4), edge * 97)
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(1100):
        x = R.integers(W)
        y = R.integers(H)
        if 0.55 < 1 - y / H < 0.74:
            continue
        l = R.uniform(1, 17)
        s = R.uniform(-1.6, 1.6)
        d.line(
            [(x, y), (x + l * s * 0.58, y + l)],
            fill=(65, 33, 22, int(R.uniform(25, 127))),
            width=int(R.choice([1, 1, 2, 3])),
        )
        if i % 5 == 0:
            d.line([(x + 1, y), (x + 1 + l * s * 0.58, y + l)], fill=(255, 206, 169, 69))
    save("Rescue enamel", im)


def cushion():
    setup(512, 1024)
    x = (U - 0.5) * 0.733
    y = (V - 0.5) * 1.597
    dx = np.abs(x) - 0.195
    dy = np.abs(y) - 0.616
    dist = 0.166 - (np.hypot(dx.clip(0), dy.clip(0)) + np.minimum(0, np.maximum(dx, dy)))
    f = fBm(6, 12)
    g = noise(W, H)
    cords = (
        np.sin(U * 435 + f * 0.53) * np.cos(V * 935 + f * 0.31) * 25
        + np.sin(U * 1416) * 5
        + np.sin(V * 2824) * 4
    )
    tuft = 22 * np.exp(-(((dist - 0.018) / 0.004) ** 2)) - 29 * np.exp(-(((dist - 0.029) / 0.005) ** 2))
    seam = np.exp(-(((dist - 0.041) / 0.0017) ** 2)) * ((np.sin(x * 416 + y * 416) > 0) * 42)
    crease = np.exp(-dist.clip(0) * 14) * np.minimum(0, noise(24, 67) + 0.33) * 35
    shade = -48 * np.exp(-dist.clip(0) * 31) - sum(
        52 * np.exp(-(((y - yy) / 0.065) ** 4)) for yy in [-0.29, 0.29]
    )
    save("Sewn canvas", paint([144, 62, 42], tuft + seam + shade + crease + cords + g * 10 + f * 4))


def hardware():
    setup(1024, 512)
    g = noise(W, H)
    f = fBm(14, 7)
    abrasion = fBm(83, 42)
    # The bottom quarter is the length of a runner. The top row holds the struts, drawbar and clasps.
    raw = paint([45, 46, 49], g * 5 + f * 3 + abrasion * 2)
    rust = paint([126, 87, 54], g * 10 + abrasion * 6)
    raw = mix(raw, rust, (abrasion + 0.42 * g - 2.6) * 1.4)
    base = raw.copy()
    v = V * 4
    base += (
        (np.exp(-(((v - 0.1) / 0.049) ** 2)) * 29 + np.exp(-(((v - 0.91) / 0.063) ** 2)) * 12) * (v < 1)
    )[..., None]
    salt = abrasion + noise(33, 8) * 0.61 + g * 0.8 + 0.98 - v * 2.73 - 2.06
    base = mix(base, paint([191, 202, 207], g * 12), salt * 0.83)
    base = mix(
        base,
        paint([168, 157, 142], g * 7 + 4 * f + noise(7, 264) * 4),
        ((U > 0.48) & (V > 0.31)).astype("f"),
    )
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im, "RGBA")

    def rect(x1, y1, x2, y2, c, r=0):
        d.rounded_rectangle((x1, y1, x2, y2), r, fill=c)

    def bolt(x, y, r):
        for off, t, c in [
            (3, r + 3, (11, 11, 15, 247)),
            (0, r, (127, 108, 87)),
            (-1, r - 3, (102, 91, 79)),
            (-4, r // 2, (177, 160, 128)),
        ]:
            d.ellipse((x - t, y - t + off, x + t, y + t + off), fill=c)

    # Paired countersunk bolts on the uprights.
    for x in [54, 139]:
        bolt(x, 156, 16)
    d.line([(10, 28), (182, 28)], fill=(10, 10, 10, 160), width=10)
    for x in [290, 391]:
        bolt(x, 91, 22)
    # Webbing keeper folded over a nickel anchor, recessed latch and double pass at the buckle.
    rect(528, 18, 765, 183, (39, 35, 30), 12)
    rect(540, 25, 753, 165, (110, 103, 95), 9)
    rect(546, 32, 747, 149, (55, 53, 51), 8)
    rect(525, 127, 765, 180, (165, 154, 141), 5)
    rect(529, 127, 762, 135, (236, 223, 200), 2)
    rect(793, 18, 1009, 183, (77, 74, 69), 16)
    rect(795, 12, 1007, 169, (186, 177, 159), 14)
    rect(817, 28, 985, 151, (28, 26, 27), 8)
    rect(821, 26, 983, 149, (43, 43, 45), 5)
    rect(809, 73, 993, 110, (86, 80, 73), 5)
    rect(808, 67, 994, 98, (214, 205, 183), 5)
    rect(808, 67, 994, 74, (238, 231, 217), 2)
    save("Forged steel", im)


def webbing():
    setup(1024, 128)
    g = noise(W, H)
    f = fBm(23, 4)
    thread = np.cos(U * 1012) * np.sin(V * 140) * 8 + np.cos(V * 196) * 4
    col = paint([48, 47, 49], g * 5 + f * 1.9 + thread)
    hem = np.minimum(V, 1 - V)
    col += (-17 * np.exp(-hem * 23) + 10 * np.exp(-(((hem - 0.044) / 0.024) ** 2)))[..., None]
    stitches = (np.sin(U * 730) > 0.1) & (abs(hem - 0.117) < 0.021)
    col += stitches[..., None] * 56
    for k in [0.289, 0.71]:
        dx = abs(U - k) * 10
        dy = abs(V - 0.5)
        st = (
            ((abs(dx - 0.32) < 0.014) | (abs(dy - 0.32) < 0.015) | (abs(dx - dy) < 0.022))
            & (dx < 0.34)
            & (dy < 0.34)
        )
        col += np.where(st, np.where(np.sin((dx + dy) * 67) > 0, -23, 17), 0)[..., None]
    save("Woven retention", col)


orange()
cushion()
hardware()
webbing()
