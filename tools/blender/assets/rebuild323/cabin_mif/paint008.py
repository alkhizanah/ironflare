"""Original wood, cut rings, fractured granite, snow, glass and hardware for 008."""

import sys
from math import cos, sin
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "alpine_mif"))
import paint as alpine
from paint import exp, tone, mix, noise, grain

D = alpine.D = Path("/home/siduck/ssd/tmp/cabin_mif_008")
D.mkdir(exist_ok=True)
R = np.random.default_rng(311)
u = R.uniform


def grid(res):
    global x, y, n
    alpine.canvas(res)
    x, y, n = alpine.x, alpine.y, res


def photo(name, rgb):
    # Packed sRGB albedos. Keep the available texel density on the most
    # visible roof and log surfaces and share identical assets across LODs.
    image = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))
    size = {
        "Ice": 128,
        "Snow": 192,
        "Granite": 256,
        "Deck": 512,
        "Oxide": 192,
        "Growth": 256,
        "Shade": 320,
        "Shutter": 320,
        "Gable": 640,
        "Plinth": 384,
        "Glass": 512,
        "Stonework": 640,
    }.get(name)
    if size:
        image = image.resize(
            (size, round(size * image.height / image.width)), Image.Resampling.LANCZOS
        )
    quality = {"Pine": 85, "Crust": 84}.get(name, 87)
    image.save(D / (name + ".jpg"), quality=quality, subsampling=0, optimize=True)


def logwood():
    grid(1024)
    g = grain()
    # Exposed core has irregular gray patches, long splits and distorted annual rings.
    g = mix(g, g * np.float32([0.75, 0.83, 0.94]), 0.55 + 0.35 * noise(18, 7))
    g *= np.clip(
        1 + 0.066 * noise(83, 9) + 0.058 * noise(7, 4) + 0.036 * noise(110, 34),
        0.75,
        1.23,
    )[:, :, None]
    for j in range(55):
        k = u(0.003, 0.995)
        a = u(0, 0.92)
        b = a + u(0.033, 0.41)
        z = np.maximum(0, np.sin(np.pi * np.clip((y - a) / (b - a), 0, 1)))
        path = x - k - 0.0016 * np.sin(y * 52 + j) - 0.00036 * np.sin(y * 224 + j)
        width = u(0.00062, 0.00195) * z
        dark = exp(path / (width + 0.00001)) * z
        light = exp((path - width * 1.7) / 0.001) * z
        g *= np.clip(1 - dark * 0.84 + light * 0.32, 0.15, 1.5)[:, :, None]
    gray = g.mean(axis=2)
    g = 0.61 * g + 0.39 * tone((1.09, 0.965, 0.853), gray)
    g *= np.float32([1.003, 0.941, 0.871])
    # Three strips wrap the logs. Bake occlusion where the courses bear
    # against the ones above and below. Leave a warm highlight along the belly.
    t = np.cos(6 * np.pi * x)
    shade = 0.96 - 0.49 * exp((t + 0.326) / 0.29) + 0.109 * exp((t + 1) / 0.13)
    # The three complete cylindrical unwraps carry separate weathering for
    # sheltered, north-facing and sun-exposed logs. Keep the ring joints dark.
    patina = noise(238, 47) * 0.074 + noise(147, 118) * 0.076 + noise(71, 25) * 0.064
    pine = g * (shade * (1 + patina))[:, :, None]
    gain = np.float32([[1.30, 1.345, 1.39], [1.266, 1.327, 1.375], [0.94, 0.995, 1.053]])
    pine *= gain[(3 * x).astype(int)]
    # Feather the repeat as the long face of each log can cross it twice.
    band = n // 14
    pine[:band] = mix(pine[:band], pine[-1:-band-1:-1], (1 - y[:band] * n / band) ** 2)
    photo("Pine", pine)
    photo(
        "Shade",
        np.asarray(
            Image.fromarray(np.uint8(np.clip(g * 0.624, 0, 255))).resize((384, 512))
        ),
    )
    photo(
        "Joinery",
        np.asarray(
            Image.fromarray(
                np.uint8(np.clip(g * (1 + patina)[:, :, None]
                                * np.float32([1.353, 1.462, 1.563]), 0, 255))
            ).resize((512, 768))
        ),
    )
    grid(512)
    rad = (
        np.hypot(x - 0.47, y - 0.535)
        + 0.007 * noise(8)
        + 0.0025 * noise(37)
        + 0.001 * noise(86)
    )
    col = (
        1
        + 0.11 * noise(64)
        + 0.066 * noise(19)
        + 0.092 * noise(n)
        + 0.075 * np.sin(rad * 316)
        + 0.044 * np.sin(rad * 156)
    )
    col -= 0.33 * np.maximum(rad - 0.385, 0) * 8 + 0.34 * exp((rad - 0.46) / 0.012)
    for t, L in [
        (2.217, 0.43),
        (0.49, 0.28),
        (-1.8, 0.37),
        (-0.623, 0.19),
        (2.79, 0.155),
    ]:
        s = (x - 0.47) * cos(t) + (y - 0.535) * sin(t)
        d = (
            (y - 0.535) * cos(t)
            - (x - 0.47) * sin(t)
            + 0.013 * noise(11)
            + 0.002 * noise(74)
        )
        w = 0.0015 + np.clip((s - 0.46 + L) / L, 0, 1) * 0.014
        col *= 1 - 0.85 * exp(d / w) * np.clip((s + L - 0.46) * 35, 0, 1)
    photo("Growth", tone((155, 114, 75), col))


