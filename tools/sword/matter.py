import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

from flames import HIGH, LONG, LOW, Air, ease, noise, take

SIM = (768, 1024)
TALL = (HIGH - LOW) * 1.15
KEEP = round(SIM[0] / 1.15)


def blur(f, sx, sy=None):
    sy = sx if sy is None else sy
    ky = np.fft.fftfreq(f.shape[0])[:, None]
    kx = np.fft.rfftfreq(f.shape[1])[None]
    gain = np.exp(-2 * np.pi**2 * ((kx * sx) ** 2 + (ky * sy) ** 2))
    return np.fft.irfft2(np.fft.rfft2(f) * gain, f.shape).astype(np.float32)


def scaled(f, size):
    im = Image.fromarray(np.clip(f, 0, 1).astype(np.float32), "F")
    return np.clip(np.asarray(im.resize(size, Image.LANCZOS)), 0, 1)


def packed(layers, size):
    return (np.stack([scaled(f[:KEEP], size) for f in layers], -1) * 255 + 0.5).astype(np.uint8)


def height(mask, ripple):
    dome = 0
    for r, g in ((2, 0.30), (5, 0.34), (11, 0.36)):
        dome = dome + g * np.clip(2 * blur(mask, r) - 1, 0, 1)
    return np.sqrt(np.clip(dome, 0, 1)) * (1 + ripple)


def liquid(seed, thick, shots=10):
    rng = np.random.default_rng(seed)
    size = (LONG, TALL)
    air = Air(SIM, size)
    y = LOW + (air.jj + 0.5) * air.cell[1]
    long_ = noise(rng, SIM, size, 1.25, 7.0, 1.6)
    hair = noise(rng, SIM, size, 0.9, 10.0, 3.0)
    lump = noise(rng, SIM, size, 1.6, 2.0, 2.0)
    wave = noise(rng, SIM, size, 1.5, 3.2 if not thick else 2.2, 3.5)
    small = noise(rng, SIM, size, 1.1, 1.8, 9)
    weak = noise(rng, SIM, size, 1.35, 2.6, 2.6)
    x = 2 * np.pi * air.ii / SIM[1]
    rim = 0.965 + 0.016 * np.sin(x * 3 + 1) + 0.012 * np.sin(x * 8 + 2)
    low = 0.34 + 0.10 * np.sin(x * 2 + 0.5) + 0.06 * np.sin(x * 5 + 2)
    fuel = ease(low - 0.10, low + 0.42, y) * (1 - ease(rim - 0.010, rim + 0.010, y))
    load = fuel * (0.98 + 0.26 * long_ + 0.13 * hair + 0.12 * lump) - 0.42
    load += 0.5 * np.exp(-(((y - 0.935) / 0.03) ** 2))
    c = np.tanh(load * 9).astype(np.float32)
    power = 9 if thick else 15
    air.spin = power * noise(rng, SIM, size, 0.95, 2.6, 2.0) + 0.7 * power * noise(rng, SIM, size, 0.7, 1.6, 5)
    air.spin *= ease(0.0, 0.5, y) * (1 - ease(1.12, 1.3, y))
    air.spin -= air.spin.mean()
    ky = 2 * np.pi * np.fft.fftfreq(SIM[0])[:, None]
    kx = 2 * np.pi * np.fft.rfftfreq(SIM[1])[None]
    k2 = kx**2 + ky**2
    eps, per, out = 1.5, 10, []
    pace = 2.6 if thick else 1.3
    under = 1 / (1 + pace * (eps**2 * k2**2 + 2 * k2))
    dt = 0.56 / (shots - 1) / per
    open_ = 1.5 if thick else 2.3

    for n in range(shots):
        if n:
            for s in range(per):
                k = (n - 1 + s / per) / (shots - 1)
                air.dx[:], air.dy[:] = 0, 0
                air.step(dt, drift=(0, 0.16 * (1 - k)), thin=1.0)
                c = take(c, air.ii + air.dx, air.jj + air.dy)
                weak = take(weak, air.ii + air.dx, air.jj + air.dy)
                wave = take(wave, air.ii + air.dx, air.jj + air.dy)
                small = take(small, air.ii + air.dx, air.jj + air.dy)
                thin = np.clip(0.55 - weak, 0, 2)
                c = c - open_ / per * (0.10 + 0.34 * thin) * (0.35 + 1.1 * k) * (c > -0.95)
                for _ in range(2):
                    c = np.clip(c, -1.3, 1.3)
                    c = np.fft.irfft2((np.fft.rfft2(c) - pace * k2 * np.fft.rfft2(c**3 - 3 * c)) * under, SIM).astype(np.float32)

        mask = ease(-0.35, 0.35, c)
        ripple = (0.20 * np.tanh(wave) + 0.07 * np.tanh(small)) * (0.8 if thick else 1.0)
        h = height(mask, ripple)
        gy, gx = np.gradient(blur(h, 1.2 if not thick else 1.8))
        steep = 15 if not thick else 17
        nx = 0.5 + 0.5 * np.clip(-gx * steep, -1, 1)
        ny = 0.5 + 0.5 * np.clip(-gy * steep, -1, 1)
        out.append(packed([np.clip(h * 0.8, 0, 1), nx, ny, mask], (1024, 384)))

    return np.concatenate(out, 0)


