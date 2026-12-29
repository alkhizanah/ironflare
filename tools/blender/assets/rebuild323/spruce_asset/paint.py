"""Original spruce sprays, drawn twig by twig. Image columns map to folded branch halves."""

from pathlib import Path
import math
import random
import os
import numpy as np
from PIL import Image, ImageDraw

D = Path(os.environ["TMPDIR"]) / "spruce_asset_036"
D.mkdir(exist_ok=True)
rng = np.random.default_rng(3602)


def noise(w, h, W=512, H=512):
    p = Image.fromarray(rng.normal(size=(h, w)).astype("f"))
    return np.asarray(p.resize((W, H), Image.Resampling.BICUBIC))


def bark():
    h, w = 1024, 512
    y, x = np.mgrid[:h, :w].astype("f")

    def n(a, b):
        return noise(a, b, w, h)

    ridges = n(51, 26) + 0.62 * n(96, 43) + 0.36 * n(142, 127) + 0.19 * n(512, 512)
    gouge = np.maximum(0, ridges - 0.35)
    splits = n(130, 19)
    base = 1 + 0.16 * split_clip(splits) + 0.11 * n(84, 48) + 0.08 * n(505, 788) + 0.08 * n(11, 4)
    base += 0.3 * (np.roll(gouge, 1, 1) - np.roll(gouge, -1, 1)) - 0.24 * gouge
    base -= 0.26 * np.maximum(0, n(43, 11) - 0.79) + 0.08 * np.sin(x * 0.13 + n(7, 5))
    hue = np.clip(0.38 * n(22, 13) + 0.26 * n(67, 43) + 0.24 * gouge + 0.1, 0, 1)
    a = base[:, :, None] * (np.float32([111, 88, 61]) + hue[:, :, None] * [14, 24, 33])
    Image.fromarray(np.clip(a, 1, 255).astype("uint8")).save(D / "bark.jpg", quality=89, subsampling=0)


def split_clip(q):
    return np.clip(q, -2, 2)


