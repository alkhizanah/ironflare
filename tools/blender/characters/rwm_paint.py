import numpy as np

import opaint as op
import swat_paint as sp

def edge(t, c, light, strength=0.42, width=0.0036, valley=0.24):
    return op.bevel(t, c, strength, width, valley, light)


def seam(t, c, d, mask, thread, light=0.55):
    c = op.line(c, d, mask, 0.48, 0.28, 0.0021)

    return op.mix(c, thread, op.band(d + 0.0062, 0.0008) * op.dashes(t.x + t.y + t.z, 0.0085) * mask * light)


def painted(t, color, deep, light, seed, wear=0.5):
    c = op.tone(t, color, seed, 0.5)
    c = op.mix(c, deep, op.smooth(0.5, 0.82, op.fbm(t.P, 16, seed + 3, 2)) * 0.6)
    c *= (1 + (op.vnoise(t.P, 420, seed + 4) - 0.5) * 0.1)[:, None]
    chip = op.smooth(0.58, 0.74, op.fbm(t.P, 64, seed + 11, 2)) * op.gauss(t.d, 0.0085)
    c = op.mix(c, deep * 0.45, chip * wear)

    return edge(t, c, light, 0.5, 0.003)


def metal(t, color, light, seed, brush=0.14):
    c = op.tone(t, color, seed, 0.8)
    c *= (1 + (op.vnoise(t.P, (60, 700, 60), seed + 1) - 0.5) * brush)[:, None]
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 4 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 4
    c = op.mix(c, light, np.clip(spec * 0.55, 0, 1))
    grime = op.smooth(0.52, 0.78, op.fbm(t.P, 38, seed + 5, 2))
    c = c * (1 - 0.3 * grime)[:, None]

    return edge(t, c, light, 0.65, 0.003, 0.34)


def rubber(t, color, light, seed, shine=0.4, strength=0.5):
    c = op.tone(t, color, seed, 0.6)
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 4 + 0.7 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 4
    c = op.mix(c, light, np.clip(spec * shine, 0, 1))

    return edge(t, c, light, strength, 0.0028, 0.42)


def vm_band(t, c, at, half, color, deep, seed=63):
    inside = op.band(t.s - at * t.h, half, 0.0016)
    paint = t.fill(color) * (0.86 + 0.28 * sp.vnoise(t.P, 640, seed))[:, None]
    paint = op.mix(paint, deep, op.smooth(0.55, 0.8, sp.fbm(t.P, 60, seed + 1)) * 0.7)
    c = c * (1 - 0.5 * op.gauss(np.abs(t.s - at * t.h) - half - 0.003, 0.003))[:, None]

    return op.mix(c, paint, inside)


def vm_plate(t, c, at, half, across, wide, color, light, seed=65):
    d = op.rect(t.c - across * t.w, t.s - at * t.h, wide, half, 0.012)
    plate = sp.hardshell(t, color, light, seed, 0.3, 0.4, 0.3)
    c = c * (1 - 0.45 * op.gauss(d - 0.004, 0.004))[:, None]

    return op.mix(c, plate, 1 - op.smooth(-0.0006, 0.0006, d))


def top_light(t, c, low=0.84, gain=0.28):
    span = max(float(t.hi[1] - t.lo[1]), 1e-3)

    return c * (low + gain * op.smooth(0.0, 0.85, (t.y - t.lo[1]) / span))[:, None]


def plate(t, color, light, seed, wear=0.55, dirt=None, rivets=0.0, facing=None):
    c = op.tone(t, color, seed, 0.75)
    spec = np.clip(t.facet @ op.KEY_A, 0, 1) ** 8 + 0.6 * np.clip(t.facet @ op.KEY_B, 0, 1) ** 8
    c = op.mix(c, np.clip(c * 1.45 + 0.03, 0, 1), np.clip(spec * 0.36, 0, 1))
    chip = op.smooth(0.6, 0.77, op.fbm(t.P, 55, seed + 11, 2)) * op.gauss(t.d, 0.0085)
    c = op.mix(c, light, chip * wear)
    scratch = op.smooth(0.72, 0.82, op.fbm(t.P * np.array((1.0, 3.4, 1.0), np.float32), 46, seed + 17, 2))
    c = op.mix(c, light, scratch * wear * 0.4)
    c = top_light(t, c, 0.84, 0.26)
    u, w, face, hu, hv = op.frame_of(t, facing)

    if rivets > 0:
        for su in (-1, 1):
            for sw in (-1, 1):
                r = np.hypot(u - su * hu * 0.6, w - sw * hv * 0.62)
                c = c * (1 - 0.5 * op.gauss(r - rivets * 1.5, rivets * 0.5) * face)[:, None]
                c = op.mix(c, c * 0.55, (1 - op.smooth(rivets * 0.7, rivets, r)) * face)

    if dirt is not None:
        low = op.smooth(0.46, 0.74, op.fbm(t.P, 24, seed + 21, 2)) * op.smooth(hv * 0.4, -hv * 0.9, w)
        c = op.mix(c, dirt, low * 0.5)

    return edge(t, c, light, 0.72, 0.0036, 0.28)