def slime(seed=52, shots=10):
    rng = np.random.default_rng(seed)
    rows, cols = SIM
    size = (LONG, TALL)
    jj, ii = np.mgrid[0:rows, 0:cols].astype(np.float32)
    x = (ii + 0.5) * LONG / cols
    y = LOW + (jj + 0.5) * TALL / rows
    warp = noise(rng, SIM, size, 3.0, 2.0, 2.0)
    bend = noise(rng, SIM, size, 3.0, 2.0, 2.4)
    knot = np.tanh(noise(rng, SIM, size, 3.0, 1.3, 6))
    lump = np.tanh(noise(rng, SIM, size, 3.0, 1.6, 3))
    wide, high = 11, 8
    gx, gy = np.meshgrid(np.arange(wide), np.arange(high))
    sx = (gx + 0.5 + 0.5 * (gy % 2) + rng.uniform(-0.36, 0.36, gx.shape)) * LONG / wide
    sy = 0.05 + (gy + 0.5 + rng.uniform(-0.34, 0.34, gy.shape)) * 0.98 / high
    when = np.clip(0.42 * rng.random(gx.shape) + 0.22 * (sy - 0.1), 0.0, 0.7).ravel()
    sx, sy = sx.ravel(), sy.ravel()
    sx = np.concatenate([sx - LONG, sx, sx + LONG, sx - 2 * LONG, sx + 2 * LONG])
    sy, when = np.tile(sy, 5), np.tile(when, 5)
    order = len(sx)
    tall = 1.75
    px = x + 0.62 * (0.95 - y) + 0.045 * warp
    py = (y + 0.030 * bend) * tall
    best = np.full(SIM, 1e9, np.float32)
    own = np.zeros(SIM, np.int32)

    for k in range(order):
        d = (px - sx[k]) ** 2 + (py - sy[k] * tall) ** 2
        near = d < best
        best[near], own[near] = d[near], k

    ox, oy, soft = sx[own], sy[own] * tall, np.zeros(SIM, np.float32)

    for k in range(order):
        vx, vy = sx[k] - ox, sy[k] * tall - oy
        long_ = np.hypot(vx, vy)
        far = (long_ < 1e-5) | (long_ > 0.55)
        d = ((ox + sx[k]) / 2 - px) * vx + ((oy + sy[k] * tall) / 2 - py) * vy
        d = np.where(far, 9, d / np.maximum(long_, 1e-5))
        soft += np.exp(-np.clip(d, -0.05, 2) * 62)

    web = -np.log(np.maximum(soft, 1e-9)) / 62
    t = 2 * np.pi * x / LONG
    rim = 0.962 + 0.014 * np.sin(t * 2 + 1) + 0.010 * np.sin(t * 5 + 2)
    low = 0.40 + 0.13 * np.sin(t * 2 + 0.5) + 0.08 * np.sin(t * 5 + 2) + 0.07 * np.sin(t * 9 + 4)
    born = when[own]
    out = []

    for n in range(shots):
        k = n / (shots - 1)
        cord = 0.034 * (1 - 0.45 * k) + 0.010 * lump
        line = np.abs(y - (rim - 0.040)) * 1.15
        d = -np.log(np.exp(-np.clip(web, -0.05, 1) * 70) + np.exp(-np.clip(line - cord * 0.55, -0.05, 1) * 70)) / 70
        open_ = ease(0, 1, (k - born * 0.8 + 0.14) / 0.42)
        string = 0.0215 * (1 - 0.50 * k) * (1 + 0.50 * knot + 0.30 * lump) - 0.0085 * k**2 * (1 - 0.8 * knot)
        girth = 0.120 * (1 - open_) + string * open_
        girth = girth - 0.13 * ease(0.0, 0.34, low + 0.16 * k - y) * (1 - 0.5 * knot)
        girth = np.where(y > rim - 0.070, np.maximum(girth, 0.016 - 0.014 * k**2), girth)
        field = blur(np.clip((girth - d) / 0.012, -1, 1), 4.0)
        mask = ease(-0.22, 0.22, field) * (1 - ease(rim - 0.006, rim + 0.006, y))
        mask = blur(mask, 0.8)
        solid = mask > 0.5
        deep = np.zeros(SIM, np.float32)
        for radius, part in ((3, 0.30), (8, 0.36), (18, 0.34)):
            deep += part * np.clip(2 * blur(solid.astype(np.float32), radius) - 0.9, 0, 1)
        h = mask * np.sqrt(np.clip(deep, 0, 1)) * (0.86 + 0.14 * lump + 0.10 * knot)
        skin = blur(h, 2.4)
        gy_, gx_ = np.gradient(skin)
        nx = 0.5 + 0.5 * np.clip(-gx_ * 15, -1, 1)
        ny = 0.5 + 0.5 * np.clip(-gy_ * 15, -1, 1)
        out.append(packed([np.clip(h, 0, 1), nx, ny, mask], (1024, 384)))

    return np.concatenate(out, 0)


