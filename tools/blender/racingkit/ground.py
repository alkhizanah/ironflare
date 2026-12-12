"""Paint the Highway arena in map metres and bake its repeating relief channels."""

from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import etc_mips

rng = np.random.default_rng(1966)
size = 384
z, x = np.mgrid[-104 : 104 : complex(size), -104 : 104 : complex(size)]


def noise(n, rx, rz):
    f = np.fft.fftfreq(n) * 2 * np.pi
    a = np.fft.ifft2(
        np.fft.fft2(rng.normal(size=(n, n)))
        * np.exp(-0.5 * ((f[:, None] * rz) ** 2 + (f[None, :] * rx) ** 2))
    ).real
    return a / a.std()


def fade(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blend(color, mask):
    global ground
    ground += (color - ground) * mask[:, :, None]


wide = noise(size, 13, 19)
grit = noise(size, 1.1, 1.4)
wind = noise(size, 5.8, 2.6)
ground = np.full(x.shape + (3,), [193, 157, 115.0], float)
blend([218, 186, 145], fade(-0.5, 1.4, wide + wind * 0.37) * 0.9)
blend([154, 123, 98], fade(0.3, 1.7, -wide + wind * 0.32) * 0.83)
ground += (grit * 3.2 + wind * 3.5)[:, :, None]
qx, qz = abs(x) - 34, abs(z) - 28
ring = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - 26
street = np.minimum(np.where(abs(z) < 54, abs(x), 999), np.where(abs(x) < 60, abs(z), 999))
# Drought-tolerant ground cover follows shallow drainage down the verge.
scrub = fade(0.1, 1.9, wide * 0.75 - wind * 0.67 + grit * 0.2) * fade(6, 11, street) * fade(9, 14, abs(ring))
blend([126, 132, 88], scrub * 0.87)
bend = (qx > 0) & (qz > 0)
blend(
    np.array([161, 151, 131]) + (grit * 9 + wind * 7)[:, :, None],
    bend * (1 - fade(14, 17, ring + wind * 0.31)) * fade(8, 10, ring),
)
# Forecourts use clipped corners with material transitions following each business.
for cx, cz, w, h, pigment in [
    (-29, 22, 16, 10, [145, 139, 128]),
    (30, 23, 17, 10, [151, 148, 134]),
    (-28, -17, 18, 8, [139, 133, 123]),
    (29, -16, 19, 8, [145, 137, 124]),
    (-23, -42, 14, 4, [133, 131, 122]),
    (23, -42, 14, 4, [133, 131, 122]),
]:
    ux, uz = abs(x - cx) - w + 2, abs(z - cz) - h + 2
    dist = np.hypot(np.maximum(ux, 0), np.maximum(uz, 0)) + np.minimum(np.maximum(ux, uz), 0) - 2
    blend(np.array(pigment) + (wind * 3.4 + grit * 2.5)[:, :, None], 1 - fade(-0.35, 0.65, dist))
# Heat-worn arterial asphalt, oil-dark wheel paths and a dust line at the seal.
for lat, width, road in ((street, 6, [93, 93, 90]), (abs(ring), 7.5, [80, 82, 81])):
    edge = lat - width
    blend(
        np.array([177, 155, 124]) + (wind * 7)[:, :, None],
        (1 - fade(0.2, 2.8, edge + wind * 0.25)) * fade(-1, -0.2, edge),
    )
    blend(np.array(road) + (wide * 2.6 + wind * 2 + grit * 2)[:, :, None], 1 - fade(-0.25, 0.25, edge))
    wheels = abs(lat - 2.9 - 0.32 * wind)
    blend([53, 56, 55], (1 - fade(0.35, 1.5, wheels)) * (0.31 + 0.23 * fade(-1, 1, wide)))
# Pit-box boundaries, painted only on the service apron inside the Jersey barriers.
bay = (abs(x) > 12) & (abs(x) < 34) & (z > -44.5) & (z < -38.7)
stripe = np.minimum(abs((abs(x) - 13 + 4.5) % 9 - 4.5), abs(z + 39.2))
blend([205, 178, 112], bay * (1 - fade(0.11, 0.42, stripe)) * (0.68 + 0.24 * fade(-1, 1, grit)))
(ROOT / "src/shared/maps/racing_ground.rgb").write_bytes(
    np.clip(np.rint(ground), 0, 255).astype("u1").tobytes()
)

# 2.38 m per tile. Filtered aggregate and isolated coarse chips replace the
# default rock polygons. All channels wrap continuously and share one sampler.
n = 256
fine = noise(n, 0.45, 0.45)
stone = noise(n, 1.9, 1.5)
sand = noise(n, 3.8, 1.7)
asphalt = 128 + fine * 16 + stone * 7 + fade(1.1, 1.9, stone) * 17
channels = [
    128 + noise(n, 1.6, 5) * 20 + fine * 11,
    128 + stone * 15 + fine * 16,
    128 + sand * 12 + fine * 13,
    asphalt,
]
packed = Image.fromarray(np.uint8(np.clip(np.stack(channels, -1), 0, 255)))
out = ROOT / "src/client/assets/textures"
packed.save(out / "racing_ground.png", optimize=True)
etc_mips(out / "racing_ground.etc", packed, True)
