"""Embedded material charts for the construction barrier."""

from pathlib import Path
import os
import numpy as np
from PIL import Image, ImageDraw

DEST = Path(os.environ["TMPDIR"]) / "barrier_asset"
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


def dist(x, y, w, h, r):
    dx = abs(x) - w + r
    dy = abs(y) - h + r
    return np.hypot(np.maximum(0, dx), np.maximum(0, dy)) + np.minimum(np.maximum(dx, dy), 0) - r


def smooth(x):
    return np.clip(x, 0, 1)


def tank(red, end=False):
    grid(768, 832)
    x = (U - 0.5) * (0.62 if end else 0.95)
    y = V * 1.04
    mid = np.minimum(U, 1 - U)
    g = noise(W, H)
    flakes = fbm(97, 118, 4)
    wash = fbm(17, 21, 5)
    haze = fbm(5, 6)
    n = fbm(35, 43, 4)
    f = g * 5.2 + flakes * 2.75 + wash * 2.5 + haze * 2.4
    rgb = paint([174, 38, 13] if red else [205, 195, 184], f)
    # Mould release stripe, perimeter rolloff and the injection seam.
    rgb *= 1 - (np.exp(-mid * 69) * 0.29)[..., None]
    rgb += (
        (np.exp(-abs(V - 0.952) * 41) * 13 + np.exp(-abs(mid - 0.024) * 82) * 12)
        - np.exp(-abs(x) * 460) * 17
    )[..., None]
    rgb += np.exp(-abs(x + 0.003) * 513)[..., None] * 12
    if not end:
        # Moulded frame and the adhesive edge of the microprismatic sheet.
        edge = dist(x, y - 0.747, 0.399, 0.116, 0.034)
        lens = dist(x, y - 0.747, 0.369, 0.089, 0.013)
        rgb += (-np.exp(-abs(edge) * 116) * 61 + np.exp(-abs(edge - 0.009) * 205) * 38)[..., None]
        rgb *= 1 - 0.21 * smooth(-edge * 190)[..., None]
        cell = 7 * np.cos(U * 543) * np.cos(V * 611) + 5 * np.sin(V * 467 + U * 178)
        reflective = paint(
            [184, 178, 172] if red else [146, 8, 9],
            cell + g * 7 + 3 * wash - np.exp(-abs(lens) * 82) * 47,
        )
        rgb = mix(rgb, reflective, smooth(-lens * 571))
        # Dark inset handle scallops with a light burnished lower lip.
        dh = dist(abs(x) - 0.198, y - 0.514, 0.159, 0.054, 0.045)
        df = dist(abs(x) - 0.222, y - 0.134, 0.127 - 0.014 * (y - 0.134), 0.074, 0.024)
        for d, z, sy in ((dh, y - 0.514, 0.054), (df, y - 0.134, 0.074)):
            light = 29 - 75 * np.clip(z / sy, -1, 1)
            rgb += (np.exp(-abs(d - 0.005) * 178) * light - np.exp(-abs(d + 0.009) * 112) * 45)[
                ..., None
            ]
            core = paint(
                ([132, 32, 16] if red else [152, 137, 121]) if d is dh else [33, 29, 26],
                f * 0.8 - 31 * z / sy - 62 * np.exp(-abs(d) * 69),
            )
            rgb = mix(rgb, core, smooth(-d * 692))
        aperture = np.hypot(abs(x) - 0.397, y - 0.936)
        rgb += (-99 * np.exp(-abs(aperture - 0.02) * 256) + 26 * np.exp(-abs(aperture - 0.028) * 231))[
            ..., None
        ]
        rgb = mix(rgb, paint([32, 23, 20], f), smooth((0.019 - aperture) * 1197))
        rgb += np.exp(-np.hypot(abs(x) - 0.399, y - 0.941) * 348)[..., None] * 141
    else:
        if not red:
            for h, w, sy in ((0.403, 0.105, 0.089), (0.783, 0.087, 0.075)):
                d = dist(x, y - h, w, sy, 0.023)
                rgb += (37 * np.exp(-abs(d - 0.008) * 184) - np.exp(-abs(d + 0.006) * 113) * 38)[
                    ..., None
                ]
                rgb = mix(
                    rgb,
                    paint([158, 141, 126], f - 19 * (y - h) / sy - 19 * np.exp(-abs(d) * 67)),
                    smooth(-d * 343),
                )
        else:
            rgb += np.exp(-abs(x + 0.005) * 351)[..., None] * 24
    # Splash and drying marks from the low toe upward.
    mud = fbm(14, 11, 5) * 0.024 + fbm(92, 62, 3) * 0.012 + flakes * 0.015
    boundary = 0.084 + 0.023 * np.sin(18 * U) + mud
    splatter = smooth((n * 0.49 + flakes * 0.34 + wash * 0.21 + g * 0.21 - 1.26 - y * 1.9) * 4.9)
    wet = smooth((boundary - y) * 74) + splatter + smooth((0.148 - y) * 8) * 0.17
    dry = paint([92, 70, 53], 12 * g + 10 * n + 7 * wash + 11 * flakes)
    dry += smooth((flakes - 0.76) * 1.4)[..., None] * 21
    rgb = mix(rgb, dry, wet)
    rgb = mix(
        rgb,
        paint([100, 69, 42], f),
        smooth((wash * 0.71 + flakes * 0.51 + n * 0.3 + g * 0.18 - 2.38) * 2.5) * 0.74,
    )
    rgb *= 1 - (np.exp(-y * 57) * 0.46)[..., None]
    if end:
        # Unoccupied border of the end chart stores the two semicircular barrel surfaces.
        # The joining flange projects into the shadow at the root of the hinge.
        t = (U - 0.008) / 0.118
        fold = np.clip(0.18 + 0.65 * np.sin(np.pi * t) ** 2, 0.0, 1.0)
        hinge = paint([149, 41, 21] if red else [184, 174, 161], f + 36 * np.exp(-abs(t - 0.29) * 22))
        hinge *= fold[..., None]
        hinge += np.exp(-abs(t - 0.34) * 51)[..., None] * 39
        hinge = mix(hinge, dry * 0.68, smooth((0.504 - V + 0.022 * n) * 19))
        mask = (U < 0.135) & (V > 0.41)
        rgb = mix(rgb, hinge, mask)
    im = image(rgb)
    brush = ImageDraw.Draw(im, "RGBA")
    for _ in range(96):
        x0, y0 = rng.uniform(0, W), rng.uniform(0, H)
        l = rng.uniform(3, 62)
        dx = rng.uniform(-0.55, 0.55) * l
        pts = [(x0, y0), (x0 + l * 0.77, y0 + 0.69 * dx), (x0 + l, y0 + dx + 1)]
        brush.line(
            pts, fill=(42, 35, 31, int(rng.uniform(53, 161))), width=int(rng.choice([1, 1, 1, 2]))
        )
        brush.line([(x, y + 1.36) for x, y in pts], fill=(255, 240, 211, 105))
    return im


for idx, name in enumerate(("Vermilion", "Chalk")):
    atlas = Image.new("RGB", (1536, 1664))
    for j in range(4):
        atlas.paste(tank(idx == 0), (j % 2 * 768, (1 - j // 2) * 832))
    write(name, atlas)
ends = Image.new("RGB", (1536, 832))
for j in range(2):
    ends.paste(tank(j == 0, True), (768 * j, 0))
write("Ends", ends)
grid(384, 128)
parts = Image.new("RGB", (384, 512))
for j, c in enumerate(([33, 30, 28], [213, 112, 3], [102, 95, 87], [43, 35, 27])):
    f = 7 * noise(W, H) + 5 * fbm(8, 4, 4)
    if j == 1:
        f += 14 * np.cos(191 * U) + 6 * np.sin(76 * V) + 33 * np.exp(-abs(V - 0.83) * 24)
    elif j == 0:
        f += 10 * np.cos(51 * U) + 13 * np.sin(2 * np.pi * V)
    elif j == 2:
        f += 47 * np.sin(2 * np.pi * V)
    else:
        f += 11 * noise(99, 19)
    parts.paste(image(paint(c, f)), (0, (3 - j) * 128))
write("Fittings", parts)