def stones():
    grid(384)
    fine = 0.082 * noise(69) + 0.081 * noise(188) + 0.101 * noise(n) + 0.08 * noise(12)
    photo(
        "Granite",
        tone((120, 111, 101), 1 + fine + 0.095 * noise(6) + 0.06 * noise(331)),
    )


def surface():
    grid(512)
    f = 1 + 0.021 * noise(9) + 0.018 * noise(24) + 0.018 * noise(62) + 0.024 * noise(n)
    photo("Snow", tone((201, 213, 250), f))
    grid(384)
    f = 0.08 * noise(12) + 0.074 * noise(49) + 0.062 * noise(n)
    photo(
        "Oxide",
        mix(
            tone((52, 49, 49), 1 + f),
            tone((136, 87, 52), 1 + f),
            np.maximum(0, noise(35) + 0.34 * noise(n) - 1.25),
        ),
    )
    photo(
        "Ice",
        tone(
            (162, 186, 209),
            1 + 0.064 * noise(84, 3) + 0.024 * noise(n) + 0.16 * np.sin(22 * x),
        ),
    )
    g = mix(
        tone((54, 68, 84), 1 + 0.051 * noise(17)),
        (134, 155, 174),
        y * 0.52 + 0.11 * noise(8),
    )
    im = Image.fromarray(np.uint8(g))
    p = ImageDraw.Draw(im)
    for i in range(24):
        xc = u(-40, n + 40)
        h = u(0.23, 0.91) * n
        dark = u(0.7, 1.17)
        c = tuple(round(a * dark) for a in [30, 38, 48])
        for j in range(28):
            t = j / 27
            z = n - h + h * t
            w = h * (0.015 + t * 0.22) * u(0.54, 1.28)
            p.polygon(
                [
                    (xc, z - h * 0.087),
                    (xc - w, z + h * 0.1),
                    (xc, z + h * 0.068),
                    (xc + w, z + h * 0.1),
                ],
                c,
            )
    g = np.asarray(im) * np.float32(
        (
            1
            + 0.028 * noise(n)
            + 0.021 * noise(83, 23)
            - 0.43 * exp(np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) / 0.049)
        )[:, :, None]
    )
    # A thin frost bloom catches sky light at window edges. Pane reflections in
    # the deep porch and on the exposed wall are packed side by side.
    edge = np.minimum(np.minimum(x, 1-x), np.minimum(y, 1-y))
    flecks = np.clip(noise(60, 69) + 0.63 * noise(134) + 0.39 * noise(n) - 0.84, 0, 2)
    frost = flecks * (0.14 + 0.6 * exp((edge - 0.15) / 0.115))
    g = g * (1 + 0.077 * noise(n) + 0.117 * noise(51, 82))[:, :, None]
    pane = g * np.float32([1.51, 1.50, 1.44]) + tone((69, 81, 99), frost)
    exterior = g * np.float32([0.535, 0.469, 0.397]) + tone((34, 37, 41), frost)
    exterior += np.float32([1, 2, 3])
    photo("Glass", np.concatenate([pane, exterior], axis=1))


