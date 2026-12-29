from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path("/home/siduck/ssd/tmp/firepit_mif_016")
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(1606)
tau = 2 * np.pi


def grid(w, h=None):
    global x, y, width, height
    width, height = w, h or w
    y, x = np.mgrid[0:height, 0:width].astype("f")
    x = (x + 0.5) / width
    y = (y + 0.5) / height


def noise(w, h=None):
    v = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(
        Image.fromarray(v).resize((width, height), Image.Resampling.BICUBIC)
    )


def bell(t):
    return np.exp(-t * t)


def scale(rgb, s):
    return np.float32(rgb) * s[..., None]


def tint(a, b, t):
    return a + (np.float32(b) - a) * np.clip(t, 0, 1)[..., None]


def save(name, data, size=None):
    tex = Image.fromarray(np.uint8(np.clip(data[::-1], 0, 255)))
    if size:
        tex = tex.resize(size, Image.Resampling.LANCZOS)
    tex.save(OUT / (name + ".jpg"), quality=89, subsampling=0, optimize=True)


def fieldstone():
    # Twelve UV islands corresponding to the twelve stations around the pit.
    grid(384, 320)
    colors = [
        (84, 75, 64),
        (99, 81, 65),
        (104, 97, 90),
        (89, 85, 81),
        (70, 65, 60),
        (98, 88, 78),
        (95, 85, 71),
        (102, 92, 86),
        (82, 70, 63),
        (115, 104, 98),
        (91, 84, 75),
        (108, 104, 99),
    ]
    atlas = np.zeros((height * 3, width * 4, 3), "f")
    for i, color in enumerate(colors):
        a, b, c, d = noise(6), noise(24), noise(83), noise(270, 249)
        atom = noise(width, height)
        cleave = x * 0.62 - y * 0.48 + 0.013 * b + 0.004 * c + 0.001 * d
        pattern = 1 + 0.102 * a + 0.105 * b + 0.085 * c + 0.173 * d + 0.167 * atom
        tone = scale(color, pattern)
        mica = 0.84 * d + 0.74 * c + 0.62 * atom + 0.47 * b
        tone = tint(tone, [35, 32, 30], (-mica - 1.04) * 0.89)
        iron = 0.52 * a + 0.53 * b + 0.41 * noise(48) + 0.52 * noise(125)
        tone = tint(tone, scale([141, 96, 56], pattern), (iron - 0.76) * 0.67)
        tone = tint(tone, [177, 170, 156], (mica - 1.28) * 0.71)
        tone = tint(
            tone, [218, 208, 185], (atom + 0.78 * noise(125) + 0.78 * c - 2.16) * 0.95
        )
        moss = 1.01 * noise(16) + 0.58 * noise(76) + 0.42 * noise(210) + 0.34 * atom
        tone = tint(tone, scale([128, 121, 64], pattern), (moss - 2.16) * 1.74)
        for j in range(3):
            plane = (
                cleave + x * rng.uniform(-1.1, 1.1) + rng.uniform(-0.1, 0.7)
            ) % 1 - 0.5
            chip = bell(plane / 0.0034) * 0.59 - bell((plane - 0.006) / 0.004) * 0.3
            tone = scale(tone, 1 - chip * np.clip(0.56 + 0.47 * noise(8), 0, 1))
        tone *= np.float32(
            {
                0: (0.861, 0.84, 0.803),
                1: (1.07, 0.974, 0.888),
                4: (1.077, 1.064, 1.025),
                11: (0.74, 0.718, 0.711),
            }.get(i, (0.94, 0.923, 0.918))
        )
        if i == 11:
            # Pale diagonal feldspar intrusion across the front-left slab.
            q = x - 0.625 + 0.385 * y + 0.009 * noise(9) + 0.003 * noise(81)
            tone = scale(tone, 1 - 0.48 * bell((q + 0.043) / 0.008))
            tone = tint(
                tone,
                scale([168, 144, 119], 1 + 0.06 * a + 0.071 * d + 0.11 * atom),
                (0.036 - abs(q) + 0.004 * c + 0.002 * d) * 242 + 0.37,
            )
        if i in (1, 4, 7):
            trace = np.sin((x + 0.017 * a + 0.004 * b + 0.002 * d) * 32 + y * 5 + i)
            tone = tint(tone, [175, 150, 117], 0.18 * bell(trace / 0.15))
        # The cold exterior gets tiny grains of ice. The inner face uses
        # another island with only wet graphite and soot.
        if i in (2, 6, 11):
            melt = (
                ((x - 0.38) / 0.26) ** 2
                + ((y - 0.57) / 0.092) ** 2
                - 0.35 * b
                - 0.24 * d
                - 0.15 * c
            )
            tone = tint(tone, [183, 188, 193], (0.65 - melt) * 1.85)
        tone = scale(tone, 1 - 0.37 * bell((y - 0.084 + 0.02 * b) / 0.129))
        u, v = i % 4, i // 4
        atlas[v * height : (v + 1) * height, u * width : (u + 1) * width] = tone
    save("Granite", atlas * 0.898, (1152, 960))
    grid(512)
    grain = (
        1
        + 0.125 * noise(12)
        + 0.132 * noise(56)
        + 0.16 * noise(148)
        + 0.191 * noise(512)
    )
    p = scale([48, 43, 42], grain)
    p = tint(p, [92, 79, 67], (noise(187) + 0.53 * noise(55) - 1.08) * 0.65)
    p = tint(p, [20, 17, 16], (-noise(167) - 0.45 * noise(59) - 0.67) * 0.84)
    save("Soot", p)
    grid(192)
    save(
        "Crust",
        scale(
            [173, 176, 186],
            1 + 0.037 * noise(18) + 0.048 * noise(128) + 0.035 * noise(192),
        ),
    )


