"""Procedural Alpine hearth albedos. Each ring stone and log has an individual UV island."""

from pathlib import Path
import os
import sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hearth_flame import flame

DEST = Path(os.environ["TMPDIR"]) / "firepit_asset"
DEST.mkdir(exist_ok=True)
rng = np.random.default_rng(7116)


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


def granite():
    grid(448, 448)
    atlas = Image.new("RGB", (W * 4, H * 3))
    mineral = [
        (122, 115, 103),
        (103, 92, 80),
        (80, 76, 71),
        (133, 125, 114),
        (116, 103, 84),
        (110, 104, 97),
        (94, 88, 83),
        (118, 102, 85),
        (136, 129, 122),
        (97, 93, 87),
        (125, 109, 95),
        (108, 97, 87),
    ]
    for i, c in enumerate(mineral):
        fault = fbm(6, 5)
        ice = noise(265, 245)
        grit = noise(W, H)
        crystal = noise(98, 111)
        grain = grit * 21 + ice * 20 + 14 * crystal
        # Alternating masses of quartz and biotite, with coarse orange iron staining.
        main = fbm(8, 8, 4)
        vein_noise = fbm(5, 8, 5)
        value = grain + 11 * main + 10 * fault + 10 * noise(42, 52)
        mica = np.clip((-1.43 - crystal * 0.83 - 0.6 * ice - grit * 0.55) * 1.4, 0, 1)
        quart = np.clip((crystal * 0.74 + ice * 0.85 + grit * 0.5 - 1.31) * 2, 0, 1)
        grain += 18 * quart - 13 * mica
        rgb = paint(c, value)
        rgb = mix(rgb, paint([159, 117, 75], value * 0.76), 0.83 * vein_noise - 0.67 + grain * 0.008)
        # A band of broken quartz with a narrow split on the large front slab.
        if i == 8:
            q = U - 0.60 + 0.80 * (V - 0.13) + 0.007 * vein_noise + 0.003 * crystal + 0.001 * grit
            rgb = mix(rgb, paint([224, 198, 172], grain * 0.56 + main * 9), (0.038 - abs(q)) * 200)
            rgb -= np.exp(-abs(q - 0.022) * 435)[..., None] * 55
        for j in range(3):
            x = rng.uniform(0.08, 0.93)
            y = rng.uniform(0.08, 0.87)
            t = U - x + (V - y) * rng.uniform(-0.76, 0.78) + 0.008 * fault + 0.004 * main + 0.0015 * ice
            fall = np.exp(-(((V - y) * rng.uniform(4, 9)) ** 2))
            rgb += ((np.exp(-np.abs(t + 0.006) * 270) * 37 - 113 * np.exp(-np.abs(t) * 412)) * fall)[
                ..., None
            ]
        rgb = mix(rgb, paint([206, 200, 187], value * 0.29), quart * 0.81)
        rgb = mix(rgb, paint([42, 41, 41], value * 0.2), mica * 0.79)
        rgb *= (0.45 + 0.48 * np.clip(np.minimum(V, 1 - V) * 4.75, 0, 1))[..., None]
        # Directional unwrap: V<.5 is always the cold outside of each stone.
        soot = np.clip((V - 0.56) * 3.2 + 0.097 * main + 0.03 * fault, 0, 0.85)
        rgb = mix(rgb, paint([52, 48, 46], value * 0.51), soot)
        if i in (0, 3, 5, 8, 10):
            tip = {0: 0.69, 3: 0.34, 5: 0.58, 8: 0.29, 10: 0.62}[i]
            edge = (
                np.hypot((U - tip) / 0.24, (V - 0.335) / 0.123)
                + 0.21 * fault
                + 0.20 * grit
                + 0.18 * ice
            )
            rgb = mix(
                rgb,
                paint([218, 228, 236], 14 * ice + 9 * grit),
                np.clip((1 - edge) * 3.0, 0, 1) * np.clip((0.5 - V) * 15, 0, 1),
            )
        atlas.paste(image(rgb), (W * (i % 4), H * (2 - i // 4)))
    write("Granite", atlas)


def logwood():
    grid(512, 320)
    strips = Image.new("RGB", (W, 4 * H))
    for i in range(4):
        warped = V + 0.018 * fbm(3, 3, 3) + 0.005 * noise(11, 6)
        sx = U - 0.37 + (0.1 * i) % 1
        p = V - 0.60
        r = np.hypot(sx * 1.65, p)
        warped += p * 0.71 * np.exp(-r * r * 94)
        wood = fbm(6, 97, 3) * 17 + noise(W, H) * 13 + noise(28, 144) * 9 + fbm(6, 12) * 8
        wood += np.sin(364 * warped) * 11 + np.sin(95 * warped + noise(7, 12)) * 8
        wood -= np.exp(-r * r * 437) * 68 + np.maximum(0, noise(14, 84) - 0.82) * 48
        grain = paint([147, 104, 68], wood)
        bark = paint([99, 68, 45], wood - 30 * np.maximum(fbm(13, 30, 3) - 0.87, 0))
        rgb = mix(bark, grain, np.clip((0.237 - abs(V - 0.501)) * 154, 0, 1))
        scorch = fbm(6, 8)
        burnt = np.clip(1.47 * U + 0.24 * np.cos(V * 6.283) + 0.115 * scorch - 0.31, 0, 1)
        # Shrinkage checks running perpendicular to the original growth lines.
        u = (U + 0.0028 * fbm(9, 9, 4) + 0.012 * noise(3, 11)) * 11.7
        v = (V + 0.0037 * fbm(12, 10, 4) + 0.003 * noise(8, 7)) * 13
        a = np.abs(u - np.round(u))
        b = np.abs(v - np.round(v))
        seams = np.minimum(a * 1.42, b)
        hot = np.clip((U - 0.19) * 1.06 + 0.37 * fbm(8, 10, 4) + 0.3 * np.cos(6.283 * V), 0, 1)
        coal = paint(
            [48, 43, 41], 4 * wood / 11 + noise(84, 85) * 7 + scorch * 7 + 13 * np.sin(v * 6.283)
        )
        coal = mix(coal, paint([16, 11, 9], wood * 0.15), np.clip((0.14 - seams) * 15, 0, 1))
        coal += np.clip((0.09 - seams) * 16, 0, 1)[..., None] * hot[..., None] * [238, 63, 6]
        coal += np.exp(-seams * 8)[..., None] * hot[..., None] * [62, 21, 0]
        rgb = mix(rgb, coal, np.clip((burnt - 0.3) * 9, 0, 1))
        rgb += np.maximum(0, U - 0.47)[..., None] * [103, 29, 4]
        strips.paste(image(rgb), (0, (3 - i) * H))
    write("Fir", strips)
    grid(256, 256)
    ends = Image.new("RGB", (2 * W, 2 * H))
    for i in range(4):
        x, y = U - 0.5 + rng.uniform(-0.083, 0.083), V - 0.5 + rng.uniform(-0.04, 0.04)
        r = np.hypot(x, y) + 0.006 * fbm(4, 4, 4)
        theta = np.arctan2(x, y)
        rings = r * 197 + 1.02 * np.sin(52 * r) + 0.2 * noise(44, 40)
        val = 10 * noise(W, H) + 7 * fbm(14, 16) + 9 * np.sin(428 * r)
        val -= np.exp(-r * 27) * 42 + 54 * np.clip((np.sin(rings) - 0.37) * 2, 0, 1)
        for j in range(6):
            split = abs(np.sin(theta - rng.uniform(-3.14, 3.14)) + 0.014 * fbm(8, 7, 4))
            val -= (
                np.clip((0.033 - split) * 55, 0, 1)
                * np.clip((r - rng.uniform(0.04, 0.38)) * 20, 0, 1)
                * 99
            )
        rgb = paint([162, 119, 84], val)
        rgb = mix(
            rgb,
            paint([60, 40, 24], val * 0.55),
            (np.hypot(U - 0.5, V - 0.5) + 0.007 * noise(32, 45) - 0.359) * 39,
        )
        ends.paste(image(rgb), ((i % 2) * W, (1 - i // 2) * H))
    write("Heartwood", ends)


def ashbed():
    grid(896, 896)
    x, y = U - 0.5, V - 0.5
    r = np.hypot(x, y)
    dust = noise(W, H) * 12 + noise(327, 321) * 9
    char = fbm(38, 34, 4)
    powder = fbm(16, 18, 5)
    val = dust + 10 * char + 6 * powder
    rgb = mix(
        paint([59, 54, 53], val), paint([115, 109, 104], val * 0.69), 0.49 * powder + 0.37 * char + 0.42
    )
    rgb *= np.clip(1.47 - 2.15 * r, 0.47, 1)[..., None]
    heat = np.clip(1.15 - 4.6 * r + 0.108 * powder, 0, 1)
    rgb += heat[..., None] * [108, 24, -12]
    im = image(rgb)
    d = ImageDraw.Draw(im)
    # Brittle ash platelets, charcoal fragments and incandescent cracks of different scales.
    for i in range(5200):
        x, y = rng.uniform(0, W, 2)
        t = rng.uniform(-3.14, 3.14)
        direction = np.array([np.cos(t), np.sin(t)])
        length = rng.uniform(1.1, 6.0) * (2.2 if i < 480 else 1)
        p = np.array([x, y])
        q = p + length * direction
        h = length * rng.uniform(0.13, 0.59) * direction[::-1] * [1, -1]
        shape = [tuple(a) for a in [p - h * 0.47, q - h, q + h * 0.54, p + h]]
        g = int(rng.choice([20, 33, 41, 63, 71, 147, 166]))
        d.polygon(shape, (g + 3, g, g))
    for i in range(148):
        x, y = rng.normal(0.5, 0.104, 2) * W
        theta = rng.uniform(0, 6.28)
        pts = [(x, y)]
        for j in range(5):
            theta += rng.uniform(-1.15, 1.15)
            x += np.cos(theta) * 6
            y += np.sin(theta) * 6
            pts.append((x, y))
        d.line(pts, (94, 24, 7), width=5)
        d.line(pts, (244, 79, 13), width=2)
        d.line(pts[1:3], (255, 154, 42), width=1)
    write("Ash", im)
    grid(384, 384)
    grit = noise(W, H) * 13 + noise(187, 199) * 12 + 11 * fbm(12, 9)
    rgb = paint([56, 50, 48], grit)
    rgb += np.clip(fbm(6, 6) - 1.15, 0, 1)[..., None] * [35, 34, 34]
    rgb += (
        np.exp(-np.abs(fbm(5, 7)) * 12)[..., None]
        * [91, 14, 0]
        * np.clip(noise(11, 10), 0, 1)[..., None]
    )
    write("Scoria", image(rgb))
    write("Snow", image(paint([229, 235, 242], grit * 0.44 + fbm(7, 7, 3) * 4)))


def tongues():
    # 64x64 islands with a six texel guard band. The corner centres carry the capture's exact bytes.
    dst = Image.new("RGBA", (640, 576))
    v, u = np.mgrid[:64, :64].astype("f")
    u = (u - 6) / 51
    v = (v - 6) / 51
    for i, face in enumerate(flame()):
        a, b, c = np.asarray([rgb for _, rgb in face], dtype="f")
        rgb = a + (b - a) * u[..., None] + (c - a) * v[..., None]
        # Sample the same curling vertical filaments on both sides of every triangle boundary.
        # This changes only opacity. XYZ, index order and the sRGB anchors stay those of the capture.
        a, b, c = np.asarray([pt for pt, _ in face], dtype="f")
        x, y, z = np.moveaxis(a + (b - a) * u[..., None] + (c - a) * v[..., None], 2, 0)
        k = i // 30
        h = (z - [0.18, 0.18, 0.16][k]) / [0.88, 0.6, 0.44][k]
        x = (x - [-0.04, 0.09, -0.1][k]) / [0.15, 0.11, 0.09][k]
        y = (y - [-0.03, 0.03, 0.09][k]) / [0.15, 0.11, 0.09][k]
        a = (
            1.5 * x
            + 0.62 * y
            + 0.39 * np.sin(h * 12 + k + 1.8 * y)
            + 0.13 * np.sin(23 * h + 3 * x)
            + 0.05 * np.sin(57 * h + 3 * x)
        )
        b = 1.29 * y - 0.34 * x + 0.38 * np.sin(h * 11 + k + 1.3 * x) + 0.12 * np.sin(21 * h + 2 * y)
        ribbon = (
            np.sin(5 * a + 2 * b + 1.3 * k)
            + 0.57 * np.sin(6 * b + 1.2 * a + 4 * h)
            + 0.31 * np.cos(11 * a + 4 * h)
        )
        fine = np.sin(12 * b + 5 * a + 7 * h) * np.cos(4 * a - 2 * h)
        opacity = (0.123 + 0.69 * np.clip(0.42 + 0.54 * ribbon + 0.24 * fine, 0, 1) ** 2) * np.clip(
            (1.075 - h) * 2.36, 0, 1
        )
        opacity += 0.28 * np.exp(-(((h - 0.20) / 0.22) ** 2))
        layer = image(np.rint(rgb))
        layer.putalpha(image(np.clip(255 * opacity, 0, 255)))
        dst.paste(layer, (i % 10 * 64, i // 10 * 64))
    dst.save(DEST / "Flame.png")


granite()
logwood()
ashbed()
tongues()
