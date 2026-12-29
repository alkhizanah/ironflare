"""One-piece tapered PVC cone, raised retroreflective wrap and a recycled rubber base."""

PBR = {"PVC": (0.34, 0), "reflective sleeve": (0.235, 0.31), "rubber": (0.84, 0)}
atlas(768)
IOR = {"PVC": 1.145}


def paint(rgb, u, v, g, noise, key):
    cloudy = noise(13, 11) * 0.45 + noise(44, 34) * 0.28 + noise(86, 76) * 0.27
    grit = noise(159, 128) + 0.65 * g + 0.55 * cloudy

    def stain(tone, mask):
        w = np.clip(mask, 0, 1)[:, :, None]
        rgb[:] = rgb * (1 - w) + np.array(tone) * w

    if key == "PVC":
        rgb[:] += (cloudy * 4 + g * 3.5 + noise(18, 3) * 1.7)[:, :, None]
        # Mould parting line, a few intersecting road scrapes, caked earth around the foot.
        seam = abs(u - 0.244)
        rgb[:] += ((seam < 0.0017) * 21 - ((seam > 0.0017) & (seam < 0.004)) * 12)[:, :, None]
        for x, y, scale, slope in (
            (0.11, 0.19, 0.085, 0.63),
            (0.736, 0.17, 0.078, -0.48),
            (0.537, 0.77, 0.023, 0.7),
            (0.284, 0.299, 0.041, 0.4),
            (0.18, 0.842, 0.054, -0.54),
        ):
            drift = v - y - (u - x) * slope + (u - x) ** 2 * 0.69 + cloudy * 0.0018
            d = ((u - x) / scale) ** 2 + (drift / 0.019) ** 2
            scratch = (1 - d) * np.maximum(0, np.cos(drift * 638) + 0.6 * grit)
            stain((255, 196, 123), scratch * 0.65)
        foot = np.exp(-v * 20)
        stain((124, 96, 72), foot * (0.92 + 0.53 * grit + noise(19, 8) * 0.4))
        stain((41, 32, 28), (grit > 1.29) * foot * 0.67)
        stain((231, 199, 157), (grit < -1.2) * foot)
        stain((255, 214, 144), (grit > 3.2) * 0.67)
        stain((78, 46, 25), (grit < -3.45) * 0.73)
        rgb[:] *= (1 - 0.2 * np.exp(-v * 136))[:, :, None]
    elif key == "wrap":
        # Microscopic bands of prism cells break up the broad grazing highlight.
        cell = np.sin(2 * pi * u * 111) * np.cos(2 * pi * v * 47)
        rgb[:] += (17 * g + cloudy * 5 + cell * 26)[:, :, None]
        edge = np.minimum(v, 1 - v)
        rgb[:] *= (1 - 0.174 * np.exp(-edge * 115))[:, :, None]
        stain((99, 76, 53), ((u < 0.009) & (u > 0.004)) * 0.52)
        stain((253, 240, 217), (u < 0.004) * 0.42)
        stain((121, 86, 49), (grit > 2.96) * 0.63)
    elif key == "bore":
        rgb[:] *= (0.43 + v * 0.81 + 0.084 * g)[:, :, None]
    elif key == "rim":
        rgb[:] += (g * 4 + cloudy * 2 + 24 * np.sin(pi * v))[:, :, None]
    else:
        rgb[:] += (g * 11 + cloudy * 11 + noise(79, 16) * 3)[:, :, None]
        if key == "top":
            r = np.hypot(u - 0.5, v - 0.5)
            shoulder = np.exp(-abs(r - 0.394) * 36)
            stain((115, 99, 79), 0.39 * shoulder * (grit + 1.1))
            rgb[:] *= (1 - 0.43 * np.exp(-abs(r - 0.395) * 130))[:, :, None]
            wear = np.minimum.reduce((u, 1 - u, v, 1 - v))
        else:
            wear = abs(v - 0.713) * 0.61
            rgb[:] *= (1 - 0.36 * np.exp(-v * 9))[:, :, None]
        stain((161, 134, 109), np.exp(-wear * 15) * (0.57 + 0.68 * grit))
        stain((33, 30, 27), grit < -1.97)
        stain((174, 157, 139), (grit > 2.77) * 0.87)