def plasma(seed=3, shots=12):
    rng = np.random.default_rng(seed)
    size = (LONG, TALL)
    air = Air(SIM, size)
    y = LOW + (air.jj + 0.5) * air.cell[1]
    fields = [noise(rng, SIM, size, 1.9, 4.0, 1.4), noise(rng, SIM, size, 1.7, 3.0, 2.6), noise(rng, SIM, size, 1.5, 3.0, 4.0)]
    body = noise(rng, SIM, size, 1.5, 3.0, 2)
    fuel = ease(0.16, 0.92, y + 0.06 * body) * (1 - ease(0.945, 0.985, y))
    gusts = ease(-0.1, 0.4, y) * (1 - ease(1.05, 1.25, y))
    air.spin = (12 * noise(rng, SIM, size, 0.6, 1.2, 4) + 8 * noise(rng, SIM, size, 0.9, 1.2, 1.6)) * gusts
    air.spin -= air.spin.mean()
    out, per = [], 9
    dt = 0.55 / (shots - 1) / per

    for n in range(shots):
        if n:
            for _ in range(per):
                air.step(dt, drift=(0, 0.05), thin=1.1)

        k = n / (shots - 1)
        wires = 0
        glow = 0
        for i, f in enumerate(fields):
            g = air.origin(f)
            gy, gx = np.gradient(g)
            d = np.abs(g - 0.1 * i) / np.sqrt(gx**2 + gy**2 + 2e-5)
            gain = (1.0, 0.62, 0.36)[i] * (0.35 + 0.65 * ease(-0.9, 0.9, air.origin(fields[(i + 1) % 3])))
            wires = np.maximum(wires, gain * np.exp(-((d / 1.25) ** 2)))
            glow = glow + gain * np.exp(-d / 11)

        mass = air.origin(fuel)
        gas = np.clip(mass * (0.62 + 0.26 * air.origin(body)) * (1 - 0.5 * k), 0, 1)
        out.append(packed([np.clip(wires * ease(0.05, 0.5, mass), 0, 1), np.clip(0.62 * gas + 0.34 * glow * mass, 0, 1)], (1024, 256)))

    return np.concatenate(out, 0)


