import numpy as np

DEFAULT = {
    "zenith": 1.0,
    "horizon": 0.8,
    "gexp": 1.0,
    "below": 0.35,
    "nadir": 0.15,
    "warm": 0.04,
    "key": 3.0,
    "key_az": 200.0,
    "key_el": 45.0,
    "key_size": 25.0,
    "top": 2.0,
    "top_size": 30.0,
    "rim": 0.0,
    "rim_az": 20.0,
    "rim_el": 20.0,
    "floor": 0.4,
    "exposure": 0.0,
}

KEYS = list(DEFAULT)


def lobe(x, y, z, az, el, size):
    a = np.radians(az)
    e = np.radians(el)
    d = np.array([np.cos(e) * np.sin(a), np.sin(e), np.cos(e) * np.cos(a)])
    c = x * d[0] + y * d[1] + z * d[2]
    s = np.cos(np.radians(size))

    return np.clip((c - s) / (1 - s) * 4.0, 0.0, 1.0)


def radiance(p, x, y, z):
    q = dict(DEFAULT)
    q.update(p)
    up = np.clip(y, 0.0, 1.0) ** max(q["gexp"], 0.05)
    sky = q["horizon"] + (q["zenith"] - q["horizon"]) * up
    down = np.clip(-y, 0.0, 1.0) ** 0.5
    ground = q["below"] + (q["nadir"] - q["below"]) * down
    base = np.where(y >= 0, sky, ground)
    w = q["warm"]
    tint = np.array([1 + w, 1.0, 1 - w])
    out = base[..., None] * tint
    out = out + (q["key"] * lobe(x, y, z, q["key_az"], q["key_el"], q["key_size"]))[..., None] * tint
    out = out + (q["top"] * lobe(x, y, z, 0.0, 89.9, q["top_size"]))[..., None] * tint
    out = out + (q["rim"] * lobe(x, y, z, q["rim_az"], q["rim_el"], 15.0))[..., None] * tint

    return np.maximum(out, 0.0)