def spray(cell):
    rr = random.Random(5037 + cell * 149)
    u = rr.uniform
    S = 2
    layer = Image.new("RGBA", (512 * S, 512 * S))
    brush = ImageDraw.Draw(layer)

    def col(c, q):
        return tuple(max(2, min(255, int(v * q))) for v in c) + (255,)

    def line(p, q, c, b):
        brush.line([tuple(round(v * S) for v in a) for a in (p, q)], fill=c, width=max(1, round(b * S)))

    def disc(p, r, c, h=1):
        x, y = p
        brush.ellipse(((x - r) * S, (y - r * h) * S, (x + r) * S, (y + r * h) * S), fill=c)

    def lerp(p, q, t):
        return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)

    def offset(p, d, t):
        return (p[0] + d * math.cos(t), p[1] + d * math.sin(t))

    def plume(p, q, scale, b):
        a = math.atan2(q[1] - p[1], q[0] - p[0])
        L = math.dist(p, q)
        line(p, q, col((44, 41, 28), b), 4.1 * scale)
        for j in range(int(L * 1.75)):
            k = u(0, 1)
            t = lerp(p, q, k)
            f = scale * (1 - 0.45 * k**4)
            d = u(5.2, 16.5) * f
            ang = a + (-1 if j % 2 else 1) * u(0.4, 1.67)
            tip = offset(t, d, ang)
            color = col((47, 55, 30) if j % 4 else (40, 51, 35), b * u(0.58, 1.41) * (0.97 + 0.27 * k))
            line(t, tip, color, u(1.45, 3.35) * f)
            if j % 3 == 1:
                line(lerp(t, tip, 0.75), tip, col((70, 78, 43), b * u(0.67, 1.29)), 1.2 * f)
        for j in range(14):
            line(
                q,
                offset(q, scale * u(3, 10), a + u(-1.2, 1.2)),
                col((66, 74, 46), b * u(0.62, 1.27)),
                1.8 * scale,
            )

    snowy = (0.72, 0.56, 0, 0, 0.38, 0.19, 0, 0.09)[cell]
    young = cell >= 6
    skeleton = []
    for sign in (-1, 1):
        count = rr.randrange(8, 12) if not young else 7
        for j in range(count):
            t = 0.068 + 0.823 * (j + u(-0.32, 0.32)) / count
            p = (256, 503 - 469 * t)
            w = min(228, ((0.74 + 0.41 * math.sin(t * math.pi)) * u(159, 226)) * (1 - 0.54 * t * t))
            length = min(480 * (1 - t) - 17, u(62, 149) * (1 - 0.29 * t))
            q = (256 + sign * w, p[1] - length)
            a = math.atan2(-length, sign * w)
            mid = (256 + sign * w * 0.54, p[1] - length * u(0.41, 0.71))
            brightness = u(0.69, 1.09) * (1.1 if young else 1)
            scale = u(0.9, 1.28) * (1.24 if young else 1)
            line(p, mid, col((51, 39, 24), brightness), 8.5)
            line(mid, q, col((58, 49, 31), brightness), 4)
            for k in range(rr.randint(8, 13)):
                s = u(0.08, 0.89)
                b = lerp(p, mid, 2 * s) if s < 0.5 else lerp(mid, q, 2 * s - 1)
                tip = offset(b, u(32, 87) * (1 - 0.47 * s), a + (-1 if k % 2 else 1) * u(0.35, 1.25))
                tip = (min(486, max(26, tip[0])), min(482, max(28, tip[1])))
                plume(b, tip, scale, brightness * u(0.76, 1.08))
            plume(p, mid, scale, brightness * 0.86)
            plume(mid, q, scale, brightness * 1.04)
            skeleton.append((p, mid, q))
    line((256, 508), (256, 34), col((62, 46, 28), 1), 9)
    for i in range(13):
        h = i / 13
        plume((256, 491 - h * 427), (256 + u(-18, 18), 444 - h * 427 + 18 * h), u(1, 1.32), u(0.88, 1.13))

    # Overlapping hummocks run along the top ridge, with gaps across lighter spurs.
    def cap(p, q, r, b):
        caps = []
        for i in range(26):
            t = i / 26
            k = lerp(p, q, t)
            size = (1 - 0.62 * t) * r * u(0.56, 1.17)
            disc((k[0], k[1] + size * 0.48), size * 1.1, col((123, 138, 156), b * u(0.87, 1.08)), 0.87)
            caps.append(((k[0] + u(-3, 3), k[1]), size, col((198, 206, 221), b * u(0.95, 1.06)), 0.92))
        for c in caps:
            disc(*c)

    pre_snow = layer.copy()
    if snowy:
        for p, m, q in skeleton:
            if rr.random() < snowy * 0.92:
                cap(p, lerp(m, q, u(-0.68, 0.04)), u(8, 16), u(0.85, 1.04))
        for j in range(9):
            if rr.random() < snowy * 1.12:
                y = 479 - j * 48 + u(-9, 8)
                cap((256, y), (256 + u(-5, 5), y - u(41, 85)), u(9, 20), u(0.9, 1.08))
    # Fracture the loading along the contour of each twig. Perlin-scale
    # variation leaves a scalloped lower edge with occasional exposed needles.
    if snowy:
        before = np.array(pre_snow)
        after = np.array(layer)
        yy, xx = np.mgrid[:1024, :1024]
        dx = noise(15, 13, 1024, 1024) * 10 + noise(58, 61, 1024, 1024) * 3.6
        dy = noise(17, 13, 1024, 1024) * 10 + noise(46, 49, 1024, 1024) * 3.6
        coord = (np.clip(yy + dy, 0, 1023).astype(int), np.clip(xx + dx, 0, 1023).astype(int))
        powder = after[coord]
        mask = (powder[:, :, 2] > 86) & (noise(90, 81, 1024, 1024) < 1.49)
        before[mask] = powder[mask]
        layer = Image.fromarray(before)
        brush = ImageDraw.Draw(layer)
    # Reserve a small gutter. Keep an unbroken center twig at the insertion point.
    line((256, 508), (256, 498), col((54, 42, 27), 1), 9)
    layer = layer.resize((512, 512), Image.Resampling.LANCZOS)
    a = np.asarray(layer).copy()
    a[:5, :, 3] = a[-3:, :, 3] = a[:, :5, 3] = a[:, -5:, 3] = 0
    a[:, :, :3] = np.clip(
        a[:, :, :3].astype("f") * (1 + 0.071 * noise(88, 87) + 0.062 * noise(417, 483))[:, :, None],
        1,
        255,
    )
    body = a[:, :, 2].astype(float) < 96
    a[:, :, :3] = np.clip(
        a[:, :, :3] * np.where(body[:, :, None], [1.62, 1.46, 1.86], [1.17, 1.157, 1.14]), 1, 255
    )
    # Extend the nearest opaque color into transparent texels for filtered mips.
    good = a[:, :, 3] >= 32
    for _ in range(10):
        for axis, delta in ((0, 1), (1, -1), (0, -1), (1, 1)):
            extend = (~good) & np.roll(good, delta, axis)
            a[extend, :3] = np.roll(a[:, :, :3], delta, axis)[extend]
            good |= extend
    a[~good, :3] = [43, 51, 30]
    return Image.fromarray(a)


if __name__ == "__main__":
    bark()
    atlas = Image.new("RGBA", (2048, 1024))
    for i in range(8):
        atlas.paste(spray(i), (512 * (i % 4), 512 * (i // 4)))
    atlas.save(D / "sprays.png", compress_level=6)