def charcoal():
    grid(640, 896)
    fine = noise(width, height)
    fibres = x + 0.002 * noise(7, 8) + 0.001 * noise(26, 17) + 0.0006 * noise(81, 55)
    bands = np.sin(fibres * 901 + 0.5 * noise(49, 7))
    timber = scale(
        [125, 87, 55],
        1
        + 0.114 * noise(166, 8)
        + 0.119 * noise(54, 7)
        + 0.092 * bands
        + 0.08 * fine
        + 0.077 * noise(351, 30),
    )
    cambium = np.maximum(0, noise(137, 11) + 0.32 * noise(228, 45) - 0.84)
    timber = scale(timber, np.clip(1 - 0.61 * cambium, 0.12, 1))
    # Carbonization splits across and along the grain at unequal intervals.
    warp = (fibres + 0.003 * noise(24, 32)) * 10
    seam = (warp + 0.014 * noise(64, 112)) % 1
    cross = (
        y * 8.3
        + 0.48 * np.sin(np.floor(warp) * 7.9)
        + 0.12 * noise(14, 7)
        + 0.024 * noise(32)
        + 0.011 * noise(168)
    ) % 1
    u = np.minimum(seam, 1 - seam)
    v = np.minimum(cross, 1 - cross)
    coal = scale(
        [75, 66, 61],
        1
        + 0.28 * noise(12, 20)
        + 0.125 * noise(58, 29)
        + 0.096 * bands
        + 0.12 * noise(127)
        + 0.131 * fine,
    )
    crack = np.minimum(u * 1.22, v * 1.38)
    coal = scale(
        coal, 1 - 0.89 * bell(crack / 0.055) + 0.26 * bell((crack - 0.085) / 0.035)
    )
    coal = tint(coal, [13, 10, 9], np.maximum(0, noise(117, 20) - 1.14) * 0.89)
    heat = (
        y
        + 0.148 * np.cos(tau * x)
        + 0.062 * noise(7, 11)
        + 0.032 * noise(62)
        + 0.018 * fine
    )
    char = tint(timber, coal, (heat - 0.30) * 7)
    glow = bell(crack / 0.023) * np.clip(
        0.75 * noise(9, 12) + 0.59 * noise(22, 42) + 1.42 * heat - 1.37, 0, 1
    )
    char = tint(char, [243, 71, 9], glow)
    # Split sapwood remains on the upward face. A thin hot seam under
    # the bark catches reflected light from the embers.
    bark = np.minimum(x, 1 - x)
    char = tint(
        char,
        scale(timber, 0.88 + 0.16 * noise(25, 8)),
        np.clip((0.112 - bark + 0.012 * noise(31, 13)) * 94, 0, 1)
        * np.clip((0.76 - y) * 4, 0, 1),
    )
    char = tint(
        char,
        [238, 74, 12],
        0.55
        * bell((bark - 0.114 + 0.004 * noise(22, 5)) / 0.005)
        * np.clip((y - 0.4) * 4, 0, 1),
    )
    save("Pine", char * np.float32([0.793, 0.825, 0.941]), (448, 640))
    grid(192)
    a, b = (x - 0.491), (y - 0.451)
    r = np.hypot(a, b) + 0.006 * noise(12) + 0.002 * noise(48)
    cut = scale(
        [111, 76, 45],
        1 + 0.137 * np.sin(147 * r + noise(9)) + 0.087 * noise(85) + 0.076 * noise(192),
    )
    angle = np.arctan2(b, a)
    for j in range(7):
        kink = angle - rng.uniform(-3.12, 3.12) + 0.013 * noise(9)
        cut = scale(
            cut,
            1
            - 0.72
            * bell(kink / 0.017)
            * np.clip((r - rng.uniform(0.09, 0.39)) / 0.05, 0, 1),
        )
    save("Heartwood", scale(cut, 1 - 0.73 * np.clip((r - 0.369) * 15, 0, 1)))


