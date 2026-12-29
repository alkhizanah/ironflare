import numpy as np
from numpy import cos, exp, sin
from PIL import Image


def field(w, h, seed):
    rng = np.random.default_rng(seed)

    def noise(nx, ny=None):
        a = rng.standard_normal((ny or nx, nx)).astype("f")
        return np.asarray(Image.fromarray(a).resize((w, h), Image.Resampling.BICUBIC))

    v, u = np.mgrid[:h, :w].astype("f")
    return (u + 0.5) / w, (v + 0.5) / h, noise, rng


def mix(a, b, w):
    t = np.clip(w, 0, 1)[..., None]
    return a * (1 - t) + np.asarray(b, np.float32) * t


def bell(x, span):
    return exp(-((x / span) ** 2))


RED, WHITE, MALE, FEMALE, FITTINGS = "Traffic red", "Chalk white", "Spigot", "Socket", "Hinge and lamps"


def rect(x, y, w, h, r):
    a, b = abs(x) - w * 0.5 + r, abs(y) - h * 0.5 + r
    return np.hypot(np.maximum(0, a), np.maximum(0, b)) + np.minimum(0, np.maximum(a, b)) - r


def body(red, end=False, cast=0):
    w, h = (448, 704) if end else (736, 800)
    u, v, n, rng = field(w, h, 4527 + 32 * red + 7 * end + 1409 * cast)
    x = (u - 0.5) * (0.64 if end else 1.02)
    z = (v - 0.011) * 1.065
    t = n(31, 35)
    grit = n(w, h)
    haze = n(8, 7)
    dust = n(119, 143)
    base = np.float32([179, 41, 22] if red else [222, 204, 190])
    tone = 1 + 0.017 * haze + 0.014 * t + 0.013 * n(57, 5) + 0.024 * grit
    # The two halves of a blow mold leave a fine, lightly abraded join.
    line = x if end else z - 0.399
    tone += 0.067 * bell(line - 0.002, 0.002) - 0.103 * bell(line, 0.002)
    if not end:
        tone += 0.079 * bell(abs(x) - 0.442, 0.010) - 0.10 * bell(abs(x) - 0.47, 0.012)
    else:
        tone -= 0.12 * bell(z - 1.04, 0.012)
    color = base * tone[..., None]
    sun = np.clip(0.05 + 0.076 * z + 0.018 * haze, 0, 1)
    color = mix(color, [216, 100, 65] if red else [249, 238, 224], sun)

    if red and not end:
        color = mix(color, [213, 77, 47], 0.457 * bell(z - 0.304, 0.081))

    def cavity(dx, dz, w, h, r, kind):
        nonlocal color
        d = rect(dx, dz, w, h, r)
        line = bell(d - 0.002, 0.006)
        face = bell(d + 0.005, 0.006)
        side = np.clip(dz / h * 2 + 0.38 * dx / w, -1, 1)
        color *= (1 + line * (0.093 - side * 0.23) - face * (0.11 + side * 0.19))[..., None]
        depth = np.clip(-d / 0.021, 0, 1)
        if kind == "reflector":
            led = np.float32([185, 180, 173] if red else [153, 11, 15])
            dots = cos(x * 981 + sin(509 * z)) * cos(z * 911)
            layer = led * (0.98 + 0.038 * dots + 0.032 * grit + 0.015 * haze)[..., None]
            wet = (0.49 + 0.12 * side + 0.026 * dust)[..., None] * base
            color = mix(color, wet, np.clip(-d * 910, 0, 1))
            color = mix(color, layer, np.clip((-d - 0.019) * 780, 0, 1))
        elif kind == "fork":
            black = (0.73 + 0.11 * t + 0.061 * grit - 0.20 * side + 0.16 * depth)[..., None] * [40, 38, 34]
            color = mix(color, black, np.clip(-d * 1090, 0, 1))
        else:
            layer = (
                base
                * (
                    (0.468 if red else 0.427)
                    + 0.179 * depth
                    - 0.129 * side
                    - 0.067 * bell(d + 0.009, 0.008)
                    + 0.025 * t
                    + 0.019 * grit
                )[..., None]
            )
            layer *= np.float32([1.064, 1.06, 1.06] if red else [1.047, 0.974, 0.884])
            color = mix(color, layer, np.clip(-d * 540, 0, 1))

    if not end:
        cavity(x, z - 0.735, 0.806, 0.229, 0.034, "reflector")
        for i in (-1, 1):
            cavity(x - 0.211 * i, z - 0.520, 0.341, 0.115, 0.049, "grip")
            cavity(x - 0.233 * i, z - 0.135, 0.254, 0.153, 0.026, "fork")
            rad = np.hypot(x - 0.405 * i, z - 0.936)
            color *= (1 - 0.47 * bell(rad, 0.025) - 0.36 * (rad < 0.017) + 0.16 * bell(rad - 0.029, 0.003))[
                ..., None
            ]
    elif not red:
        for center, width in ((0.378, 0.229), (0.755, 0.192)):
            cavity(x, z - center, width, 0.179, 0.025, "socket")
    # Dirt collects on the face underneath the two feet. Larger crusts at
    # the base break into flecks and road tar further up the sidewall.
    m = n(25, 28)
    flow = n(71, 13)
    soil = 0.087 + 0.021 * m + 0.013 * flow + 0.014 * dust + 0.017 * grit + 0.011 * haze
    spots = n(136, 158) + 0.46 * t + 0.48 * grit
    mud = np.clip((soil - z) * 81, 0, 1)
    mud = np.maximum(mud, np.clip((spots - 1.20 - z * 5.4) * 3.2, 0, 1))
    mud = np.maximum(mud, np.clip((0.45 - z) * 1.25, 0, 0.34) * np.clip(m + 0.5 * dust, 0, 1))
    earth = (0.875 + 0.178 * dust + 0.087 * haze + 0.225 * grit + 0.14 * m)[..., None] * [100, 76, 56]
    if not end:
        d = rect(abs(x) - 0.233, z - 0.135, 0.254, 0.153, 0.026)
        mud *= np.clip((d + 0.018) * 100, 0, 1)
        tone = 1 - 0.28 * bell(d - 0.009, 0.011)
        color *= tone[..., None]
    color = mix(color, earth, mud * 0.94)
    # Isolated nicks, gouges and rubbing from transport.
    for _ in range(119):
        cx, cz = rng.uniform(-0.48, 0.48), rng.uniform(0, 1.04)
        s = rng.uniform(0.003, 0.062)
        ix, iy = int((cx / (0.64 if end else 1.02) + 0.5) * w), int((cz / 1.065 + 0.011) * h)
        if ix < 0 or ix >= w:
            continue
        reg = np.s_[max(0, iy - 32) : iy + 32, max(0, ix - 50) : ix + 50]
        a = x[reg] - cx
        b = z[reg] - cz - a * rng.uniform(-1.5, 1.5) + 0.00068 * dust[reg]
        mark = bell(a, s * 0.51) * bell(b, rng.uniform(0.0008, 0.0027)) * (grit[reg] > -0.6)
        color[reg] = mix(color[reg], [53, 41, 38] if rng.random() > 0.28 else [239, 215, 192], 0.349 * mark)
    return color


