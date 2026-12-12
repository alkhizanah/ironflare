import numpy as np

import opaint as op
import swat_paint as sp


def composite(t, color, seed, edge=0.5):
    c = op.tone(t, color, seed, 0.55)
    c *= (1 + (op.vnoise(t.P, 380, seed + 2) - 0.5) * 0.04)[:, None]
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 8 + 0.6 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 8
    c = op.mix(c, np.clip(c * 1.3 + 0.045, 0, 1), np.clip(spec * 0.4, 0, 1))
    grime = op.smooth(0.55, 0.8, op.fbm(t.P, 19, seed + 5, 2))
    c = c * (1 - 0.16 * grime)[:, None]
    chip = op.smooth(0.6, 0.76, op.fbm(t.P, 62, seed + 11, 2)) * op.gauss(t.d, 0.0075)
    c = op.mix(c, color * 0.5 + 0.06, chip * 0.55)

    return op.bevel(t, c, edge, 0.0032, 0.26, np.clip(color * 1.25 + 0.22, 0, 1))


def steel(t, color, seed):
    c = op.tone(t, color, seed, 0.8)
    c *= (1 + (op.vnoise(t.P, (60, 700, 60), seed + 1) - 0.5) * 0.14)[:, None]
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 4 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 4
    c = op.mix(c, np.clip(color * 1.55 + 0.08, 0, 1), np.clip(spec * 0.55, 0, 1))

    return op.bevel(t, c, 0.7, 0.003, 0.3, np.clip(color * 1.5 + 0.2, 0, 1))


def rubber(t, color, seed):
    c = op.tone(t, color, seed, 0.7)
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 5 + 0.6 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 5
    c = op.mix(c, color * 2.1, np.clip(spec * 0.35, 0, 1))

    return op.bevel(t, c, 0.4, 0.003, 0.2, np.clip(color * 2.2, 0, 1))


def weave(t, color, seed, grain=0.09):
    c = op.tone(t, color, seed, 0.8)

    return c * (1 + (op.vnoise(t.P, 330, seed + 3) - 0.5) * grain)[:, None]


def inlay(c, d, mask, color, width):
    inside = op.band(d, width, 0.0012) * mask
    c = c * (1 - 0.34 * op.band(np.abs(d) - width - 0.0016, 0.0014, 0.0012) * mask)[:, None]
    painted = color * np.clip((c @ np.array((0.3, 0.59, 0.11), np.float32)) / max(float(np.median(c @ np.array((0.3, 0.59, 0.11), np.float32))), 0.02), 0.75, 1.3)[:, None]

    return op.mix(c, painted, inside)


def screws(t, c, u, w, points, mask, radius=0.0052):
    for pu, pw in points:
        r = np.hypot(u - pu, w - pw)
        c = c * (1 - 0.5 * op.gauss(r - radius * 1.35, radius * 0.45) * mask)[:, None]
        c = op.mix(c, c * 0.5 + op.rgb(70, 74, 82), (1 - op.smooth(radius * 0.75, radius * 1.05, r)) * mask)
        c = c * (1 - 0.45 * op.band(u - pu + w - pw, 0.0009) * (1 - op.smooth(radius * 0.7, radius, r)) * mask)[:, None]

    return c


def facing(t):
    n = (t.FN * t.area[:, None]).sum(0)
    flat = np.array((t.mid[0], 0.0, t.mid[2]), np.float32)

    return op.frame_of(t, flat if np.linalg.norm(flat) > 1e-3 else n)


LEG_FOLDS = ((0.885, 0.3, 0.9, 0.009, 0.3, 0.55), (0.79, 2.3, 0.9, 0.011, 0.26, 0.45), (0.665, -0.7, 0.8, 0.009, 0.3, -0.65), (0.6, 1.5, 0.7, 0.007, 0.24, 0.5), (0.43, 0.15, 1.2, 0.0075, 0.42, 0.45), (0.385, 2.7, 1.0, 0.007, 0.36, -0.55), (0.352, -1.3, 1.1, 0.006, 0.42, 0.7), (0.318, 0.9, 1.2, 0.0055, 0.4, -0.4), (0.3, -2.6, 0.9, 0.005, 0.34, 0.5))
ARM_FOLDS = ((0.25, 0.2, 1.1, 0.008, 0.34, 0.4), (0.315, -1.4, 1.0, 0.007, 0.28, -0.5), (0.385, 1.9, 1.0, 0.008, 0.3, 0.55), (0.455, -0.4, 1.2, 0.0065, 0.42, -0.45), (0.5, 2.6, 1.0, 0.006, 0.36, 0.5), (0.565, 0.8, 1.0, 0.006, 0.36, -0.6), (0.615, -2.2, 1.1, 0.0055, 0.38, 0.4))


def creases(t, c, folds, along, angle, radius, mask, light):
    shade = np.zeros(t.n, np.float32)
    wob = (op.fbm(t.P, 36, 211, 2) - 0.5) * 0.016
    side = np.where(t.x >= 0, 0.0, 1.0).astype(np.float32)

    for at, th0, spread, width, strength, tilt in folds:
        shade += sp.crease(along + side * 0.017, angle, radius, at, th0 + 0.6 * (at % 0.1) * 10, spread, width, strength, tilt, wob)

    shade = np.clip(shade * 1.25, -0.45, 0.38) * mask
    dark = c * (1 + shade[:, None] * np.array((1.1, 1.06, 0.9), np.float32))

    return np.where((shade < 0)[:, None], dark, op.mix(c, light, np.clip(shade * 1.2, 0, 1)))


def drape(t, c, pitch, strength, light):
    angle = np.arctan2(t.x, t.z + 0.012).astype(np.float32)
    phase = angle * pitch + 5.5 * op.fbm(t.P * np.array((1.0, 0.35, 1.0), np.float32), 9, 223, 2)
    wave = np.sin(phase)
    sharp = np.sign(wave) * np.abs(wave) ** 0.6
    grow = op.smooth(1.1, 0.65, t.y) * 0.7 + 0.3
    shade = sharp * strength * grow
    dark = c * (1 + np.minimum(shade, 0)[:, None] * np.array((1.1, 1.05, 0.92), np.float32))

    return op.mix(dark, light, np.clip(shade, 0, 1) * 0.55)


def cavity(t, c, depth=0.3):
    return c * (1 - depth + depth * op.smooth(0.22, 0.94, t.ao))[:, None]