for key, x, y, w, h, c, mat in (
    ("PVC", 0, 0, 512, 576, "e54900", "PVC"),
    ("wrap", 0, 576, 512, 192, "fff7f3", "reflective sleeve"),
    ("top", 512, 0, 256, 256, "4b443e", "rubber"),
    ("sole", 512, 256, 256, 192, "2b2625", "rubber"),
    ("rim", 512, 448, 256, 128, "d44601", "PVC"),
    ("bore", 512, 576, 256, 192, "452314", "PVC"),
):
    chart(key, x, y, w, h, c, mat, paint)


# A chamfered square with the corner cuts carried down the vertical rubber skirt.
def octagon(r, c, z):
    q = r - c
    return [
        (x, y, z) for x, y in ((-q, -r), (q, -r), (r, -q), (r, q), (q, r), (-q, r), (-r, q), (-r, -q))
    ]


sole = octagon(0.175, 0.014, 0)
bend = octagon(0.172, 0.014, 0.037)
top = (
    octagon(0.16, 0.011, 0.055)
    if tier == 2
    else [(0.16 * (2 * s - 1), 0.16 * (2 * t - 1), 0.055) for s, t in QUAD]
)


def sideuv(i, upper):
    s = (i // 2) * 0.137
    left, right = (0.921, 0.979) if i % 2 else (s * 0.32, 1 - s * 0.27)
    lo, hi = (0.68, 1) if upper else (0, 0.68)
    return [(left, lo), (right, lo), (right, hi), (left, hi)]


for i in range(8):
    j = (i + 1) % 8
    face([sole[i], sole[j], bend[j], bend[i]], "sole", uv=sideuv(i, False))
    if tier == 2:
        face([bend[i], bend[j], top[j], top[i]], "sole", uv=sideuv(i, True))
    elif i % 2:
        face([bend[i], bend[j], top[j // 2]], "sole", uv=sideuv(i, True)[:3])
    else:
        face([bend[i], bend[j], top[(i // 2 + 1) % 4], top[i // 2]], "sole", uv=sideuv(i, True))
face(top, "top", Z, [(0.5 + x / 0.32, 0.5 + y / 0.32) for x, y, z in top])
face(sole, "sole", -Z)

# The wrap has its own PBR lobe and sits 0.8 mm above continuous plastic.
n = (12, 16, 17)[tier]


def ring(z, r):
    return [(-r * sin(tau * j / n), r * cos(tau * j / n), z) for j in range(n)]


def band(a, b, key, v0=0, v1=1, smooth=True):
    for j in range(n):
        k = (j + 1) % n
        face(
            [a[j], a[k], b[k], b[j]],
            key,
            uv=[((j + s) / n, v0 + (v1 - v0) * t) for s, t in QUAD],
            soft=smooth,
        )


def radius(z):
    return 0.127 - (z - 0.055) * (0.09 / 0.69)


a = ring(0.055, 0.127)
if tier == 2:
    band(ring(0.055, 0.132), ring(0.062, radius(0.062)), "PVC", 0, 0.013, False)
    a = ring(0.062, radius(0.062))
shoulder = ring(0.744, radius(0.744))
band(a, shoulder, "PVC", 0.013 if tier == 2 else 0, 1)
band(ring(0.29, radius(0.29) + 0.0008), ring(0.495, radius(0.495) + 0.0008), "wrap")
opening = ring(0.75, 0.0295)
if tier:
    roll = ring(0.7486, 0.0353)
    band(shoulder, roll, "rim", 0, 0.48, False)
    band(roll, opening, "rim", 0.48, 1, False)
else:
    band(shoulder, opening, "rim", 0, 1, False)
for j in range(n):
    face(
        [opening[j], opening[(j + 1) % n], (0, 0, 0.668)],
        "bore",
        uv=[(j / n, 1), ((j + 1) / n, 1), ((j + 0.5) / n, 0)],
    )