def smoke(seed, ink, shots=12):
    rng = np.random.default_rng(seed)
    size = (LONG, TALL)
    air = Air(SIM, size)
    y = LOW + (air.jj + 0.5) * air.cell[1]
    hair = noise(rng, SIM, size, 0.8, 26.0 if ink else 7.0, 4.0 if ink else 2.0)
    wide = noise(rng, SIM, size, 1.3, 16.0 if ink else 4.0, 1.4)
    lump = noise(rng, SIM, size, 1.5, 1.6, 2)
    fine = noise(rng, SIM, size, 1.0, 1.4, 6)
    fuel = ease(0.20, 0.72, y + 0.05 * lump) * (1 - ease(0.945, 0.985, y + (0.010 * hair if ink else 0.012 * lump)))
    dense = fuel * ((1.0 + 0.30 * hair + 0.26 * wide) if ink else (0.80 + 0.20 * hair + 0.16 * wide + 0.10 * lump))
    if ink:
        dense = ease(0.26, 0.92, fuel * (0.70 + 0.30 * hair + 0.24 * wide) + 0.62 * (y - 0.70)) * ease(0.02, 0.3, fuel)
    gusts = ease(0.0, 0.4, y) * (1 - ease(1.05, 1.25, y))
    power = 8 if ink else 15
    air.spin = (power * noise(rng, SIM, size, 0.65, 1.3, 4) + power * 0.8 * noise(rng, SIM, size, 0.95, 1.3, 1.8)) * gusts
    air.spin -= air.spin.mean()
    out, per = [], 9
    dt = 0.56 / (shots - 1) / per

    for n in range(shots):
        if n:
            for s in range(per):
                k = (n - 1 + s / per) / (shots - 1)
                air.step(dt, thin=0.8)
                if not ink:
                    pull = dt * 2.6 * k
                    shift = (y - 0.74) * pull / air.cell[1]
                    air.dy += shift * (1 - ease(0.35, 0.6, np.abs(y - 0.74)))

        k = n / (shots - 1)
        body = np.clip(air.origin(dense), 0, 1.4)
        grain = air.origin(fine)
        if ink:
            strand = air.origin(hair)
            d = ease(0.02 + 0.50 * k, 0.62 + 0.62 * k, body * (1 + 0.12 * grain * k) + 0.05 * strand * body)
            wash = np.clip(blur(body, 5 + 12 * k, 3 + 8 * k) * (0.60 - 0.25 * k) * (1 + 0.16 * grain), 0, 1)
            out.append(packed([d, wash], (1024, 256)))
        else:
            d = np.clip(body * (1 + 0.20 * grain) - 0.10 - 0.72 * k**1.3, 0, 1)
            d = blur(ease(0.0, 0.85, d), 0.9)
            deep = blur(d, 9)
            edge = np.clip((d * (1 - deep)) * 2.6, 0, 1) * (0.72 + 0.22 * grain)
            out.append(packed([d, np.clip(edge, 0, 1)], (1024, 256)))

    return np.concatenate(out, 0)


def stamp(light, when, p, q, w0, w1, t0, t1, gain, wrap):
    h, w = light.shape
    lo = np.floor(np.minimum(p, q) - max(w0, w1) - 2).astype(int)
    hi = np.ceil(np.maximum(p, q) + max(w0, w1) + 2).astype(int)
    lo[1], hi[1] = max(lo[1], 0), min(hi[1], h - 1)
    if hi[1] <= lo[1]:
        return
    xs, ys = np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1)
    gx, gy = np.meshgrid(xs, ys)
    d = q - p
    s = np.clip(((gx - p[0]) * d[0] + (gy - p[1]) * d[1]) / max(d @ d, 1e-6), 0, 1)
    r = np.hypot(gx - p[0] - s * d[0], gy - p[1] - s * d[1])
    wide = w0 + (w1 - w0) * s
    v = gain * np.clip(1 - r / np.maximum(wide, 0.3), 0, 1) ** 0.8
    at = np.ix_(ys, xs % w)
    old = light[at]
    take_ = v > old
    light[at] = np.where(take_, v, old)
    when[at] = np.where(take_, t0 + (t1 - t0) * s, when[at])


