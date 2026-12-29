"""Open bell-and-spigot sections on two braced bearers. All profiles run front to back."""

import sys
from pathlib import Path
from math import sin, cos, tau, pi

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pilewall_mif"))
from assembly import Y, V, quad, atlas, chart, block, face, build, tint, np

atlas("069", {"cement": (0.89, 0, 0.14), "pine": (0.82, 0, 0.19)})


def surface(key, rgb, u, v, noise, g):
    h, w = u.shape
    cloud = (
        0.61 * noise(w // 28, h // 26) + 0.42 * noise(w // 8, h // 9) + 0.31 * noise(w // 4, h // 4)
    )
    if key in ("wood", "cut"):
        if key == "wood":
            curve = v + 0.012 * noise(10, 6) + 0.023 * np.sin(24 * u)
            ring = np.sin(137 * curve + 1.9 * noise(7, 4))
            noisegrain = noise(35, 87)
            split = abs(v - 0.41 - 0.07 * np.sin(u * 8) - 0.024 * noise(53, 1))
            rgb[:] -= (67 * np.exp(-split * 74) * (u < 0.62))[..., None]
        else:
            curve = np.hypot(u - 0.23, v - 0.64) + 0.013 * noise(8, 10)
            ring = np.sin(112 * curve)
            noisegrain = noise(27, 29)
            rgb[:] -= (72 * np.exp(-abs(u - 0.5 + 0.05 * cloud) * 88) * (v < 0.55))[..., None]
        rgb[:] += (cloud * 12 + ring * 9 + g * 11 + noisegrain * 8)[..., None]
        rgb[:] -= (19 * np.exp(-v * 9))[..., None]
        return
    grit = noise(w // 2, h // 2) + 0.45 * g
    # Scattered air voids and mineral stains on a fine sand finish.
    rgb[:] += (cloud * 7 + g * 8 + grit * 3)[..., None]
    pit = np.clip((grit - 1.85) * 2.6, 0, 1)
    rgb[:] -= (pit * 120 - np.roll(pit, 1, axis=0) * 29)[..., None]
    tint(rgb, [125, 91, 62], (noise(w // 4, h // 4) + 0.37 * g - 1.92) * 0.84)
    if key == "barrel":
        # Soil transferred from the storage bed sits on the lower quadrant.
        bed = np.clip(-np.cos(tau * v) + 0.23, 0, 1)
        stain = np.clip(np.sin(tau * v), 0, 1) ** 2
        rgb[:] -= (bed * (21 + 3 * cloud) + stain * (16 + 2.6 * cloud))[..., None]
        s = abs(u - 0.462 + 0.0009 * noise(3, 37))
        seam = np.exp(-abs(s - 0.006) * 610)
        rgb[:] += (8 * np.exp(-s * 155) - 39 * seam)[..., None]
        rgb[:] -= (22 * np.exp(-abs(u - 0.963) * 394))[..., None]
        for a in (0.068, 0.876, 0.956):
            tint(
                rgb,
                [160, 113, 66],
                np.exp(-abs(u - a + cloud * 0.007) * 48) * (0.23 + 0.15 * cloud + 0.09 * g),
            )
        rgb[:] -= (np.exp(-abs(u - 0.86) * 43) * 21)[..., None]
    elif key == "bore":
        # The middle stays open. Only the actual internal wall receives this falloff.
        d = np.minimum(u, 1 - u)
        rgb[:] *= (0.74 + 0.35 * np.exp(-d * 6))[..., None]
    elif key == "rebate":
        rgb[:] *= (0.68 + 0.31 * v)[..., None]
    elif key == "rim":
        rgb[:] -= (u < 0.5)[..., None] * np.array([18, 21, 26])
        rgb[:] += (13 * np.exp(-np.minimum(v, 1 - v) * 24))[..., None]


chart("barrel", (0, 0, 694, 823), "cement", (162, 153, 143), surface)
chart("bore", (694, 0, 330, 514), "cement", (170, 159, 148), surface)
chart("wood", (0, 823, 896, 103), "pine", (157, 122, 85), surface)
chart("cut", (896, 823, 128, 201), "pine", (134, 99, 59), surface)
chart("rim", (0, 926, 896, 98), "cement", (175, 163, 149), surface)
chart("rebate", (694, 514, 330, 159), "cement", (163, 152, 138), surface)
chart("chamfer", (694, 673, 330, 150), "cement", (186, 172, 153), surface)


def section(tier, index, x, z):
    # Radial distance, axial station and the surface which continues to the next ring.
    profile = [(0.423, 0.023, "chamfer"), (0.441, 0, "rim")]
    if tier:
        profile.append((0.516, 0, "chamfer"))
    profile += [
        (0.532, 0.017 if tier else 0, "barrel"),
        (0.532, 2.00, "barrel"),
        (0.56, 2.063, "barrel"),
        (0.56, 2.312 if tier == 2 else 2.33, "chamfer" if tier == 2 else "rim"),
    ]
    if tier == 2:
        profile.append((0.545, 2.33, "rim"))
    profile += [(0.475, 2.33, "rebate"), (0.463, 2.274, "rim"), (0.423, 2.266, "bore")]
    f = (15, 20, 24)[tier]
    start = -1.13 - (0.04 if index % 2 else 0)

    # Support the upper pair at the front barrel as well as the raised rear collar.
    def center(d):
        return V((x, start + d, z - (0.073 * max(0, 1 - d / 2.063) if index >= 3 else 0)))

    def radial(j):
        a = pi * 0.5 + tau * j / f
        return V((cos(a), 0, sin(a)))

    for i, (r, d, tag) in enumerate(profile):
        R, D, _ = profile[(i + 1) % len(profile)]
        for j in range(f):
            pts = []
            normals = []
            uv = []
            for s, t in quad:
                q = radial(j + s)
                radius, axial = (R, D) if t else (r, d)
                pts.append(center(axial) + q * radius)
                n = q * (D - d) - Y * (R - r)
                # Preserve the flat bearing land while rounding the two lip transitions.
                if tag == "rim" and abs(D - d) < 0.01:
                    n = n.normalized() + q * (0.10 if radius > 0.50 else -0.13)
                if tag == "barrel" and d == 0 and t == 0:
                    n = n.normalized() - 0.19 * Y
                if tag == "barrel" and D == 2.33 and t == 1:
                    n = n.normalized() + 0.17 * Y
                normals.append(n)
                around = ((j + (index * 7) % f) % f + s) / f
                if tag == "barrel":
                    # Offset the seam chart per pipe, keeping transferred dirt underneath.
                    around = ((j + index % 3 - 1) % f + s) / f
                if tag == "rim":
                    around = around * 0.484 + (0.008 if d < 1 else 0.508)
                if tag in ("barrel", "bore"):
                    uv.append((axial / 2.33, around))
                else:
                    uv.append((around, 1 - t if tag == "rebate" else t))
            face(pts, tag, normals[0] + normals[1], uv, normals)


def timber(tier):
    # The lower row has a common bearing plane below its barrels.
    h = 0.66 - 0.532 * (cos(pi / 15) if tier == 0 else 1)
    for y in (-0.75, 0.75):
        block((0, y, h / 2), (3.64, 0.196, h), "wood", over={"w": "cut", "e": "cut"})
        for sign in (-1, 1):
            shape = [(1.396, h), (1.82, h), (1.82, h + 0.032), (1.654, 0.375), (1.574, 0.375)]
            for s in (-1, 1):
                face(
                    [(a * sign, y + s * 0.092, z) for a, z in shape],
                    "cut",
                    Y * s,
                    [((a - 1.395) / 0.43, (z - h) / 0.26) for a, z in shape],
                )
            for (a, b), (c, d) in zip(shape[1:], shape[2:] + shape[:1]):
                p = [
                    (xx * sign, y + s * 0.092, zz)
                    for (xx, zz), s in (((a, b), -1), ((a, b), 1), ((c, d), 1), ((c, d), -1))
                ]
                face(p, "cut", V(((d - b) * sign, 0, a - c)))


def model(tier):
    for i, (x, z) in enumerate(
        ((-1.13, 0.66), (0, 0.66), (1.13, 0.66), (-0.565, 1.63), (0.565, 1.63))
    ):
        section(tier, i, x, z)
    timber(tier)


build(model)
