"""Silver fir boughs, winter pine. Shares the larch plate algorithm. No photography or reference samples are embedded."""

import math
import os
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

TMP = Path(os.environ["TMPDIR"]) / "if-pine027-asset"
TMP.mkdir(exist_ok=True)
atlas = Image.new("RGBA", (2048, 2048), (85, 94, 49, 0))
rng = np.random.default_rng(270617)


def bark():
    # Interlocking plates separate along older ochre phloem. Several fracture
    # scales are required to carry the pattern down to a 14-pixel-wide trunk.
    w, h = 512, 2048

    def grain(i, j):
        m = rng.normal(size=(j, i)).astype("f")
        return np.asarray(Image.fromarray(m).resize((w, h), Image.Resampling.BICUBIC))

    def tint(a, b, f):
        return a + (np.float32(b) - a) * np.clip(f, 0, 1)[..., None]

    fy, fx = np.mgrid[:h, :w].astype("f")
    x = fx / w
    y = fy / h
    rough = grain(330, 500)
    grit = grain(w, h)
    a = x + 0.014 * grain(12, 9) + 0.004 * grain(55, 68) + 0.0018 * rough
    b = y + 0.006 * grain(19, 44) + 0.0021 * grain(56, 109) + 0.001 * grit

    def plates(nx, ny):
        cell = rng.uniform(0.08, 0.92, (ny + 8, nx + 8, 3)).astype("f")
        u = a * nx
        v = b * ny
        i = np.floor(u).astype(int)
        j = np.floor(v).astype(int)
        d = np.zeros_like(u) + 10
        e = d.copy()
        shade = d.copy()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                q = cell[(j + dj) % ny, (i + di) % nx]
                d2 = ((u - (i + di + q[..., 0])) ** 2 + (v - (j + dj + q[..., 1])) ** 2) ** 0.5
                e = np.minimum(e, np.maximum(d2, d))
                shade = np.where(d2 < d, q[..., 2], shade)
                d = np.minimum(d, d2)
        return np.float32(e - d), shade.astype("f")

    cracks, age = plates(15, 31)
    checks, chip = plates(41, 71)
    base = tint(
        np.float32([121, 101, 89]), (193, 177, 162), 0.22 + 0.56 * age + 0.2 * chip + 0.17 * grain(41, 78)
    )
    base = tint(base, (200, 120, 63), 1.1 - 0.89 * age + grain(8, 15) * 0.41 - cracks * 2.8)
    base = tint(base, (88, 56, 37), 1.34 - 10.3 * cracks)
    base = tint(base, (49, 37, 32), 0.98 - cracks * 21 + 0.19 * grain(39, 54))
    dy, dx = np.gradient(np.minimum(cracks, 0.18))
    light = 1 + np.clip((dy - dx) * 3, -0.36, 0.44) + 0.126 * grit + 0.094 * rough - 0.24 * (checks < 0.066)
    light += 0.095 * grain(101, 207) + 0.09 * grain(27, 19)
    base *= light[..., None]
    base = tint(base, (206, 202, 173), 0.92 * grain(25, 47) + 0.45 * rough - 1.58)
    base = tint(
        base, (86, 75, 66), 0.62 * grain(28, 41) + 0.18 * grit + np.maximum(0, (y - 0.933) * 14) - 1.39
    )
    # Subtle branchwood strip has smaller, smoother flaking than the bole.
    base[:, 398:, :] = 0.65 * base[:, 398:, :] + 0.35 * np.float32([123, 69, 41])
    base *= np.float32([0.812, 0.841, 0.902])
    base[:, 398:, :] *= 0.89
    base = tint(base, (83, 75, 57), np.clip((y - 0.881) * 7.5, 0, 0.83) * (0.86 + 0.32 * rough))
    return Image.fromarray(np.uint8(np.clip(base, 0, 255))).convert("RGBA")