def frost(seed=9):
    rng = np.random.default_rng(seed)
    w, h = 2048, 1024
    light, when = np.zeros((h, w), np.float32), np.ones((h, w), np.float32)
    at = lambda u: (u - LOW) / (HIGH - LOW) * h

    def fern(p, a, long_, wide, t, rate, depth, gain):
        steps = max(4, int(long_ / 9))
        bend = rng.normal(0, 0.012)
        side = rng.choice([-1, 1])
        gap = 0
        for i in range(steps):
            k = i / steps
            a += bend + rng.normal(0, 0.018)
            q = p + np.array([np.cos(a), np.sin(a)]) * (long_ / steps)
            r0, r1 = wide * (1 - k) + 0.7, wide * (1 - k - 1 / steps) + 0.7
            stamp(light, when, p, q, r0, r1, t, t + rate * long_ / steps, gain * (1 - 0.35 * k), w)
            t += rate * long_ / steps
            p = q
            gap += 1
            if depth and k < 0.93 and gap >= 1:
                gap = 0
                for sgn in (-1, 1):
                    if rng.random() < 0.80:
                        reach = long_ * (0.34 if depth > 1 else 0.28) * (1 - k) ** 0.75 * rng.uniform(0.45, 1.1)
                        if reach > 5:
                            fern(p, a + sgn * rng.normal(1.02, 0.07), reach, wide * 0.52, t, rate * 1.1, depth - 1, gain * 0.80)

    for i in range(46):
        x = (i + rng.uniform(-0.4, 0.4)) * w / 46
        reach = rng.uniform(0.18, 0.72) ** 1.15 * (HIGH - LOW) * h / (HIGH - LOW) * 0.56
        lean = rng.normal(0.62, 0.20)
        fern(np.array([x, at(0.965 + rng.normal(0, 0.006))]), -np.pi / 2 - lean, reach, 3.0, 0.0, 1 / 620, 2, 1.0)

    light = np.maximum(light, 0.0)
    wide = blur(light, 7)
    rim = np.exp(-(((np.arange(h)[:, None] - at(0.965)) / 9) ** 2))
    light = np.clip(light + 0.35 * rim * (0.6 + 0.4 * noise(rng, (h, w), (LONG, 1.7), 0.7, 1, 8)), 0, 1)
    spread = when.copy()
    for _ in range(3):
        m = blur((light > 0.1) * 1.0, 5) + 1e-4
        spread = np.where(light > 0.1, when, blur(np.where(light > 0.1, when, 0), 5) / m)
    plate = np.clip(wide * 2.0, 0, 1)
    size = (1024, 512)
    return (np.stack([scaled(light, size), scaled(1 - np.clip(spread, 0, 1), size), scaled(plate, size), np.ones((512, 1024), np.float32)], -1) * 255 + 0.5).astype(np.uint8)


def bolts(seed=21):
    out = []
    for n in range(4):
        rng = np.random.default_rng(seed + n)
        w, h = 2048, 512
        at = lambda u: (u - LOW) / (HIGH - LOW) * h
        light, when = np.zeros((h, w), np.float32), np.ones((h, w), np.float32)

        def jag(p, q, rough, depth):
            pts = [p, q]
            for _ in range(depth):
                new = [pts[0]]
                for a, b in zip(pts, pts[1:]):
                    d = b - a
                    m = (a + b) / 2 + np.array([-d[1], d[0]]) * rng.normal(0, rough)
                    m[1] = np.clip(m[1], at(0.18), at(1.12))
                    new += [m, b]
                pts = new
            return pts

        def grow(p, q, wide, gain, order):
            long_ = np.hypot(*(q - p))
            if long_ < 14:
                return
            pts = jag(p, q, 0.155, max(2, int(np.log2(long_ / 7))))
            m = len(pts) - 1
            for i in range(m):
                k = i / m
                fade = 1 if order == 0 else (1 - k) ** 0.7
                stamp(light, when, pts[i], pts[i + 1], wide * (1 if order == 0 else 1 - 0.7 * k), wide * (1 if order == 0 else 1 - 0.7 * k), 0, 0, gain * fade, w)
                if order < 3 and rng.random() < (0.085 if order == 0 else 0.10):
                    d = pts[min(i + 2, m)] - pts[i]
                    a = np.arctan2(d[1], d[0]) + rng.choice([-1, 1]) * rng.uniform(0.35, 0.95)
                    r = (rng.uniform(70, 330) if order == 0 else long_ * rng.uniform(0.25, 0.55)) * (1 - 0.5 * k)
                    grow(pts[i], pts[i] + r * np.array([np.cos(a), np.sin(a) * 0.72]), wide * 0.62, gain * 0.66, order + 1)

        tracks = (0.93, 0.62) if n % 2 == 0 else (0.80, 0.50)
        for i, u in enumerate(tracks):
            knots = np.sort(rng.uniform(0, w, 6))
            highs = at(u + np.clip(rng.normal(0, 0.04, 6), -0.07, 0.07))
            for a in range(6):
                b = (a + 1) % 6
                p = np.array([knots[a], highs[a]])
                q = np.array([knots[b] + (w if b == 0 else 0), highs[b]])
                grow(p, q, 2.6 if i == 0 else 2.0, 1.0 if i == 0 else 0.72, 0)
        halo = blur(light, 9) * 1.5 + blur(light, 26) * 2.2
        size = (1024, 256)
        out.append((np.stack([scaled(light, size), scaled(halo, size)], -1) * 255 + 0.5).astype(np.uint8))
    return np.concatenate(out, 0)


