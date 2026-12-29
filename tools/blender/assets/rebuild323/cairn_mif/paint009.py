"""Paint a continuous ribbon of weathered granite for each slab, plus quartz faces and snow."""

from pathlib import Path
from PIL import Image
import numpy as np

D = Path("/home/siduck/ssd/tmp/cairn_mif_009")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(90366)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 1 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or max(2, int(H * w / W)), w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def rock(c, scale, vertical):
    def field(f):
        return noise(int(f * scale))

    micro = noise(W, H)
    crystal = field(548)
    mica = field(224)
    clusters = field(43)
    band = field(13)
    planes = field(6)
    russet = field(21)
    pits = 0.42 * crystal + 0.27 * mica + 0.11 * clusters + 0.14 * micro
    shade = (
        1
        + 0.105 * band
        + 0.067 * planes
        + 0.09 * clusters
        + 0.117 * mica
        + 0.095 * crystal
        + 0.13 * micro
    )
    # Feldspar, schist bands and shallow iron staining along the splitting planes.
    base = tone(c, shade)
    base = mix(
        base, tone((135, 96, 60), shade), 0.41 * russet + 0.19 * band + 0.31 * planes + 0.34 * pits - 0.3
    )
    base = mix(
        base,
        tone((60, 59, 58), shade),
        0.53 * mica + 0.3 * crystal + 0.18 * planes + 0.22 * clusters - 0.53,
    )
    offset = 0.017 * band + 0.0017 * clusters + 0.0007 * mica + 0.00031 * micro
    s = x * scale
    t = y * scale * H / W
    wave = s * 0.61 + t * 0.79 + offset + 0.023 * planes
    veining = np.sin(wave * 48 + 0.37 * russet)
    for angle in rng.uniform(-1.3, 1.2, 2):
        phase = 7.3 * (
            s * np.sin(angle) + t * np.cos(angle) + offset * 0.46 + rng.random() + 0.003 * russet
        )
        a = phase - np.floor(phase) - 0.5
        presence = np.clip(0.32 + 0.38 * field(10) + 0.28 * band + 0.29 * mica, 0, 1)
        base *= (
            1
            - presence * (0.65 * exp(a / 0.012) + 0.139 * exp(a / 0.03) - 0.36 * exp((a - 0.02) / 0.015))
        )[:, :, None]
    quartz = 0.79 * crystal + 0.37 * micro + 0.59 * mica + 0.4 * clusters + 0.28 * exp(veining / 0.34)
    base = mix(base, tone((189, 181, 173), 1 + 0.115 * micro), 1.07 * (quartz - 1.17))
    base = mix(
        base,
        tone((225, 216, 194), shade),
        0.38 * exp(veining / 0.14) * np.clip(0.44 * band + 0.44 * mica + 0.22, 0, 1),
    )
    base = mix(base, (39, 36, 32), 0.84 * (-0.85 * micro - 0.59 * crystal - 0.41 * mica - 1.09))
    lichen = field(64) + 0.61 * clusters + 0.27 * micro
    base = mix(base, tone((135, 139, 99), shade), 2.88 * (lichen - 2.23))
    base = mix(
        base, tone((167, 129, 58), shade), 2.6 * (0.63 * lichen + 0.51 * russet + mica * 0.48 - 2.11)
    )
    if vertical:
        rel = y + 0.018 * clusters + 0.042 * band
        ao = 1 - 0.47 * exp(rel / 0.16) - 0.19 * exp((rel - 1) / 0.08) + 0.084 * exp((rel - 0.725) / 0.11)
        base *= ao[:, :, None]
        frost = rel + 0.097 * mica + 0.04 * crystal + 0.042 * micro + 0.058 * russet + 0.042 * band
        base = mix(base, tone((214, 219, 227), 1 + 0.078 * micro), (frost - 1.105) * 12)
    return base * 0.891


canvas(1792, 178)
palette = [
    (115, 108, 99),
    (94, 89, 81),
    (131, 119, 106),
    (151, 142, 130),
    (91, 86, 81),
    (109, 106, 101),
    (121, 109, 93),
]
photo(
    "Granite",
    np.concatenate(
        [rock(c, k, True) for c, k in zip(palette, [2.84, 2.43, 2.11, 1.97, 1.72, 1.48, 1.34])], axis=0
    ),
)
canvas(768, 768)
photo("Feldspar", rock((125, 117, 104), 0.89, False))
# A feathered rim of old, shadowed crystals at the base of the snow.
canvas(512, 256)
grain = noise(398)
clot = noise(103)
f = 1 + 0.024 * noise(14) + 0.037 * noise(44) + 0.045 * clot + 0.079 * grain
depth = y + 0.055 * noise(26) + 0.052 * grain + 0.06 * clot + 0.07 * noise(7, 2)
f *= 1 - 0.104 * exp((depth - 0.132) / 0.13)
slush = tone((146, 139, 134), f + 0.12 * grain + 0.09 * clot)
photo(
    "Snow",
    mix(slush, tone((216, 224, 237), f - 0.112 * np.maximum(0, -grain - 1.17)), (depth - 0.132) * 16),
)