def paired_faces(red):
    # Bake each module's wear independently. Two 544 x 540 islands fit
    # inside the original 736 x 800 texel budget, with unchanged materials.
    tiles = []
    for cast in range(2):
        data = body(red, cast=cast)
        tile = Image.fromarray(np.clip(data, 0, 255).astype("uint8"))
        tiles.append(np.asarray(tile.resize((544, 540), Image.Resampling.LANCZOS)))
    return np.concatenate(tiles, axis=1)


def fittings():
    u, v, n, _rng = field(256, 256, 124)
    g = n(256)
    result = np.empty(u.shape + (3,), dtype="f")
    for k, base in enumerate(([44, 40, 38], [128, 117, 109], [191, 97, 0], [230, 126, 1])):
        y = v * 4 - k
        mark = (y > 0) & (y < 1)
        tone = 0.984 + 0.044 * g + 0.102 * bell(y - 0.819, 0.057) - 0.19 * bell(y - 0.091, 0.044)
        if k >= 2:
            tone += 0.074 * sin(u * 238) + 0.093 * bell(y - 0.56, 0.176)
        elif k == 1:
            tone += 0.33 * cos(y * 4.22) + 0.14 * bell(y - 0.712, 0.096)
        else:
            tone += 0.06 * sin(u * 185)
        result[mark] = (tone[..., None] * base)[mark]
    return result


maps = {
    RED: (lambda: paired_faces(True), 0.596, 0.167),
    WHITE: (lambda: paired_faces(False), 0.619, 0.122),
    MALE: (lambda: body(True, True), 0.61, 0.152),
    FEMALE: (lambda: body(False, True), 0.61, 0.152),
    FITTINGS: (fittings, 0.47, 0.048),
}
