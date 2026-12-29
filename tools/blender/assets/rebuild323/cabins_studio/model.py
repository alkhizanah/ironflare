"""Five steel-framed modular offices with an open-web landing and a 7.3 m access flight."""

PBR = {"enamel": (0.56, 0.11), "zinc": (0.45, 0.42), "glazing": (0.29, 0.05)}
atlas(1024)


def paint(rgb, u, v, g, noise, key):
    cloud = noise(7, 4) * 0.5 + noise(19, 8) * 0.36 + noise(47, 19) * 0.24
    edge = np.minimum.reduce([u, 1 - u, v, 1 - v])
    drip = noise(108, 3)
    if key in ("side", "front"):
        # Shadow and lip on each folded rib. The shallow reveals continue across the dado.
        n = 14 if key == "side" else 9
        t = (u * n + 0.5) % 1 - 0.5
        rgb[v < 0.245] = [70, 91, 101]
        rgb[:] += ((cloud * 4 + drip * 3 + g * 2.5) + noise(n, 1) * 4)[:, :, None]
        rgb[:] *= (
            1
            - 0.32 * np.exp(-abs(t) * 24)
            + 0.27 * np.exp(-abs(t - 0.046) * 35)
            - 0.09 * np.exp(-abs((t + 0.26) % 0.5 - 0.25) * 62)
            - 0.36 * np.exp(-edge * 40)
            - 0.07 * np.maximum(0, drip) * np.exp((v - 1) * 6)
        )[:, :, None]
        rivet = np.hypot(t, np.minimum(abs(v - 0.032), abs(v - 0.968)) * 7)
        rgb[rivet < 0.04] *= 0.55
        rgb[(rivet < 0.027) & (t > 0)] += 65
        rgb[(v < 0.13) & (noise(140, 70) + g * 0.5 > 2.3)] = [124, 119, 107]
    elif key in ("roof", "deck", "tread"):
        phase = (u * (12 if key == "roof" else 14) + 0.5) % 1 - 0.5
        rgb[:] += (g * 5 + cloud * 5 + drip * 3)[:, :, None]
        rgb[:] *= (
            1
            - 0.24 * np.exp(-abs(phase) * 29)
            + 0.14 * np.exp(-abs(phase - 0.05) * 38)
            - 0.23 * np.exp(-edge * 35)
        )[:, :, None]
        if key != "roof":
            diamond = np.sin(tau * (u * 22 + v * 10)) * np.cos(tau * (u * 22 - v * 10))
            rgb[:] += ((diamond > 0.3) * 27 - (diamond < -0.3) * 32)[:, :, None]
    elif key.startswith("glass"):
        rgb[:] += (cloud * 6 + (v - 0.5) * 24 + noise(4, 12) * 1.7 + np.sin((u - v * 0.55) * 12) * 3)[
            :, :, None
        ]
        rgb[:] *= (1 - 0.23 * np.exp(-edge * 17))[:, :, None]
    else:
        scale = 2.9 if key in ("white", "door", "seal") else 7
        rgb[:] += ((cloud + g * 0.67 + 0.33 * noise(19, 2)) * scale)[:, :, None]
        rgb[:] *= (1 - 0.2 * np.exp(-edge * 25))[:, :, None]
        if key in ("steel", "post", "plate", "fix", "rail", "cap", "string"):
            fleck = g * 0.48 + noise(32, 24) + cloud * 0.35
            rgb[(fleck > 1.55) & (edge < 0.07)] = [107, 89, 72]
            rgb[(fleck < -1.55) & (edge < 0.055)] = [174, 176, 169]
        if key in ("post", "cap", "string", "plate"):
            rgb[:] += (
                (u < 0.038) * 21 + (u > 0.94) * 11 - (u < 0.08) * 5 + (v > 0.95) * 17 - (v < 0.065) * 12
            )[:, :, None]
        if key == "plate":
            r = np.hypot(abs(u - 0.5) - 0.306, abs(v - 0.5) - 0.295)
            rgb[r < 0.115] = [52, 54, 55]
            rgb[r < 0.082] = [157, 151, 135]
            rgb[(r < 0.063) & (v % 0.5 > 0.2)] = [209, 199, 180]


