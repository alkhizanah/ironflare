import numpy as np

HALF = np.array([9.0, 2.9, 6.0])
EYE = np.array([1.3, -1.3, 0.7])


def box(a, b, lo, hi, soft):
    left = np.clip((a - lo[0]) / soft + 0.5, 0, 1) * np.clip((hi[0] - a) / soft + 0.5, 0, 1)

    return left * np.clip((b - lo[1]) / soft + 0.5, 0, 1) * np.clip((hi[1] - b) / soft + 0.5, 0, 1)


def radiance(x, y, z, gain=1.0):
    d = np.stack([x, y, z], -1)
    safe = np.where(np.abs(d) < 1e-6, 1e-6, d)
    reach = (np.sign(safe) * HALF - EYE) / safe
    axis = reach.argmin(-1)
    p = EYE + safe * reach.min(-1)[..., None]
    px, py, pz = p[..., 0], p[..., 1], p[..., 2]
    ceiling, floor = (axis == 1) & (y > 0), (axis == 1) & (y <= 0)
    long, short = axis == 2, axis == 0
    out = np.full(x.shape + (3,), 0.23)

    out[ceiling] = 0.15
    for beam in np.arange(-8, 9, 2.0):
        out *= 1 - 0.45 * (ceiling * box(px, pz, (beam - 0.12, -6), (beam + 0.12, 6), 0.05))[..., None]
    for row in (-3.1, 4.6):
        for start in (-7.6, -4.2, -0.8, 2.6, 5.8):
            tube = ceiling * box(px, pz, (start, row - 0.13), (start + 2.6, row + 0.13), 0.05)
            glow = ceiling * box(px, pz, (start - 0.2, row - 0.4), (start + 2.6, row + 0.4), 0.5)
            out += (glow * 0.22)[..., None] + (tube * 15.0)[..., None] * np.array([1.0, 1.0, 0.98])

    height = (py + HALF[1]) / (2 * HALF[1])
    wall = long | short
    out[wall] *= (0.75 + 0.7 * height[wall])[..., None]
    along = np.where(long, px, pz)
    out *= 1 - 0.35 * (wall * box(py, along, (-2.9, -9), (-2.55, 9), 0.05))[..., None]
    for post in np.arange(-7.5, 8, 3.0):
        out *= 1 - 0.3 * (long * box(px, py, (post - 0.1, -3), (post + 0.1, 3), 0.05))[..., None]

    screens = [(long & (z > 0), px, (-2.4, 3.4), (-0.9, 1.9), 0.95), (short & (x < 0), pz, (-3.2, 0.6), (-1.0, 1.5), 0.70), (long & (z < 0), px, (-6.2, -3.2), (-0.8, 1.1), 0.60), (short & (x > 0), pz, (0.6, 3.8), (-0.4, 1.7), 0.62)]
    for face, a, wide, tall, value in screens:
        m = (face * box(a, py, (wide[0], tall[0]), (wide[1], tall[1]), 0.06))[..., None]
        out = out * (1 - m) + m * value * np.array([0.98, 1.0, 1.01])

    for bench in ((-6.5, -4.6, -1.5, -3.0), (2.2, -4.8, 6.6, -3.4), (4.2, 2.4, 7.4, 3.8)):
        m = (floor * box(px, pz, bench[:2], bench[2:], 0.12))[..., None]
        out = out * (1 - m) + m * np.array([0.34, 0.25, 0.18])
    fade = np.exp(-((px - EYE[0]) ** 2 + (pz - EYE[2]) ** 2) / 60)
    out[floor] *= (0.62 + 0.42 * fade[floor])[..., None]

    return out * gain