def ash():
    grid(896)
    r = np.hypot(x - 0.5, y - 0.5)
    fines = noise(896)
    grains = noise(292)
    chunks = noise(62)
    glow = np.clip(1 - r * 3.85 + 0.29 * noise(12) + 0.14 * noise(43), 0, 1) * bell(
        r / 0.256
    )
    powder = scale(
        [69, 63, 61],
        1 + 0.135 * noise(6) + 0.211 * noise(37) + 0.17 * grains + 0.168 * fines,
    )
    cinder = chunks + 0.37 * noise(142) + 0.14 * grains
    powder = tint(powder, [19, 16, 16], (cinder - 0.44) * 2.41)
    powder = tint(powder, [145, 134, 125], (-cinder + 0.52 * grains - 1.64) * 0.7)
    powder = scale(powder, 1 - 0.67 * np.clip((r - 0.394) * 12, 0, 1))
    powder = tint(powder, [141, 39, 9], glow * 0.75)
    coals = np.abs(cinder - 0.21) + 0.09 * fines
    powder = tint(powder, [255, 99, 8], bell(coals / 0.152) * glow * 1.63)
    save("Ash", powder, (640, 640))


def tongues():
    # Bake the original corner tints into individual triangle islands.
    # A continuous three-dimensional heat field modulates translucency,
    # preserving the captured silhouette and all ordered vertex positions.
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from hearth_flame import flame

    n = 64
    pixels = np.zeros((n * 9, n * 10, 4), "f")
    v, u = (np.mgrid[:n, :n].astype("f") + 0.5 - 4) / (n - 8)
    for i, f in enumerate(flame()):
        vertices = np.float32([list(p) + list(c) for p, c in f])
        blend = (
            vertices[0]
            + u[..., None] * (vertices[1] - vertices[0])
            + v[..., None] * (vertices[2] - vertices[0])
        )
        a, b, z = blend[:, :, :3].transpose(2, 0, 1)
        t = i // 30
        h = (z - (0.18, 0.18, 0.16)[t]) / (0.88, 0.60, 0.44)[t]
        dx = a - (-0.04, 0.09, -0.1)[t]
        dy = b - (-0.03, 0.03, 0.09)[t]
        wave = (
            dx * 37
            + dy * 20
            + 1.36 * np.sin(15 * z + dy * 13 + t)
            + 0.23 * np.sin(34 * z + dx * 49)
        )
        ribbon = np.sin(wave) + 0.31 * np.sin(65 * dy - 22 * z + dx * 48)
        thread = bell(ribbon / 0.27)
        trans = np.clip((1.1 - h) * 1.32, 0, 1) * (
            0.027 + 1.036 * bell(ribbon / 0.622) + 0.29 * thread
        )
        trans *= np.clip(h * 10, 0.0, 1.0)
        trans *= 0.91 + 0.14 * np.sin(wave * 3 + 4 * h) ** 2
        base = blend[:, :, 3:] * np.float32([1.23, 0.792, 0.29])
        heat = tint(base, [244, 81, 5], 0.18 + 0.37 * bell((h - 0.23) / 0.29))
        heat = tint(heat, [253, 169, 12], thread * 0.86)
        block = pixels[
            n * (i // 10) : n * (i // 10 + 1), n * (i % 10) : n * (i % 10 + 1)
        ]
        block[:, :, :3] = heat
        block[:, :, 3] = np.clip(trans, 0, 1) * 255
    Image.fromarray(np.uint8(np.clip(pixels[::-1], 0, 255))).save(OUT / "Flame.png")


if __name__ == "__main__":
    fieldstone()
    charcoal()
    ash()
    tongues()