for name, x, y, w, h, base in (
    ("side", 0, 0, 640, 384, "bdbabd"),
    ("front", 640, 0, 384, 384, "c6c3c3"),
    ("roof", 0, 384, 512, 320, "5f7d8c"),
    ("deck", 512, 384, 512, 320, "777a7d"),
):
    chart(name, x, y, w, h, base, "enamel", paint)
for i, (key, rgb) in enumerate(
    dict(
        post="37383a",
        cap="537486",
        steel="505356",
        string="62656a",
        white="fbfaf7",
        door="6e838d",
        seal="20262a",
        rail="ffb700",
        glass1="4a6068",
        glass2="4e656c",
        glass3="485c66",
        glass4="4f626b",
        plate="727577",
        fix="a9a8a0",
        tread="858686",
        jamb="35424a",
    ).items()
):
    kind = (
        "glazing"
        if key.startswith("glass")
        else "zinc"
        if key in ("plate", "fix", "steel", "string", "tread", "post")
        else "enamel"
    )
    chart(key, i % 8 * 128, 704 + (i // 8) * 160, 128, 160, rgb, kind, paint)


# The pressed lap uses the upper, bare portion of the panel chart.
charts["fold"] = (712, 118, 11, 250)
finishes["fold"] = "enamel"

def frame(x, y, z, w, h, s, idx, split=False, door=False):
    # Separate wall return, painted face, gasket bed and inset glass.
    n = Y * s

    def ring(d, b):
        return [
            V((x + (a - 0.5) * (w - 2 * b), y + d * s, z + (c - 0.5) * (h - 2 * b))) for a, c in QUAD
        ]

    def rim(a, b, key):
        for k in range(4):
            face([a[k - 1], a[k], b[k], b[k - 1]], key)

    base = "jamb" if door else "white"
    b = 0.04 if door else 0.073
    outer = ring(0.074, 0)
    if s > 0:
        # The loop orientation flips on the back facade.
        def rim(a, b, key):
            for k in range(4):
                face([a[k - 1], b[k - 1], b[k], a[k]], key)

    rim(ring(0, 0), outer, base)
    crown = ring(0.074, b)
    rim(outer, crown, base)
    inset = ring(0.042, b + 0.006)
    rim(crown, inset, "seal")
    gasket = ring(0.036, b + 0.031)
    rim(inset, gasket, "seal")
    face(gasket, "glass" + str(1 + idx % 4), n)
    if split:
        block((x, y + 0.057 * s, z), (0.051, 0.06, h - 2 * b), "white", ("btu" if s < 0 else "ftu"))
    if not door:
        block(
            (x, y + 0.057 * s, z - 0.5 * h - 0.019),
            (w + 0.06, 0.151, 0.045),
            "white",
            "b" if s < 0 else "f",
        )
        if tier >= 1:
            block(
                (x, y + 0.072 * s, z + 0.5 * h + 0.01),
                (w + 0.075, 0.168, 0.036),
                "fix",
                "ub" if s < 0 else "uf",
            )
        if tier == 2:
            block((x, y + 0.126 * s, z - 0.5 * h - 0.054), (w + 0.05, 0.019, 0.045), "fix", "t")


def office(x, z, k):
    # Original centers, setbacks and 4.1 metre module pitch.
    block((x, 1, z + 0.09), (3.99, 5.99, 0.18), "post", "t")
    block((x, 0.965, z + 1.66), (3.84, 5.77, 2.96), "side", "tu", {"f": "front", "b": "front"})
    block(
        (x, 1, z + (3.265 if z else 3.27)),
        (4.006, 6.01988, 0.24998 if z else 0.26),
        "cap",
        "",
        {"t": "roof"},
    )
    block((x, 1, z + 3.136), (3.99, 5.995, 0.04), "post", "tu")
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = x + 1.91 * sx, 1 + sy * 2.909
            block((px, py, z + 1.655), (0.15, 0.151, 2.995), "post", "tu")
            if tier or z == 0:
                block((px, py, z + 0.151), (0.179, 0.174, 0.169), "plate", "u")
            if z == 0:
                block((px, py, 0.028), (0.234, 0.196, 0.056), "string", "u", {"t": "plate"})
            if tier == 2:
                block(
                    (px, py, z + 3.235),
                    (0.202, 0.198, 0.128),
                    "cap",
                    "tu",
                    {"f": "plate", "b": "plate", "w": "plate", "e": "plate"},
                )
    if tier == 2:
        # Folded roof return above the face rails.
        for sy in (-1, 1):
            strip = 1 + sy * 2.9984
            for j in range(5):
                block(
                    (x - 1.78 + j * 0.89, strip, z + 3.243),
                    (0.069, 0.023, 0.043),
                    "plate",
                    "tub" if sy < 0 else "tuf",
                )
    block((x, 1, z + 3.335), (4.022, 6.017, 0.028), "cap", "u")
    if tier:
        # Narrow outward standing laps at actual seams, sides only.
        for sx in (-1, 1):
            if (sx < 0 and k in (0, 3)) or (sx > 0 and k in (2, 4)):
                for j in range(1, 7):
                    p = 0.965 - 2.885 + 5.77 * j / 7
                    for lo, hi, mat in ((0.18, 0.905, "door"), (0.905, 3.127, "fold")):
                        block(
                            (x + sx * 1.923, p, z + (lo + hi) * 0.5),
                            (0.028, 0.023, hi - lo),
                            mat,
                            "tu" + ("w" if sx > 0 else "e"),
                        )
    frame(x - 1.075, -1.92, z + 1.887, 1.285, 1.13, -1, k, True)
    frame(x + 1.363, -1.92, z + 1.887, 0.702, 1.13, -1, k + 2)
    for j in (-1, 1):
        frame(x + j * 0.893, 3.85, z + 1.875, 1.157, 1.139, 1, k + j)
    cx = x + 0.274
    block((cx, -1.957, z + 1.317), (1.14, 0.094, 2.339), "jamb", "bu")
    block((cx, -2.009, z + 1.302), (1.018, 0.036, 2.243), "door", "b")
    frame(cx, -2.027, z + 1.827, 0.493, 0.493, -1, k + 2, door=True)
    block((cx + 0.413, -2.043, z + 1.225), (0.073, 0.039, 0.179), "plate", "b")
    block((cx + 0.348, -2.083, z + 1.226), (0.169, 0.067, 0.036), "fix", "b")
    if tier:
        for a in (0.39, 1.27, 2.21):
            block((cx - 0.512, -2.033, z + a), (0.05, 0.048, 0.14), "fix", "b")
        block((cx, -2.047, z + 0.173), (1.15, 0.154, 0.037), "tread", "b")
    if tier == 2:
        for sx in (-1, 1):
            block((cx + sx * 0.545, -2.012, z + 1.29), (0.048, 0.048, 2.25), "steel", "btu")


for k, x in enumerate((0, 4.1, 8.2, 2.05, 6.15)):
    office(x, 3.4 if k > 2 else 0, k)

# Protected joining strips on the paired uprights and full-length roof saddles.
for x, z in ((2.05, 0), (6.15, 0), (4.10, 3.4)):
    for y in (-1.899, 3.905):
        block((x, y, z + 1.656), (0.165, 0.067, 3.304), "seal", "wet")
    block((x, 1, z + 3.312), (0.113, 5.975, 0.104), "steel", "we")
    if tier:
        for y in (-1.987, 3.986):
            for h in (0.29, 3.01):
                block((x, y, z + h), (0.301, 0.044, 0.143), "plate", "b" if y < 0 else "f")


def post(x, y, h, w=0.137):
    block((x, y, h / 2), (w, w, h), "post", "tu")
    block((x, y, 0.033), (0.26, 0.22, 0.066), "plate", "u", {"t": "plate"})
    block((x, y, h - 0.014), (w + 0.09, w + 0.06, 0.066), "steel", "t")
    if tier:
        for i in (-1, 1):
            block((x + i * 0.099, y - 0.09, 0.071), (0.041, 0.041, 0.043), "fix", "u")


def channel(x, y, z, l, w, h):
    block((x, y, z), (l, w, h), "steel")
    for d in (-1, 1):
        block((x, y, z + d * h * 0.5), (l, w + 0.046, 0.036), "string", "u" if d > 0 else "t")


channel(4.1, -3.711, 3.222, 12.31, 0.201, 0.228)
block((4.1, -2.889, 3.363), (12.31, 1.834, 0.074), "steel", "", {"t": "deck"})
for j in range(7):
    x = 10.2 if j == 6 else -1.985 + j * 2.03
    block((x, -2.802, 3.22), (0.13, 1.66, 0.211), "steel", "tbf")
    if j % 2 == 0:
        # Welded knee braces carry the cantilever reaction into the four columns.
        member((x, -3.686, 2.79), (x, -3.27, 3.173), 0.089, 0.093, "steel", False)
    if tier == 2 and j < 6:
        block((x + 1.015, -2.813, 3.236), (0.075, 1.653, 0.17), "string", "tfb")
    if j % 2 == 0:
        post(x, -3.686, 3.115)
    block((x, -3.823, 3.224), (0.253, 0.05, 0.224), "plate", "b")
    if tier == 2:
        for p in (-1, 1):
            for t in (-1, 1):
                tube(
                    (x + p * 0.079, -3.838, 3.224 + t * 0.065),
                    (x + p * 0.079, -3.854, 3.224 + t * 0.065),
                    0.02,
                    6,
                    "fix",
                )
    if tier:
        block((x, -2.756, 3.118), (0.181, 1.576, 0.037), "string", "t")


# Toe plate, outer handrails, landing return.
def hand(a, b, d):
    if tier:
        tube(a, b, d * 0.5, 6 if tier == 1 else 8, "rail")
    else:
        member(a, b, d, d, "rail")


fy = -3.82
for j in range(7):
    x = -1.997 + j * 2.037
    hand((x, fy, 3.335), (x, fy, 4.515), 0.06988)
    block((x, fy, 3.464), (0.103, 0.069, 0.143), "rail", "u")
hand((10.225, -2.045, 3.38), (10.225, -2.045, 4.515), 0.06)
for h, d in ((4.5, 0.06988), (3.975, 0.045)):
    hand((-1.997, fy, h), (10.23, fy, h), d)
    hand((10.225, fy, h), (10.225, -2.045, h), d)
block((4.114, -3.791, 3.473), (12.277, 0.042, 0.158), "rail", "u")
block((10.21, -2.92, 3.473), (0.043, 1.79, 0.158), "rail", "u")

start, end = -9.25, -2.05


def climb(x):
    return 3.4 * (x - start) / (end - start)


for y in (-3.744, -2.099):
    # Vertical-cut steel cheek plates bear against the face of the terminal crossbeam.
    profile = [(start, 0.038), (start + 0.35, 0.038), (end, 3.095), (end, 3.38), (start, 0.199)]
    a = [V((x, y - 0.052, z)) for x, z in profile]
    b = [p + Y * 0.104 for p in a]
    face(a, "string", -Y)
    face(b, "string", Y)
    for j in range(len(a)):
        face([a[j - 1], b[j - 1], b[j], a[j]], "steel")
    block((-9.166, y, -0.012), (0.28984, 0.217, 0.15012), "plate")
    block((-9.152, y, 0.132), (0.198, 0.144, 0.156), "plate", "u")
    block((-2.097, y, 3.234), (0.216, 0.169, 0.292), "plate", "e")
    for x in (-7.13, -4.8):
        post(x, y, 0.044 + 3.057 * (x - start - 0.35) / (end - start - 0.35), 0.104)
    member((start, y, 0.191), (end, y, 3.363), 0.139, 0.035, "fix")
    member((start + 0.35, y, 0.055), (end, y, 3.1), 0.143, 0.038, "steel")
    if tier == 2:
        for j in range(1, 10):
            x = start + 0.724 * j
            block((x, y, climb(x) - 0.063), (0.1, 0.124, 0.08), "plate", "weut")
for j in range(19):
    x = start + (j + 0.5) * (end - start) / 19
    h = 3.4 * (j + 1) / 20
    block((x, -2.918, h - 0.042), (0.382, 1.61, 0.084), "string", "fb", {"t": "tread", "w": "fix"})
    if tier:
        block((x - 0.181, -2.918, h - 0.021), (0.032, 1.578, 0.059), "tread", "efb")
    if tier == 2:
        block((x + 0.174, -2.918, h - 0.046), (0.042, 1.58, 0.134), "steel", "fb")
for j in range(4):
    x = start + (end - start) * j / 4
    z = climb(x)
    hand((x, fy, max(0.1, z - 0.131)), (x, fy, z + 1.107), 0.065)
    block((x, -3.786, max(0.146, z - 0.067)), (0.108, 0.131, 0.112), "plate", "b")
for h, w in ((1.1, 0.062), (0.575, 0.044)):
    hand((start, fy, h), (-1.99, fy, 3.4 + h), w)
