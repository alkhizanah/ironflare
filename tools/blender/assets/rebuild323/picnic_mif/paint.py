"""Seeded mountain larch grain, worn end cuts, ironwork and displaced snow."""

from pathlib import Path

import numpy as np
from deposits import PATCHES, SEATS, drift_radius
from PIL import Image

D = Path("/home/siduck/ssd/tmp/picnic_mif")
D.mkdir(exist_ok=True)
R = np.random.default_rng(2642)
u = R.uniform


def sheet(w, h):
    global x, y, W, H
    W, H = w, h
    y, x = np.mgrid[0:H, 0:W].astype("f")
    x /= W
    y /= H


def n(w, h):
    a = R.normal(size=(h, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def g(t):
    return np.exp(-t * t)


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def mix(a, b, t):
    return a + (np.float32(b) - a) * np.clip(t, 0, 1)[:, :, None]


def write(name, m):
    if isinstance(m, list):
        m = np.concatenate(m)
    Image.fromarray(np.uint8(np.clip(m, 0, 255))).save(D / (name + ".jpg"), quality=94, subsampling=0)


def larch(color, gray):
    # Knotted fibres deflect around knots. Fine splits run along this grain.
    t = y + 0.032 * n(5, 3) + 0.008 * n(16, 7) + 0.0028 * n(34, 18)
    knot = 0
    for _ in range(5):
        i = (x - u(0.04, 0.98)) / u(0.005, 0.021)
        j = (y - u(-0.22, 1.20)) / u(0.042, 0.116)
        r = np.hypot(i, j)
        t += 0.092 * j * g(r / 2)
        knot += g(r / 0.73) * (-0.47 - 0.3 * np.cos(13 * r)) - 0.128 * g((r - 1.34) / 0.26)
    fibres = n(16, 73)
    f = (
        1
        + 0.095 * np.cos(192 * t + 1.33 * n(4, 6))
        + 0.108 * n(15, 39)
        + 0.08 * n(8, 13)
        + 0.067 * n(82, 84)
        + 0.069 * n(W, H)
        + 0.05 * n(321, 54)
        + knot
    )
    f -= np.maximum(0, fibres + 0.68 * n(61, 120) - 1.633) * 0.34
    f += 0.106 * np.clip(n(123, 63) + n(W, H) - 1.31, 0, 1)
    patina = np.clip(0.25 + 0.29 * n(11, 8) + 0.19 * n(63, 45) + 0.16 * n(W, H), 0, 0.84)
    return mix(tone(color, f), tone(gray, f), patina)


def branchwood(board, j, side):
    # One or two prominent branch eyes. The earlywood bends around each pith.
    # Keep a separate deterministic sequence so the snow survey remains intact.
    choices = {0: (0.496, 0.879), 2: (0.246, 0.685), 6: (0.767, 0.513), 8: (0.473, 0.112)}
    locations = choices.get(j, (0.221 + 0.04 * j, 0.833 - 0.013 * j))
    for k, center in enumerate(locations):
        if not side:
            center += 0.026 * (1 if k else -1)
        a = (x - center) / ((0.0135 if not k else 0.007) * (0.93 + 0.23 * np.cos(j * 3.2)))
        v = (y - 0.47 - 0.212 * np.sin(j * 6.8 + k * 2.1)) / (0.245 if side else 0.13)
        r = np.hypot(a + 0.118 * np.sin(4 * v + j), v + (0.17 + 0.29 * np.cos(j * 1.7 + k)) * a)
        # Curved fibre and the radial dark crack are visible at a distance.
        bend = v - 0.61 * v * g(r / 1.66)
        stitch = np.cos(20 * bend + 0.49 * np.sin(a * 2)) * 0.17 * g(a / 2.6) * g(v / 2)
        value = 1 + stitch - 0.42 * g(r / 0.55) - 0.22 * g((r - 0.83) / 0.13) + 0.24 * g((r - 1.07) / 0.14)
        value -= 0.46 * g((bend + 0.122 * np.sin(a * 2)) / 0.061) * g(a / 2.44)
        board *= (1 + (value - 1) * (0.74 + 0.16 * np.cos(j * 2.831 - k)))[..., None]
    return board


def powder(xx, yy, j):
    # Soft granular perimeter extends beyond the modeled crest into
    # broken fingers, bridges and damp strands in the larch.
    stain = np.full(x.shape, -4, dtype="f")
    for cx, cy, rx, ry, h, k in PATCHES:
        if abs(cy - SEATS[j][0]) > ry * 1.48 + 0.1:
            continue
        offset_x, offset_y = (xx - cx) / rx, (yy - cy) / ry
        theta = np.arctan2(offset_y, offset_x)
        r = np.hypot(offset_x, offset_y) / drift_radius(theta, k, np.sin, np.cos)
        stain = np.maximum(stain, 1.08 - r)
    chip = 0.063 * n(437, 41) + 0.073 * n(W, H) + 0.054 * n(131, 19) + 0.078 * n(57, 14)
    wisps = 0.112 * n(17, 33) + 0.091 * n(24, 13) + chip
    # Dislodged snow trails along individual fibres and board rebates.
    distance = np.minimum(y, 1 - y)
    sweep = 0.068 * n(12, 57) + 0.032 * n(28, 29) + 0.106 * n(7, 7) + chip * 0.77
    if j in (0, 1, 7, 8):
        strike = 0.28 * g((y - u(0.26, 0.74) + 0.079 * n(7, 1)) / 0.148) * g((xx - u(-0.17, 0.31)) / 0.88)
        remnant = np.maximum(0.18 * g(distance / 0.11) + strike + sweep - 0.182, stain + wisps)
    else:
        catch = 0.41 * g((xx + 0.483) / 0.564) + 0.37 * g((xx - 0.821) / 0.26)
        remnant = np.maximum(stain + wisps, sweep + 0.12 * g(distance / 0.083) + catch - 0.557)
    wet = 1 - 0.27 * g((remnant + 0.076) / 0.185)
    return remnant, wet


def exposed():
    tops = []
    edges = []
    ends = []
    for j, (c, width) in enumerate(SEATS):
        sheet(1536, 128)
        grain = larch((109, 75, 46), (121, 110, 97)) * u(0.89, 1.075)
        grain = branchwood(grain, j, False)
        xx = (x - 0.5) * 2.16
        yy = c + (0.5 - y) * width
        cover, wet = powder(xx, yy, j)
        edge = np.minimum(y, 1 - y)
        grain *= (wet * (1 - 0.56 * g(edge / 0.065) + 0.31 * g((edge - 0.088) / 0.035)))[:, :, None]
        f = 1 + 0.036 * n(88, 11) + 0.053 * n(334, 46) + 0.059 * n(W, H) - 0.154 * g(cover / 0.065)
        grain = mix(grain, tone((231, 234, 247), f), cover * 19 + 0.23)
        tops.append(grain)
        sheet(1536, 72)
        side = larch((96, 65, 36), (121, 101, 82)) * u(0.89, 1.065)
        side = branchwood(side, j, True)
        if j in (2, 6):
            side *= np.array([1.127, 1.164, 1.188], dtype="f")
        elif j in (0, 8):
            side *= np.array([1.04, 1.06, 1.075], dtype="f")
        f = 1 - 0.43 * g((y - 0.891) / 0.108) + 0.26 * g((y - 0.155) / 0.053)
        side *= f[:, :, None]
        # Small flecks survive along the outside round-over.
        dust = 0.434 * g(y / 0.195) + 0.1 * n(152, 17) + 0.094 * n(W, H) + 0.093 * n(27, 11) - 0.486
        if j in (0, 8):
            dust += 0.184 * g((x - 0.164) / 0.121)
        edges.append(mix(side, (236, 238, 245), dust * 11))
        # Advance the original sequence so all nine powder masks stay fixed.
        endcut(j)
    sequence = R.bit_generator.state
    # Two cuts per full-length plank plus the crosspieces and blocking.
    for j in range(28):
        ends.append(endcut(j, True))
    R.bit_generator.state = sequence
    # Two blocks of fourteen rows keep the longest atlas dimension under 2048.
    write("Top", tops)
    write("Edge", edges)
    write("End", np.concatenate([np.concatenate(ends[:14]), np.concatenate(ends[14:])], axis=1))


def endcut(j, distinct=False):
    sheet(192, 112)
    i = x - u(0.32, 0.66)
    k = y - u(-0.37, 0.3)
    d = np.hypot(i, k * 0.67) + 0.005 * n(9, 6) + 0.002 * n(38, 27)
    if distinct:
        side = j // 9
        a = 0.36 * np.sin(9.73 * j + 0.23) + 0.55
        b = -0.26 + 0.66 * np.cos(j * 4.72 + 1.73)
        i = x - a
        k = y - b
        d = np.hypot(i + 0.09 * k * np.sin(j), k * (0.45 + 0.16 * np.cos(j * 2.18)))
        d += 0.009 * n(5, 5) + 0.004 * n(23, 19) + 0.011 * np.cos(11 * d + j)
        f = (
            1
            + 0.129 * np.cos(d * (128 + 21 * np.cos(j * 5.23)))
            + 0.066 * np.sin(d * 173)
            + 0.071 * n(37, 29)
            + 0.15 * n(W, H)
        )
        for q in range(1 + j % 3):
            p = 0.22 + 0.52 * ((j * 0.41 + q * 0.29 + 0.34) % 1)
            cross = (
                x - p + (0.09 + 0.26 * np.sin(3 * j + q)) * (y - 0.53) + 0.009 * n(1, 16) + 0.003 * n(1, 39)
            )
            f -= 0.61 * g(cross / (0.008 + 0.004 * ((j + q) % 2))) * g((y - (q % 2)) / 0.64)
        f *= 0.99 + 0.058 * np.sin(3.463 * j + side)
    else:
        f = 1 + 0.233 * np.cos(d * 121) + 0.106 * np.sin(d * 176) + 0.081 * n(37, 29) + 0.13 * n(W, H)
    crack = i + 0.017 * n(1, 8) + 0.006 * n(1, 22) * y + 0.12 * np.sin(j * 8.4) * (y - 0.71)
    f *= 1 - (0.51 + 0.301 * np.sin(j * 7.822)) * g(crack / 0.011) * g(
        (y - 0.809) / (0.21 + 0.168 * (j % 3))
    )
    f *= 1 - 0.61 * g((i + (0.35 - 0.11 * j) * (y - 0.65) + 0.006 * n(1, 14)) / 0.009) * g(
        (y - 0.31) / 0.246
    )
    state = R.bit_generator.state
    f *= 1 - 0.4 * g((i - 0.19 + 0.147 * np.sin(j * 2.1) + 0.011 * n(1, 12)) / 0.004) * g(
        (y - 0.075) / 0.22
    )
    f *= 1 + 0.049 * n(7, 3) + 0.056 * n(57, 5)
    R.bit_generator.state = state
    f *= 1 - 0.39 * g((1 - y) / 0.074) + 0.17 * g((y - 0.12) / 0.045)
    dust = 0.194 * n(74, 34) + 0.12 * n(W, H) + 0.41 * g(y / 0.196) - 0.521
    if j in (0, 1, 16, 17):
        dust += 0.29 * g(y / 0.334)
    return mix(tone((86, 65, 46), f), (236, 237, 246), dust * 6)


def hardware():
    sheet(768, 160)
    post = larch((58, 44, 36), (84, 81, 77))
    f = 1 - 0.32 * g((x - 0.015) / 0.121) - 0.14 * g((x - 0.50) / 0.06) - 0.32 * g((x - 0.991) / 0.127)
    post *= f[:, :, None]
    rough = 0.21 * n(73, 21) + 0.34 * n(205, 61) + 0.34 * n(W, H)
    mask = rough + 1.28 * g(x / 0.068) + 0.32 * g(x / 0.169) - 1.26
    # Exposed edges of the legs weather pale, without bleaching the end views.
    white = tone((221, 226, 238), 1 + 0.065 * n(W, H))
    outward = post * np.array([1.329, 1.393, 1.442], dtype="f")
    write("Leg", [mix(post, white, mask * 4.2), mix(outward, white, mask * 4.2)])
    write("Brace", larch((66, 47, 36), (88, 81, 74)))
    write("Bearer", larch((63, 48, 38), (88, 80, 74)))
    sheet(192, 192)
    i = x - 0.5
    j = y - 0.5
    d = np.hypot(i, j)
    t = np.arctan2(j, i)
    f = 1 + 0.084 * n(W, H) + 0.052 * n(36, 36) + 0.22 * np.sin(t + 0.7)
    f *= 1 - 0.48 * g((d - 0.309) / 0.041) + 0.41 * g((d - 0.439) / 0.022)
    f *= 1 + 0.26 * g((j + 0.141) / 0.065) * g(i / 0.22) - 0.22 * g((j - 0.174) / 0.072) * g(i / 0.26)
    write("Bolt", tone((133, 131, 128), f))
    write("Iron", tone((66, 57, 49), 1 + 0.12 * n(34, 37) + 0.084 * n(W, H)))
    sheet(512, 512)
    # Relief map baked into the albedo for the renderer and mobile GLB viewer.
    d = np.hypot(x - 0.5, y - 0.5) * 2
    ripples = 0.041 * n(6, 6) + 0.046 * n(15, 15) + 0.037 * n(38, 38)
    f = 1 + 0.035 * n(9, 9) + 0.042 * n(32, 32) + 0.079 * n(115, 115) + 0.057 * n(W, H)
    # Emphasize the cool shade low in the scoops. The transition continues
    # past the mesh in the deposition mask, with no visible cut line.
    f += 0.023 * g(d / 0.49) - 0.152 * g((d + ripples - 0.78) / 0.115) + ripples * 1.22
    f += 0.084 * g((d + 0.45 * ripples - 0.52) / 0.13) * np.sin(18 * x + 7 * y)
    f -= 0.041 * g((d + 0.45 * ripples - 0.43) / 0.21)
    write("Snow", tone((234, 238, 255), f))


if __name__ == "__main__":
    exposed()
    hardware()
