import numpy as np

import sky

PAINT = {
    "alpine_eagle": dict(
        rough=0.3,
        air=6.0,
        cells=10,
        depth=0.32,
        kind="massif",
        seed=11,
        reach=(3.0, 160.0),
        angle=((3.0, 2.5), (8.0, 7.0), (20.0, 12.0), (60.0, 17.0), (160.0, 14.0)),
        sectors=((-60.0, 50.0, 0.45), (150.0, 35.0, 0.2), (60.0, 30.0, 0.12)),
        floor=0.6,
        haze=150.0,
        haze_cap=0.66,
        tint=(0.93, 0.97, 1.05),
        snow=0.3,
        line=0.22,
        lift=(1.8, 1.95, 1.62),
    ),
    "alpine_crisp": dict(
        rough=0.35,
        air=6.0,
        cells=20,
        depth=0.5,
        kind="alpine",
        seed=5,
        reach=(3.0, 160.0),
        angle=((3.0, 4.0), (10.0, 12.0), (30.0, 20.0), (80.0, 25.0), (160.0, 21.0)),
        sectors=((-120.0, 70.0, 0.3), (60.0, 70.0, 0.3)),
        floor=0.7,
        haze=80.0,
        haze_cap=0.72,
        tint=(0.82, 0.93, 1.16),
        snow=0.4,
        line=0.22,
    ),
    "desert_mesa": dict(
        rough=0.35,
        air=6.0,
        cells=40,
        depth=0.45,
        kind="mesa",
        seed=23,
        reach=(5.0, 170.0),
        angle=((5.0, 1.5), (14.0, 5.0), (40.0, 8.0), (100.0, 8.5), (170.0, 6.0)),
        sectors=((150.0, 70.0, 0.3), (-40.0, 50.0, 0.25)),
        floor=0.7,
        haze=140.0,
        haze_cap=0.65,
        tint=(1.0, 0.97, 0.98),
        snow=9.0,
        line=-1.0,
    ),
    "islands_cumulus": dict(
        rough=0.35,
        air=6.0,
        cells=18,
        depth=0.5,
        kind="islands",
        seed=37,
        reach=(14.0, 170.0),
        angle=((14.0, 0.8), (30.0, 4.0), (70.0, 6.5), (120.0, 6.0), (170.0, 4.0)),
        sectors=((-110.0, 60.0, 0.5), (60.0, 45.0, 0.35)),
        floor=0.4,
        haze=110.0,
        haze_cap=0.72,
        tint=(0.86, 0.95, 1.12),
        snow=9.0,
        line=-1.0,
    ),
    "forest_range": dict(
        rough=0.5,
        air=6.0,
        cells=22,
        depth=0.55,
        kind="range",
        seed=53,
        reach=(4.0, 160.0),
        angle=((4.0, 1.5), (14.0, 5.5), (40.0, 11.0), (100.0, 14.0), (160.0, 12.0)),
        sectors=((0.0, 60.0, 0.25), (180.0, 60.0, 0.25)),
        floor=0.7,
        haze=110.0,
        haze_cap=0.66,
        tint=(0.78, 0.92, 1.18),
        snow=0.62,
        line=0.36,
    ),
}

ROCK = {
    "alpine": (0.11, 0.105, 0.1),
    "massif": (0.22, 0.18, 0.145),
    "mesa": (0.46, 0.21, 0.1),
    "islands": (0.3, 0.27, 0.22),
    "range": (0.15, 0.15, 0.145),
}

GREEN = {
    "alpine": (0.028, 0.042, 0.036),
    "massif": (0.028, 0.042, 0.036),
    "mesa": (0.2, 0.15, 0.09),
    "islands": (0.075, 0.085, 0.045),
    "range": (0.03, 0.055, 0.04),
}

SNOW = np.array([0.84, 0.87, 0.92], np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)

    return t * t * (3 - 2 * t)


def vn(table, u, v, period):
    ui = np.floor(u).astype(np.int64)
    vi = np.floor(v).astype(np.int64)
    fu = u - ui
    fv = v - vi
    fu = fu * fu * (3 - 2 * fu)
    fv = fv * fv * (3 - 2 * fv)
    u0 = (ui % period) & 255
    u1 = ((ui + 1) % period) & 255
    v0 = vi & 255
    v1 = (vi + 1) & 255
    a = table[u0, v0]
    b = table[u1, v0]
    c = table[u0, v1]
    d = table[u1, v1]

    return (a + (b - a) * fu) * (1 - fv) + (c + (d - c) * fu) * fv