def spray(slot):
    """Low underside, green sunlit, partial dusting or heavy settled snow."""
    R = random.Random(slot * 181 + 263)
    u = R.uniform
    S = 2
    raw = Image.new("RGBA", (512 * S, 512 * S))
    pen = ImageDraw.Draw(raw)
    groups = slot // 3
    warm = slot % 3

    def color(c, k):
        return tuple(max(1, min(255, int(q * k))) for q in c)

    def line(a, b, c, w):
        pen.line((a[0] * S, a[1] * S, b[0] * S, b[1] * S), c, max(1, int(S * w)))

    def shoot(t):
        return 256 + 19 * t * math.sin(t * 5.1 + slot) + 2.5 * t * math.sin(16 * t), 511 - 473 * t

    def stalk(path, rad):
        for j in range(18):
            p, q = path(j / 18), path((j + 1) / 18)
            line(p, q, (75, 49, 26), rad * (1 - 0.68 * j / 18))
            line((p[0] - 1, p[1]), (q[0] - 1, q[1]), (121, 80, 42), rad * 0.26)

    def twig(a, b, tint, width):
        """Needles face forward and grow shorter at the bud."""
        dx = b[0] - a[0]
        dy = b[1] - a[1]
        d = math.hypot(dx, dy)
        angle = math.atan2(dy, dx)
        k = round(d * 0.81)
        line(a, b, color((60, 50, 27), tint), 5.4)
        base = (83 + warm * 5, 89 + warm * 3, 74 - warm * 2)
        for i in range(k + 1):
            t = i / k
            ang = angle + (-1) ** i * u(0.14, 1.29) * (1 - 0.46 * t**4)
            reach = width * u(0.61, 1.21) * (1 - 0.31 * t**4)
            p = (a[0] + dx * t + u(-1.5, 1.5), a[1] + dy * t + u(-1.5, 1.5))
            q = (p[0] + reach * math.cos(ang), p[1] + reach * math.sin(ang))
            shade = tint * u(0.598, 1.13) * (0.603 + 0.63 * t)
            line(p, q, color(base, shade), u(3.1, 5.1))
            line(
                ((p[0] + q[0]) * 0.5, (p[1] + q[1]) * 0.5),
                q,
                color(base, shade * u(1.05, 1.39)),
                u(1.4, 2.6),
            )
        if R.random() < 0.61:
            # Amber buds distinguish the terminal forks from green bases.
            q = (b[0] + 11 * math.cos(angle), b[1] + 11 * math.sin(angle))
            line(b, q, (118, 86, 46), 9)
            line(b, q, (184, 141, 61), 5)

    stalk(shoot, 12)
    arms = []
    n = 11 if not groups else 13
    for i in range(n):
        t = 0.088 + (i + u(-0.26, 0.26)) * 0.72 / n
        a = shoot(t)
        side = (-1) ** (i + slot)
        dx = side * u(154, 212) * (1 - 0.77 * t**1.83)
        dy = min(a[1] - 45, u(86, 156))
        arch = u(5, 41)

        def p(f, a=a, dx=dx, dy=dy, arch=arch):
            return a[0] + dx * f, a[1] - f * dy + arch * math.sin(math.pi * f)

        arms.append([p(j / 11) for j in range(12)])
        stalk(p, 7)
        shade = u(0.773, 1.213) * (1.02 if not groups else 1.06)
        for j in range(5 if groups else 3):
            f = 0.19 + 0.133 * j
            pt = p(f)
            end = p(min(0.998, f + u(0.23, 0.39)))
            q = (end[0] + side * u(-28, 24), max(37, end[1] - u(2, 54)))
            twig(pt, q, shade * u(0.83, 1.10), u(20, 32))
        twig(p(0.48), p(1), shade * 1.18, u(21, 31))
    for i in range(10):
        t = 0.11 + i * 0.074
        a = shoot(t)
        b = shoot(t + u(0.091, 0.172))
        twig(a, (b[0] + u(-54, 52), b[1]), u(0.77, 1.10), u(18, 27))
    twig(shoot(0.72), shoot(1), 1.21, 21)
    im = np.array(raw.resize((512, 512), Image.Resampling.LANCZOS))
    if groups >= 2:
        # Deposit snow down the main rib and onto selected spreading fingers.
        # The variable height field determines both the silhouette and the
        # cool contact shadow beneath the granular rolling edge.
        yy, xx = np.mgrid[:512, :512].astype("f")
        height = np.zeros_like(yy)

        def ridge(path, radius, phase):
            # A narrow saddle at the base of each fork gives way to a thin
            # snowy finger with a scalloped edge and an exposed green tip.
            steps = len(path) - 1
            for j in range(steps * 4):
                i = j // 4
                f = j / 4 - i
                t = j / (steps * 4)
                a, b = [(1 - f) * path[i][ax] + f * path[i + 1][ax] for ax in (0, 1)]
                r = radius * (0.91 + 0.132 * math.sin(t * 16 + phase) + 0.081 * math.sin(29 * t + slot))
                r *= min(1, 0.58 + t * 3.1) * (1.0 - t**1.73)
                x0 = max(0, int(a - r - 1))
                x1 = min(512, int(a + r + 2))
                y0 = max(0, int(b - r - 1))
                y1 = min(512, int(b + r + 2))
                reg = np.s_[y0:y1, x0:x1]
                hill = np.maximum(0, r * r - ((xx[reg] - a) ** 2 + (yy[reg] - b) ** 2)) ** 0.5
                height[reg] = np.maximum(height[reg], hill)

        thick = groups == 3
        start = u(0.071, 0.185) if thick else u(0.182, 0.377)
        end = u(0.86, 0.986)
        ridge(
            [shoot(start + (end - start) * i / 24) for i in range(25)],
            u(68, 89) if thick else u(43, 56),
            slot,
        )
        for j, arm in enumerate(arms):
            if R.random() < (0.88 if thick else 0.68) and j > 0:
                npts = R.randint(9, 12)
                # Variable-length fingers end before the tufted bud, leaving
                # exposed needles on the tips of even the snowiest boughs.
                ridge(arm[:npts], u(34, 56) if thick else u(22, 38), 2.8 * j)
                if R.random() < 0.48:
                    a = arm[4]
                    b = arm[npts - 2]
                    v = (b[0] - a[0], b[1] - a[1] - 34)
                    ridge([(a[0] + v[0] * q / 7, a[1] + v[1] * q / 7) for q in range(8)], u(11, 22), j)

        def noise(n):
            return np.asarray(
                Image.fromarray(rng.standard_normal((n, n)).astype("f")).resize(
                    (512, 512), Image.Resampling.BICUBIC
                )
            )

        grit = noise(512)
        clump = noise(45) * 4.1 + noise(131) * 2.8 + grit * 1.96
        cover = (height + clump > 6.5) & (height > 0)
        h = np.asarray(Image.fromarray(height).resize((64, 64)).resize((512, 512), Image.Resampling.BICUBIC))
        dy, dx = np.gradient(h)
        shade = np.clip((height * 0.34 + clump * 1.1 + grit * 4 + noise(12) * 5 + dx * 7 + dy * 14), -51, 41)
        snow = shade[..., None] + np.asarray([234, 242, 255])
        im[cover, :3] = np.uint8(np.clip(snow[cover], 0, 255))
        im[cover, 3] = 255
    # Keep an empty gutter for the neighboring cutouts, except at the collar.
    im[:5, :, 3] = 0
    im[:, :5, 3] = 0
    im[:, -5:, 3] = 0
    im[508:, :, 3] = 0
    im[500:508, 251:262] = (96, 67, 43, 255)
    # Dilate the unassociated RGB edge to prevent dark fringes on sampling.
    filled = im[:, :, 3] > 35
    for _ in range(5):
        for axis, step in [(0, 1), (0, -1), (1, 1), (1, -1)]:
            change = ~filled & np.roll(filled, step, axis)
            im[change, :3] = np.roll(im[:, :, :3], step, axis)[change]
            filled |= change
    im[~filled, :3] = (70, 82, 53)
    print(slot, round(float((im[:, :, 3] > 100).mean()), 3), flush=True)
    return Image.fromarray(im)


if __name__ == "__main__":
    atlas.paste(bark(), (0, 0))
    for i in range(12):
        atlas.paste(spray(i), (512 + (i % 3) * 512, (i // 3) * 512))
    atlas.save(TMP / "Picea.png", compress_level=4)