def outfitting():
    # Raised board edges, small splits, milled grain and corroded nail holes.
    grid(768)
    boards = grain()
    photo("Deck", alpine.planks(boards) * np.float32([1.04, 1.03, 1.02]))
    gable = (
        alpine.planks(boards)
        * (1 - 0.38 * exp(y / 0.14) - 0.3 * exp((1 - y) / 0.037))[:, :, None]
    )
    photo("Gable", gable * np.float32([0.975, 0.952, 0.908]))
    grid(384)
    worn = grain()
    wear = 0.39 * noise(80, 13) + 0.28 * noise(156, 87) + 0.23 * noise(334) - 0.44
    red = mix(worn * np.float32([0.954, 0.686, 0.772]), worn, wear)
    seam = (x * 3.0 + 0.008 * noise(31, 9)) % 1
    shade = (
        1
        - 0.58 * exp(seam / 0.026)
        - 0.34 * exp((1 - seam) / 0.025)
        + 0.26 * exp((seam - 0.047) / 0.02)
    )
    photo("Shutter", red * shade[:, :, None] * np.float32([0.86, 0.93, 1.05]))
    # Fitted, irregular granite courses on the tall chimney and porch plinth.
    grid(768)
    y1 = y * 11 + 0.061 * noise(14, 12) + 0.026 * noise(52) + 0.012 * noise(112)
    row = np.floor(y1).astype(int)
    x1 = (
        x * 5.0
        + R.uniform(-0.46, 0.46, 11)[row % 11]
        + 0.043 * noise(17)
        + 0.019 * noise(76)
    )
    key = (row % 11) * 5 + np.floor(x1).astype(int) % 5
    sy, sx = y1 % 1, x1 % 1
    distance = np.minimum(np.minimum(sx, 1 - sx) * 2.1, np.minimum(sy, 1 - sy))
    n1 = R.uniform(0.72, 1.24, 55)[key]
    f = (
        1
        + 0.075 * noise(27)
        + 0.118 * noise(n)
        + 0.091 * noise(154)
        + 0.062 * noise(12)
    )
    f *= (
        1
        - 0.57 * exp(distance / 0.064)
        + 0.24 * exp((sy - 0.108) / 0.067)
        - 0.29 * exp((sy - 0.9) / 0.08)
    )
    grey = mix(
        tone((141, 137, 135), f * n1),
        tone((143, 123, 104), f * n1),
        0.35 + noise(8) * 0.33,
    )
    # Dampened stone courses under the sills have a much darker contact band.
    # Keep the plinth tiling continuously across the whole width of the porch.
    damp = 0.655 - 0.141 * exp((y - 0.63) / 0.051)
    grit = 1 + 0.084 * noise(215) + 0.12 * noise(n)
    stone = grey * grit[:, :, None]
    photo("Stonework", stone * np.float32([1.015, .994, .955]))
    photo("Plinth", stone * damp[:, :, None])
    # One atlas, three independently drifted pitches. The little pockets
    # cut through the lip to reveal the slate and break the shadow at thaw.
    grid(1024)
    crust = []
    for lane, height in enumerate((420, 402, 202)):
        def field(nx, ny):
            native = R.normal(size=(ny,nx)).astype("f")
            return np.asarray(Image.fromarray(native).resize((1024,height), Image.Resampling.BICUBIC))

        v = np.linspace(0,1,height,dtype="f")[:,None]
        u0 = np.linspace(0,1,1024,dtype="f")[None,:]
        # A broad run of settled powder changes depth across the roof, then
        # smaller, broken granules pick up light on the leeward ridges.
        wind = field(7, 4)
        facets = field(27, 11)
        crustlets = field(77, 29)
        chips = field(174, 72)
        powder = field(496, max(80, height // 2))
        frost = field(1024, height)
        relief = (0.024 * wind + 0.031 * facets + 0.042 * crustlets
                  + 0.042 * chips + 0.033 * powder + 0.023 * frost)
        for wave, r, s, amount in ((facets,7,1,.038), (crustlets,4,-2,.044),
                                    (chips,2,1,.04), (powder,1,0,.031)):
            relief += (1.42*amount) * (np.roll(wave,(r,s),axis=(0,1)) - wave)
        edge = .979 + .005 * field(24,3) + .004 * field(89,7) + .003 * powder
        trough = (v-edge)/.021
        shade = (.183 if lane!=2 else .091) + relief * (2.78 if lane!=2 else 1.71)
        shade += .49 * exp(trough) - .18 * exp(trough + 1.94)
        shade -= .275 * exp((v-.029)/.045)
        shade += .083 * exp((u0-.935)/.085) * exp((v-.09)/.17)
        if lane == 0:
            shade += .068 * exp((v - .918) / .037)
        top = tone((249, 253, 255),1 + .013*frost)
        rgb = mix(top, (84, 119, 198), shade)
        open_edge = np.clip((v-edge + .004*chips - .002)*62, 0, .91)
        rgb = mix(rgb, (68, 60, 56), open_edge)
        crust.append(rgb)
    photo("Crust", np.concatenate(crust,axis=0))
    grid(256)
    photo(
        "Lead",
        tone(
            (77, 81, 88),
            1 + 0.044 * noise(23) + 0.058 * noise(207) + 0.051 * noise(12, 6),
        ),
    )


if __name__ == "__main__":
    logwood()
    stones()
    surface()
    outfitting()