def streaks(seed=33):
    rng = np.random.default_rng(seed)
    w, h = 2048, 1024
    light, glow = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
    when = np.ones((h, w), np.float32)
    at = lambda u: (u - LOW) / (HIGH - LOW) * h
    for i in range(240):
        big = i < 16
        u = 0.96 - 0.72 * rng.random() ** 1.5
        x, long_ = rng.uniform(0, w), rng.uniform(700, 1700) if big else rng.uniform(160, 900)
        tilt = rng.normal(0, 0.012 if big else 0.020)
        p = np.array([x, at(u)])
        wide, gain = (rng.uniform(2.2, 4.2), 1.0) if big else (rng.uniform(0.9, 2.0), rng.uniform(0.25, 0.75))
        bits = 12
        for k in range(bits):
            a, b = k / bits, (k + 1) / bits
            s = np.sin(np.pi * np.clip([a, b], 0.02, 0.98)) ** 0.7
            step = lambda t: p + np.array([long_ * t, long_ * t * tilt])
            stamp(light, when, step(a), step(b), wide * s[0], wide * s[1], 0, 0, gain * s.mean(), w)
    y = LOW + (np.arange(h)[:, None] + 0.5) / h * (HIGH - LOW)
    sheet = noise(rng, (h, w), (LONG, HIGH - LOW), 1.1, 30, 3)
    wide = noise(rng, (h, w), (LONG, HIGH - LOW), 1.5, 14, 1.2)
    glow = np.clip(0.50 + 0.20 * sheet + 0.18 * wide, 0, 1)
    size = (1024, 512)
    return (np.stack([scaled(light, size), scaled(glow, size)], -1) * 255 + 0.5).astype(np.uint8)


