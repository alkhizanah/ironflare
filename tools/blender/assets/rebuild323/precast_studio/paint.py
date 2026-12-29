import numpy as np
from numpy import exp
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


CAST = "Slipform cement"
CUT = "Diamond cut aggregate"
CORE = "Hollow core lining"
OAK = "Bearing battens"
STEEL = "Lifting rod"


def slab():
    # Top and bottom consume the lower band. Six individually cast strips
    # in the upper band give the long sides independent blowhole patterns.
    w, h = 1456, 832
    u, v, n, r = field(w, h, 70356)
    fine = n(w, h)
    tone = (
        1 + 0.094 * fine + 0.054 * n(528, 340) + 0.033 * n(156, 99) + 0.022 * n(29, 21) + 0.019 * n(11, 261)
    )
    fv = (v - 0.36) / 0.106
    band = np.minimum(fv % 1, 1 - fv % 1)
    # Mild bleaching along the upper chamfer, dirt retained on the bottom one.
    lip = fv % 1
    tone += np.where(
        v > 0.36,
        0.096 * bell(lip - 0.91, 0.055) - 0.137 * bell(lip - 0.075, 0.059) - 0.043 * bell(band, 0.042),
        0,
    )
    # Pinholes and paste ridges. Keep coarse aggregate off all form faces.
    for _ in range(2000):
        x, y = r.integers(5, w - 5), r.integers(5, h - 5)
        patch = np.s_[y - 4 : y + 5, x - 4 : x + 5]
        d = np.hypot(u[patch] * w - x, (v[patch] * h - y) * r.uniform(0.65, 1.45))
        radius = r.uniform(0.5, 1.85)
        tone[patch] -= np.clip((radius - d + 0.42) * 1.85, 0, 1) * r.uniform(0.27, 0.84)
        tone[patch] += 0.15 * bell(d - radius - 0.44, 0.45)
    # Worn saw edges on the two ends of each form.
    cut = np.minimum(u, 1 - u)
    tone *= 1 - 0.30 * bell(cut, 0.0038) + 0.099 * bell(cut - 0.005, 0.0021)
    hue = n(48, 29)
    # The outward pair of castings have two distinct batches of paste.
    side = np.where((fv % 2 < 1)[..., None], np.float32([179, 164, 149]), np.float32([212, 193, 174]))
    colour = np.where((v < 0.36)[..., None], np.float32([204, 189, 175]), side)
    return tone[..., None] * colour + hue[..., None] * np.float32([2, 0.8, -0.9])


def saw():
    w, h = 576, 160

    def one(seed, wet):
        u, v, n, r = field(w, h, seed)
        x, z = (u - 0.5) * 0.75, (v - 0.5) * 0.20
        grit = n(w, h)
        chips = n(243, 69)
        tone = 1 + 0.124 * grit + 0.084 * chips + 0.055 * n(108, 30) + 0.039 * n(43, 9)
        rgb = tone[..., None] * np.float32([124, 115, 104] if wet else [158, 140, 122])
        # Fractured ochre, quartz and grey aggregate embedded in cement paste.
        tones = np.float32(
            [[100, 85, 72], [86, 78, 67], [118, 79, 44], [168, 121, 74], [218, 210, 199], [201, 191, 166]]
        )
        for _ in range(1500):
            i, j = r.integers(6, w - 6), r.integers(6, h - 6)
            patch = np.s_[j - 5 : j + 6, i - 5 : i + 6]
            dx = u[patch] * w - i
            dz = v[patch] * h - j + dx * r.uniform(-0.75, 0.75)
            dist = np.hypot(dx, dz * r.uniform(0.73, 1.4)) + 0.26 * grit[patch] - r.uniform(0.5, 3.12)
            weight = np.clip(0.52 - dist, 0, 1)
            colour = tones[r.integers(0, len(tones))] * (1 + 0.085 * grit[patch])[..., None]
            rgb[patch] = mix(rgb[patch], colour, weight) + bell(dist - 0.66, 0.54)[..., None] * 19
        # Only the final millimeters of the circular rim use a cutout. The
        # inner wall is a continuous, independently UV'd open tube.
        d = np.hypot(np.minimum(abs(x), abs(abs(x) - 0.21)), z) - 0.056 + 0.00065 * chips
        rgb *= (1 + 0.331 * bell(d - 0.0038, 0.0028) - 0.367 * bell(d, 0.0018))[..., None]
        return np.dstack((rgb, 255 * (d >= 0)))

    # Alternate ends include the darker, damp cuts and drier, dusty ones.
    return np.concatenate([one(7064 + k, k < 3) for k in range(6)])


def lining():
    u, v, n, _r = field(512, 132, 4773)
    depth = 3.5 * np.minimum(u, 1 - u)
    rough = 1 + 0.095 * n(512, 132) + 0.085 * n(232, 58) + 0.03 * n(36, 15)
    value = 0.68 + 0.32 * exp(-depth * 1.86)
    # Damp, darker cement just inside the core. Reserve the top quarter
    # of this swatch for the floor and angled wall of each socket.
    value *= 1 - 0.66 * bell(depth, 0.084)
    value = np.where(v > 0.756, 0.29 + 0.40 * bell(v - 0.791, 0.048), value)
    return (rough * value)[..., None] * [221, 210, 194]


def wood():
    u, v, n, _r = field(736, 384, 17838)
    grain = n(736, 384)
    wave = n(16, 12)
    section = np.hypot((u - 0.368) * 1.91, v - 0.963)
    rings = np.sin(section * 446 + 0.83 * wave + 0.49 * grain)
    end = 1 + 0.107 * rings + 0.089 * n(310, 12) + 0.168 * grain + 0.062 * n(38, 14)
    end -= 0.32 * bell(u - 0.315 - 0.005 * wave, 0.0037) + 0.3 * bell(v - 0.816 - 0.003 * wave, 0.0038)
    vein = np.sin(v * 368 + 0.82 * wave + 0.22 * n(262, 149))
    tone = 1 + 0.087 * vein + 0.156 * grain + 0.041 * n(260, 17) + 0.08 * n(42, 212) + 0.057 * n(15, 12)
    for x, y in [(0.22, 0.12), (0.13, 0.42), (0.83, 0.31), (0.95, 0.56)]:
        d = np.hypot((u - x) * 1.41, v - y)
        tone -= 0.42 * bell(d, 0.021) + 0.32 * bell(d - 0.03, 0.005)
    tone -= 0.39 * bell(v - 0.183 - 0.009 * wave, 0.0042) + 0.28 * bell(v - 0.46 - 0.005 * wave, 0.004)
    return np.where((v > 0.67)[..., None], end[..., None] * [130, 98, 64], tone[..., None] * [144, 107, 73])


def metal():
    _u, _v, n, _r = field(256, 128, 1352)
    scale = 1 + 0.18 * n(132, 62) + 0.125 * n(26, 8) + 0.24 * n(256, 128) + 0.07 * n(14, 99)
    return scale[..., None] * [72, 66, 60]


maps = {
    CAST: (slab, 0.94, 0.128),
    CUT: (saw, 0.96, 0.096),
    CORE: (lining, 0.96, 0.088),
    OAK: (wood, 0.87, 0.135),
    STEEL: (metal, 0.54, 0.41),
}
