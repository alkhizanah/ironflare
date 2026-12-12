"""Bake the Frontier Town pigment field in map metres, sampled at terrain-build time."""
from pathlib import Path
import zlib

import numpy as np


SIZE = 320
EXTENT = 104.0
rng = np.random.default_rng(1848)
scale = (SIZE - 1) / (EXTENT * 2)
z, x = np.mgrid[-EXTENT:EXTENT:complex(SIZE), -EXTENT:EXTENT:complex(SIZE)]


def band(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def field(dx, dz):
    freq = np.fft.fftfreq(SIZE) * (2 * np.pi * scale)
    kernel = np.exp(-0.5 * ((freq[:, None] * dz) ** 2 + (freq[None, :] * dx) ** 2))
    data = np.fft.ifft2(np.fft.fft2(rng.normal(size=x.shape)) * kernel).real
    return np.clip(data / data.std(), -2.8, 2.8)


def mix(image, color, coverage):
    return image + (color - image) * coverage[:, :, None]


def drainage(nodes):
    best = np.full(x.shape, 1e3)
    for (ax, az), (bx, bz) in zip(nodes, nodes[1:]):
        ex, ez = bx - ax, bz - az
        t = np.clip(((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - ex * t, z - az - ez * t))
    return best


def street(image, offset, run, width, extent):
    # Dust is swept off the compact track and collects in discontinuous ribbons
    # outside each wheel path. The track meanders with the street, not the grid.
    wiggle = np.sin(run * 0.114 + 0.7) * .43 + macro * .25
    dist = np.abs(offset)
    centre = (1 - band(width - 1, width + 1.8, dist + mid * .5)) * extent
    clay = np.array([181, 142, 107]) + (mid * 7.5 + grit * 6.2)[:, :, None]
    image = mix(image, clay, centre * .94)
    for side in (-1, 1):
        lane = offset - side * width * .42 - wiggle
        trace = np.minimum(np.abs(lane - .95), np.abs(lane + .95))
        worn = .66 + .31 * band(-1.1, .9, mid + .32 * macro)
        bank = (1 - band(.15, .51, np.abs(trace - .82))) * worn
        rut = (1 - band(.26, .81, trace)) * worn
        depth = band(-.7, 1.14, grit * .48 + mid * .72)
        image = mix(image, np.array([222, 184, 137]), bank * centre * .64)
        image = mix(image, np.array([122, 94, 74]), rut * centre * (.65 + depth * .20))
    berm = (1 - band(.45, 2.08, np.abs(dist - width - .74 + mid * .45))) * extent
    image = mix(image, np.array([207, 175, 131]), berm * (.34 + .23 * band(-1, 1, grit)))
    # Silt and straw settle among the rough gravel at the edge of a lane.
    # Keep these broken verge patches away from the wheel paths.
    gravel = band(.12, 1.41, grit * .64 + mid * .48 + macro * .37)
    return mix(image, np.array([124, 111, 87]), berm * gravel * .62 * band(width, width + 1.5, dist))


macro, mid, grit = field(6, 9), field(2.1, 1.5), field(.5, .7)
veins = field(1.1, 6.4)
base = np.full((SIZE, SIZE, 3), [193, 160, 122], dtype=float)
# Broad buff sand sheets interlock with orange iron-bearing soil. Fine bands of
# pale caliche recur inside the alluvial fans, not uniformly across the desert.
base = mix(base, np.array([167, 119, 84]), band(-.45, 1.7, macro + mid * .35) * .82)
base = mix(base, np.array([218, 195, 157]), band(.25, 1.75, -macro + veins * .35) * .68)
rim = band(37, 73, np.maximum(abs(x), abs(z)))
fan = band(-.35, 1.4, mid + macro * .48 + veins * .32) * rim
base = mix(base, np.array([155, 118, 92]), fan * .75)
sills = np.abs(veins * .75 + mid * .33 + macro * .35)
caliche = (1 - band(.08, .55, sills)) * band(-.2, 1.4, grit + macro * .42)
base = mix(base, np.array([205, 180, 145]), caliche * fan * .65)
base += (grit * 4 + mid * 2.5)[:, :, None]

# The wash cuts through the western rock as a pale central bed, two darker
# flood bars and an irregular oxidised bank. It fans out at the spring.
wash = drainage([(-50, 44), (-60, 26), (-68, 10), (-61, -10),
                 (-69, -28), (-63, -48), (-72, -70)])
wd = wash + veins * .61
base = mix(base, np.array([145, 117, 93]), (1 - band(5, 8, wd)) * .76)
floor = np.array([201, 181, 146]) + (grit * 5.1 + veins * 6.4)[:, :, None]
base = mix(base, floor, 1 - band(2.3, 5.2, wd))
bar = np.abs(wd - 2.8 - np.sin(z * .12) - .53 * mid)
base = mix(base, np.array([147, 130, 111]), (1 - band(.15, 1.24, bar)) * .66)

# The hard-packed parade, turnouts and cross streets meet the softer drifting
# sand at asymmetric shoulders, with washed patches on the unused verges.
main = x - 8 * np.sin(z * .022)
for d, run, reach in [(z + 30, x, 45), (z - 28, x, 46),
                      (x + 34, z, 33), (x - 42, z, 34)]:
    base = street(base, d, run, 3.65, 1 - band(reach - 2, reach + 6, np.abs(run)))
base = street(base, main, z, 6.3, 1 - band(75, 83, np.abs(z)))

market = np.hypot((x-24) * .94, z-10)
base = mix(base, np.array([166, 138, 105]) + (grit * 5.4)[:, :, None], 1 - band(8, 14, market + mid * .8))
base = mix(base, np.array([139, 112, 85]), (1 - band(.28, 1.0, np.abs(market - 5.3 - mid * .28))) * .58)
mine_x = 16 + 8 * np.sin(-60 * .022)
debris = np.hypot((x - mine_x - 4) * .82, (z + 61) * 1.16)
ore = np.array([132, 119, 107]) + (grit * 8.3 + mid * 7.2)[:, :, None]
base = mix(base, ore, (1 - band(5.5, 15, debris + 1.4 * mid)) * .92)
tail = (1 - band(.2, 2.7, np.abs(x - mine_x - 7 + (z + 60) * .42) + .32 * grit))
base = mix(base, np.array([151, 104, 78]), tail * (1 - band(7, 17, debris)) * .75)
yard = np.maximum(np.abs((x - 56.7) / 6.8), np.abs((z + 37.5) / 5.3))
base = mix(base, np.array([152, 115, 83]) + (grit * 6)[:, :, None], 1 - band(.72, 1.23, yard + mid * .08))

ox, oz = x + 58, z - 57
angle = np.arctan2(oz, ox)
shore = np.hypot(ox, oz) - 10.5 - 1.8 * np.sin(2 * angle + .6) - 1.1 * np.sin(3 * angle - 1)
margin = shore + mid * .85
cover = band(-.28, .96, veins * .64 + mid * .45 + np.sin(angle * 3.0))
base = mix(base, np.array([135, 142, 91]), (1 - band(2.5, 10.5, margin)) * (.36 + .6 * cover))
base = mix(base, np.array([126, 114, 90]), 1 - band(.4, 3.2, margin))
base = mix(base, np.array([151, 134, 104]), 1 - band(-2.4, -.5, margin))
# The outermost terrain shares the horizon's sandy foot colour.
base = mix(base, np.array([199, 170, 130]), band(86, 104, np.maximum(abs(x), abs(z))) * .78)

crowns = [(-76, 91, 1.12), (-47, 89, 1.08), (-20, 92, 1.0), (36, 90, 1.14), (64, 92, 1.06), (91, 54, 1.1),
          (90, 23, 1.04), (92, -9, .96), (90, -42, 1.14), (73, -91, 1.1), (44, -90, 1.04), (17, -92, .98),
          (-35, -90, 1.12), (-64, -92, 1.06), (-91, -47, 1.1), (-89, -17, 1.02), (-92, 16, .96), (-90, 47, 1.08)]
scree = np.zeros_like(x)
for cx, cz, s in crowns:
    reach = 12 + 14 * s
    d = np.hypot(x - cx, z - cz) / reach + macro * .06 + mid * .05
    scree = np.maximum(scree, 1 - band(.18, .72, d))
streaks = band(-.4, 1.2, veins * .8 + macro * .5)
talus = np.array([158, 116, 86]) + (macro * 6)[:, :, None]
base = mix(base, talus, scree * (.45 + .3 * streaks))
base = mix(base, np.array([132, 98, 76]), band(.62, 1, scree) * .5)
edge = np.maximum(abs(x), abs(z))
along = np.where(abs(x) > abs(z), z * np.sign(x), -x * np.sign(z))
rills = band(.35, .85, np.sin(along * .42 + macro * 2.2 + veins * .8) * .5 + .5) * band(77, 88, edge)
base = mix(base, np.array([170, 128, 94]), rills * (.28 + .22 * band(-.5, 1, macro)))

# Shallow rainwater collects in compacted ruts and hollows around the main street.
# The margins stay irregular when the field is sampled by the ground bake.
puddles = np.zeros_like(x)
for cx, cz, rx, rz in (
    (-3.1, -39.6, 2.45, 1.65),
    (-4.5, -33.7, 1.4, 2.4),
    (1.0, -22.0, 2.9, 1.45),
    (-1.4, -12.8, 1.45, 2.1),
    (3.0, 1.0, 2.45, 1.05),
    (17.8, 7.4, 2.1, 1.35),
    (21.6, 13.7, 1.9, 1.1),
    (6.8, 29.1, 2.35, 1.35),
):
    edge = np.hypot((x - cx - (z - cz) * .23) / rx, (z - cz) / rz)
    broken = edge + grit * .27 + mid * .12
    puddles = np.maximum(puddles, 1 - band(.56, 1.08, broken))

damp = band(.06, .75, puddles)
base *= (1 - .16 * damp)[:, :, None]
crust = np.array([150, 118, 90]) + (grit * 5.5 + mid * 3.0)[:, :, None]
base = mix(base, crust, band(.55, .95, puddles) * .42)
# Keep the field lossless. The green plane and its colour differences compress
# more efficiently after predicting each row from the row above it.
rgb = np.uint8(np.clip(np.rint(base), 0, 255))
green = rgb[:, :, 1]
planes = np.stack((green, rgb[:, :, 0] - green, rgb[:, :, 2] - green))
planes[:, 1:, :] -= planes[:, :-1, :]
out = Path(__file__).resolve().parents[3] / "src/shared/maps/frontier_ground.zlib"
encoder = zlib.compressobj(9, strategy=zlib.Z_HUFFMAN_ONLY)
out.write_bytes(encoder.compress(planes.tobytes()) + encoder.flush())