def ridged(table, u, v, period):
    return 1 - np.abs(2 * vn(table, u, v, period) - 1)


def fbm(t, u, v, period, octaves, first=0):
    total = np.zeros_like(u)
    amp = 0.5
    k = 1

    for o in range(octaves):
        total += vn(t[(first + o) % len(t)], u * k, v * k, period * k) * amp
        amp *= 0.5
        k *= 2

    return total / (1 - 0.5 ** octaves)


def massif(t, u, v, period, octaves=6):
    wu = u + (vn(t[0], u * 0.5, v * 0.5, period // 2) - 0.5) * 1.3
    wv = v + (vn(t[1], u * 0.5 + 9, v * 0.5, period // 2) - 0.5) * 1.3
    total = np.zeros_like(u)
    weight = np.ones_like(u)
    amp = 1.0
    k = 1

    for o in range(octaves):
        n = ridged(t[2 + o], wu * k, wv * k, period * k)
        n = n * n * weight
        weight = np.clip(n * 1.7, 0, 1)
        total += n * amp
        amp *= 0.5
        k *= 2

    return total / 1.6


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def shape(kind, t, u, v, period):
    if kind == "alpine":
        m = np.clip(massif(t, u, v, period), 0, 1.2)
        s = m ** 1.25

        return s, ridged(t[8], u * 8, v * 8, period * 8)

    if kind == "massif":
        m = np.clip(massif(t, u, v, period, 4), 0, 1.2)
        body = smooth(0.3, 0.8, fbm(t, u, v, period, 2, 6))
        s = m ** 1.4 * (0.35 + 0.85 * body) + 0.12 * body

        return s, ridged(t[8], u * 16, v * 6, period * 16)

    if kind == "range":
        m = np.clip(massif(t, u, v, period, 5), 0, 1.2)
        s = 0.75 * m ** 1.1 + 0.25 * fbm(t, u, v, period, 3, 5)

        return s, ridged(t[8], u * 8, v * 8, period * 8)

    if kind == "mesa":
        n = fbm(t, u, v, period, 4)
        wall = smooth(0.6, 0.63, n)
        tier = smooth(0.69, 0.71, n)
        spire = smooth(0.74, 0.76, fbm(t, u * 2 + 5, v * 2, period * 2, 3, 4)) * smooth(0.45, 0.5, n)
        far = smooth(1.4, 2.4, v) * smooth(0.42, 0.46, fbm(t, u * 0.5, v * 0.5 + 30, period // 2, 3, 6))
        gully = ridged(t[6], u * 24, v * 2, period * 24)
        talus = smooth(0.48, 0.61, n) * 0.16
        s = talus + wall * (0.42 - 0.04 * gully) + tier * 0.28 + spire * 0.55 + far * 0.35
        s = s + 0.02 * vn(t[7], u * 32, v * 32, period * 32) * smooth(0.0, 0.08, s)

        return np.clip(s, 0, 1.3), gully

    land = smooth(0.34, 0.5, fbm(t, u * 0.5 + 0.0, v * 0.5 + 40, period // 2, 3, 7))
    m = np.clip(massif(t, u, v, period, 5), 0, 1.2)
    s = land * (0.35 + 0.65 * m ** 0.8) - (1 - land) * 0.3

    return s, ridged(t[8], u * 8, v * 8, period * 8)


def colour(p, t, s, alt, detail, gully, n, u, v, period, sun, amb, lit):
    kind = p["kind"]
    rock = np.array(ROCK[kind], np.float32)
    green = np.array(GREEN[kind], np.float32)
    grain = 0.5 + (vn(t[6], u * 64, v * 16 + alt * 90, period * 64) - 0.5) * detail
    ndl = np.clip(n @ sun, 0, 1)[..., None]
    up = n[..., 1]

    if kind == "mesa":
        band = 0.82 + 0.28 * np.sin(s * 46.0 + vn(t[5], u * 2, v * 2, period * 2) * 3.0)
        top = smooth(0.72, 0.88, up)
        base = rock * (band * (0.85 + 0.3 * grain))[..., None]
        base = base * (1 - 0.45 * top[..., None]) + np.array([0.52, 0.38, 0.24], np.float32) * (0.45 * top)[..., None]
        scrub = top * smooth(0.5, 0.75, vn(t[4], u * 64, v * 64, period * 64)) * 0.5
        base = base * (1 - scrub[..., None]) + green * scrub[..., None]

        return base * (amb * (0.32 + 0.28 * up)[..., None] + lit * ndl)

    crack = smooth(0.75, 0.95, ridged(t[9], u * 48, v * 24 + alt * 110, period * 48)) * detail
    strata = 0.85 + 0.3 * vn(t[2], u * 3, alt * 160 + v * 4, period * 3)
    base = rock * ((0.7 + 0.6 * grain) * (1 - 0.55 * crack) * strata)[..., None]
    wood = np.zeros_like(s)

    if p["line"] > 0:
        line = p["line"] + 0.1 * (vn(t[5], u * 2, v * 2, period * 2) - 0.5)
        wood = smooth(line + 0.04, line - 0.05, alt) * smooth(0.3, 0.55, up)
        clump = 1 + 0.9 * (vn(t[4], u * 128, v * 64, period * 128) - 0.5) * detail
        base = base * (1 - wood[..., None]) + green * (clump * wood)[..., None]

    if kind == "massif":
        band = smooth(0.35, 0.65, vn(t[1], u * 6, alt * 45 + v * 2, period * 6))
        base = base * (1 - 0.45 * band)[..., None]

    if kind == "islands":
        scrub = smooth(0.4, 0.7, up) * smooth(0.25, 0.55, vn(t[4], u * 16, v * 16, period * 16))
        base = base * (1 - 0.75 * scrub[..., None]) + green * (0.75 * scrub)[..., None]

    if p["snow"] < 2:
        line = p["snow"] + 0.1 * (vn(t[3], u * 2, v * 2, period * 2) - 0.5)
        high = smooth(line - 0.04, line + 0.12, alt)
        flat = smooth(0.62, 0.82, up) * np.maximum(high, smooth(line * 0.6, line * 0.95, alt) * 0.6)
        chute = smooth(0.7, 0.9, gully) * smooth(line - 0.2, line, alt) * smooth(0.15, 0.35, up)
        dust = smooth(0.5, 0.7, up) * wood * (0.3 if kind == "alpine" else 0.12 if kind == "massif" else 0.0)
        snow = np.clip(np.maximum(flat, high * 0.45 * smooth(0.6, 0.9, gully)) + chute * (0.9 if kind in ("alpine", "massif") else 0.5) + dust, 0, 1)
        base = base * (1 - snow[..., None]) + SNOW * snow[..., None]

    return base * (amb * (0.3 + 0.3 * up)[..., None] + lit * ndl)


def curve(points, d):
    return np.interp(d, [q[0] for q in points], [q[1] for q in points]).astype(np.float32)


def paint(name, mapped, sun_u, sun_elev):
    p = PAINT[name]
    h, w, _ = mapped.shape
    elev = 90 - (np.arange(h) + 0.5) / h * sky.REACH * 180

    if "lift" in p:
        band = (elev > 18) & (elev < 35)
        aim = np.clip(mapped[band].reshape(-1, 3).mean(0) * np.array(p["lift"], np.float32), 0, 0.93)
        k = 0.85 * smooth(2.0, 15.0, elev)[:, None, None]
        mapped = mapped * (1 - k) + aim * k

    t = [sky.lattice(p["seed"] * 31 + k) for k in range(10)]
    over = 2
    wide = w * over
    period = p["cells"]
    phi = ((np.arange(wide) + 0.5) / wide - 0.5) * 2 * np.pi
    sun_pano = (sun_u - 0.5) * 2 * np.pi
    sun = np.array([np.cos(sun_pano) * np.cos(sun_elev), np.sin(sun_elev), np.sin(sun_pano) * np.cos(sun_elev)], np.float32)
    rel = phi - sun_pano
    env = np.full(wide, p["floor"], np.float32)

    for centre, width, gain in p["sectors"]:
        env += gain * np.exp(-(wrap(rel - np.radians(centre)) / np.radians(width)) ** 2)

    near, far = p["reach"]
    dist = np.geomspace(near, far, 2400).astype(np.float32)
    lnd = np.log(dist / near) / p["depth"]
    amax = np.tan(np.radians(curve(p["angle"], dist)))
    fog = np.clip((1 - np.exp(-dist / p["haze"])) * 0.97, 0, p["haze_cap"])
    haze_row = int(round((90 - p["air"]) / (sky.REACH * 180) * h))
    horizon = mapped[haze_row - 2 : haze_row + 3].mean(0)
    horizon = np.stack([np.convolve(np.concatenate([horizon[-64:, c], horizon[:, c], horizon[:64, c]]), np.ones(129) / 129, "valid") for c in range(3)], -1)
    tint = np.array(p["tint"], np.float32)
    blue_row = int(round((90 - 25) / (sky.REACH * 180) * h))
    amb = (0.5 * horizon.mean(0) + 0.5 * mapped[blue_row].mean(0)) * tint * 1.2
    lit = np.array([1.0, 0.93, 0.82], np.float32) * 1.3
    air_tint = 1 + (tint - 1) * 0.45
    elev = 90 - (np.arange(h) + 0.5) / h * sky.REACH * 180
    rows = np.where((elev > -2.0) & (elev < 45))[0]
    tall = 3
    er = 90 - (rows[0] + (np.arange(rows.size * tall) + 0.5) / tall) / h * sky.REACH * 180
    px = h * tall / (sky.REACH * 180)
    band = np.zeros((er.size, wide, 3), np.float32)
    cover = np.zeros((er.size, wide), np.float32)
    href = float((dist * amax).max())
    step = 512
    du = 0.02
    dv = 0.02

    for c0 in range(0, wide, step):
        sl = slice(c0, c0 + step)
        ph = phi[sl]
        u = ((ph / (2 * np.pi)) % 1.0 * period)[:, None] * np.ones_like(lnd)[None, :]
        v = np.ones_like(ph)[:, None] * lnd[None, :]
        s, gully = shape(p["kind"], t, u, v, period)
        su, _ = shape(p["kind"], t, u + du, v, period)
        sv, _ = shape(p["kind"], t, u, v + dv, period)
        amp = (dist * amax)[None, :] * env[sl, None]
        H = s * amp
        lateral = (su - s) / du * amp * period / (2 * np.pi * dist[None, :])
        radial = (sv - s) / dv * amp / (p["depth"] * dist[None, :]) + s * np.gradient(dist * amax, dist)[None, :] * env[sl, None]
        cr = np.cos(ph)[:, None]
        sr = np.sin(ph)[:, None]
        n = np.stack([-radial * cr + lateral * sr, np.ones_like(H), -radial * sr - lateral * cr], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        angle = np.degrees(np.arctan2(H, dist[None, :]))
        detail = smooth(0.1, 0.7, np.gradient(angle, axis=1) * h / (sky.REACH * 180))
        alt = H / href
        zv = v * 20 + alt * 70
        b0 = ridged(t[7], u * 40, zv, period * 40)
        bu = ridged(t[7], (u + 0.004) * 40, zv, period * 40)
        bv = ridged(t[7], u * 40, zv + 0.08, period * 40)
        rough = p["rough"] * smooth(0.02, 0.15, s) * detail
        cr2 = np.stack([-(bu - b0) / 0.16 * rough, np.zeros_like(H), -(bv - b0) / 0.08 * rough], -1)
        n = n + np.stack([cr2[..., 0] * cr - cr2[..., 2] * sr, np.zeros_like(H), cr2[..., 0] * sr + cr2[..., 2] * cr], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        col = colour(p, t, s, alt, detail, gully, n, u, v, period, sun, amb, lit)
        reach = np.maximum.accumulate(angle, 1)

        for j in range(u.shape[0]):
            m = reach[j]
            idx = np.searchsorted(m, np.maximum(er, m[0] + 0.05))
            k = np.minimum(idx, m.size - 1)
            kp = np.maximum(k - 1, 0)
            a = np.clip((er - m[kp]) / np.maximum(m[k] - m[kp], 1e-6), 0, 1)[:, None]
            f = fog[k][:, None]
            air = horizon[(c0 + j) // over] * air_tint
            cov = np.clip((m[-1] - er) * px, 0, 1) * (idx < m.size)
            band[:, c0 + j] = ((col[j, kp] * (1 - a) + col[j, k] * a) * (1 - f) + air * f) * cov[:, None]
            cover[:, c0 + j] = cov

    band = band.reshape(rows.size, tall, w, over, 3).mean((1, 3))
    cover = cover.reshape(rows.size, tall, w, over).mean((1, 3))
    target = band / np.maximum(cover[..., None], 1e-4)
    luma = target @ sky.LUMA
    target = np.clip(luma[..., None] + (target - luma[..., None]) * 1.25, 0, 0.95)
    out = mapped.copy()
    out[rows] = mapped[rows] * (1 - cover[..., None]) + target * cover[..., None]
    low = np.where(elev < 0.3)[0]
    edge = out[low[0] - 1]
    edge = np.stack([np.convolve(np.concatenate([edge[-128:, c], edge[:, c], edge[:128, c]]), np.ones(257) / 257, "valid") for c in range(3)], -1)
    out[low] = edge

    return out
