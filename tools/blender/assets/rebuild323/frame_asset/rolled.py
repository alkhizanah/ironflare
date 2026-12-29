"""Rolled I profiles with flange wear, darker web returns and bolted head plates."""

import build as kit
from mathutils import Vector as V

X, Y, Z = kit.X, kit.Y, kit.Z
face, box = kit.face, kit.box
FULL = [(0.002, 0.002), (0.998, 0.002), (0.998, 0.998), (0.002, 0.998)]


def section(a, b, w, h, up=Z, caps=False, finish=None):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    side = up.cross(u).normalized()
    rise = u.cross(side)
    t = min(w * 0.14, h * 0.1)
    w, h = w * 0.5, h * 0.5
    g = 0.48 * t
    profile = [
        (-w, -h),
        (w, -h),
        (w, -h + t),
        (g, -h + t),
        (g, h - t),
        (w, h - t),
        (w, h),
        (-w, h),
        (-w, h - t),
        (-g, h - t),
        (-g, -h + t),
        (-w, -h + t),
    ]
    lo, hi = ([c + side * x + rise * y for x, y in profile] for c in (a, b))
    seed = kit.rng.random()
    for j in range(12):
        k = (j + 1) % 12
        mat = finish or (
            "primer"
            if j in (0, 6)
            else "web"
            if j in (3, 9)
            else "edge"
            if j in (1, 5, 7, 11)
            else "fillet"
        )
        start = seed + 0.11 * j
        stop = start + (b - a).length / 3.97
        face([lo[j], lo[k], hi[k], hi[j]], mat, uv=[(start, 0), (start, 1), (stop, 1), (stop, 0)])
    if caps:
        for ring, n in [(hi, u), (lo, -u)]:
            for ids in [(0, 1, 2, 11), (10, 3, 4, 9), (5, 6, 7, 8)]:
                face([ring[i] for i in ids], finish or "web", n)


def joint(x, y, z, w, d, h, m):
    # An enclosed bearing block occupying the column depth. Faces use their
    # own bounded UVs to hold the bolts centred through every tier change.
    p = V((x, y, z))
    for u, v, offset, du, dv in [
        (X, Z, Y * d * 0.5, w, h),
        (Y, Z, X * w * 0.5, d, h),
        (X, Y, Z * h * 0.5, w, d),
    ]:
        for sign in (-1, 1):
            q = p + offset * sign
            face(
                [
                    q + u * a * du + v * b * dv
                    for a, b in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
                ],
                m if v == Z else "web",
                offset * sign,
                FULL,
            )


def pad(x, y, size, concrete, plate, metal, stud):
    box(x, y, concrete * 0.5, size, size, concrete, "concrete", Z, skip="a", scale=0.49)
    box(x, y, concrete + metal * 0.5, plate, plate, metal, "web", Z, skip="ab", scale=0.61)
    z = concrete + metal
    face(
        [
            (x + a * plate, y + b * plate, z)
            for a, b in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        ],
        "socket",
        Z,
        FULL,
    )
    if stud:
        for i in (-1, 1):
            for j in (-1, 1):
                center = V((x + i * plate * 0.398, y + j * plate * 0.398, z))
                kit.tube(
                    center,
                    center + Z * plate * 0.14,
                    plate * 0.063,
                    "iron",
                    stud,
                    caps=(False, True),
                    smooth=False,
                )