def petals(seed=17, shots=8):
    rng = np.random.default_rng(seed)
    w, h, long_ = 1024, 512, 1.6
    wide, tall = w * 2, h * 2
    count = 190
    sx, sy = wide / long_, tall / (HIGH - LOW)
    place = np.stack([rng.uniform(0, long_, count), 0.97 - 0.70 * rng.random(count) ** 1.25], 1)
    flow = np.stack([rng.normal(-0.10, 0.16, count), rng.normal(0.02, 0.20, count)], 1)
    size = rng.uniform(0.014, 0.027, count) * rng.choice([1, 1, 1.25], count)
    spin = rng.normal(0, 7.0, (count, 3))
    turn = rng.uniform(0, 2 * np.pi, (count, 3))
    tone = rng.uniform(0, 1, count)
    life = rng.uniform(0.55, 1.15, count)
    n = 25
    s, t = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, n * 2))
    half = 0.47 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.72) ** 0.72 * (1 - 0.06 * t)
    notch = 0.13 * np.exp(-((s / 0.20) ** 2)) * ease(0.72, 1, t)
    px, py = s * half, t * (1 - notch) - 0.5
    pz = 0.30 * (s * half / 0.47) ** 2 + 0.16 * np.sin(np.pi * t) * -1 + 0.10 * t**2
    shade = 0.50 + 0.42 * t**1.3 - 0.10 * np.exp(-((s / 0.06) ** 2)) * (1 - t) + 0.04 * np.cos(s * 26) * (1 - 0.5 * t)
    sun = np.array([0.35, 0.72, 0.60])
    out = []

    for f in range(shots):
        k = f / (shots - 1)
        age = 0.60 * k
        color = np.zeros((tall, wide), np.float32)
        cover = np.zeros((tall, wide), np.float32)
        depth = np.full((tall, wide), -9.0, np.float32)
        for i in range(count):
            grow = (1 - ease(life[i] - 0.25, life[i], k)) if life[i] < 1 else 1 - 0.3 * k
            if grow < 0.05:
                continue
            a = turn[i] + spin[i] * age
            ca, sa = np.cos(a), np.sin(a)
            rx = np.array([[1, 0, 0], [0, ca[0], -sa[0]], [0, sa[0], ca[0]]])
            ry = np.array([[ca[1], 0, sa[1]], [0, 1, 0], [-sa[1], 0, ca[1]]])
            rz = np.array([[ca[2], -sa[2], 0], [sa[2], ca[2], 0], [0, 0, 1]])
            m = rz @ ry @ rx
            pts = np.stack([px, py, pz], -1) @ m.T * size[i] * 2 * grow
            gu, gv = np.gradient(pts, axis=1), np.gradient(pts, axis=0)
            nrm = np.cross(gu, gv)
            nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True) + 1e-9
            face = nrm @ sun
            lit = 0.44 + 0.46 * np.clip(np.abs(face), 0, 1) + 0.16 * (face > 0)
            c = np.clip(shade * lit * (0.80 + 0.35 * tone[i]), 0.02, 1)
            x = (place[i, 0] + flow[i, 0] * age + pts[..., 0]) * sx
            y = (place[i, 1] - LOW + flow[i, 1] * age + 0.03 * np.sin(age * 9 + i) + pts[..., 1]) * sy
            z = pts[..., 2]
            for ox in (0, 0.5):
                for oy in (0, 0.5):
                    fill(color, cover, depth, x, y, z + 0.1 * (i % 7), c, ox, oy)
        out.append((np.stack([scaled(np.where(cover > 0, color, 0), (w, h)), scaled(cover, (w, h))], -1) * 255 + 0.5).astype(np.uint8))

    return np.concatenate(out, 0)


def fill(color, cover, depth, x, y, z, c, ox, oy):
    h, w = cover.shape
    m = 4
    a = np.linspace(0, 1, m, endpoint=False)[:, None, None, None] + ox / m
    b = np.linspace(0, 1, m, endpoint=False)[None, :, None, None] + oy / m
    lerp = lambda f: (f[:-1, :-1] * (1 - a) * (1 - b) + f[1:, :-1] * a * (1 - b) + f[:-1, 1:] * (1 - a) * b + f[1:, 1:] * a * b).ravel()
    i, j, zz, cc = lerp(x).astype(int) % w, lerp(y).astype(int), lerp(z), lerp(c)
    ok = (j >= 0) & (j < h)
    i, j, zz, cc = i[ok], j[ok], zz[ok], cc[ok]
    order = np.argsort(zz)
    i, j, zz, cc = i[order], j[order], zz[order], cc[order]
    top = zz >= depth[j, i]
    i, j = i[top], j[top]
    color[j, i], depth[j, i], cover[j, i] = cc[top], zz[top], 1


JOBS = {
    "water": lambda: liquid(41, False),
    "venom": slime,
    "plasma": plasma,
    "void": lambda: smoke(12, False),
    "ink": lambda: smoke(51, True),
    "frost": frost,
    "bolts": bolts,
    "streaks": streaks,
    "petals": petals,
}


def run(job):
    folder, name = job
    sheet = JOBS[name]()
    path = Path(folder) / f"{name}.png"
    Image.fromarray(sheet, {2: "LA", 4: "RGBA"}[sheet.shape[2]]).save(path, optimize=True)
    return f"{name} {sheet.shape} {path.stat().st_size // 1024} KB"


if __name__ == "__main__":
    names = sys.argv[2:] or list(JOBS)
    with Pool(min(6, len(names))) as pool:
        for line in pool.imap_unordered(run, [(sys.argv[1], n) for n in names]):
            print(line, flush=True)
