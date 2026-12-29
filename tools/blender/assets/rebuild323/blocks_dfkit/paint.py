from pathlib import Path
import numpy as np
from PIL import Image

D = Path("/home/siduck/ssd/tmp/blocks_dfkit_046")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(8786)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=91, subsampling=0
    )


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


def cast(index):
    # Each tile uses one metric UV basis. The last tile has no form openings.
    canvas(832, 448)
    u = (x - 0.5) * 1.664
    z = y * 0.896 - 0.05
    fine = noise(W, H)
    coarseness = noise(422, 222)
    lumps = noise(157, 88)
    stains = noise(15, 9)
    falls = noise(103, 6) + 0.7 * noise(310, 18) + 0.46 * noise(48, 4)
    minv = np.minimum(z, 0.79 - z)
    end = index == 3
    edge = np.minimum(minv, 0.78 - np.abs(u))
    # Cement paste, mould-release streaks, darker settled sand along the toe.
    plaster = (119, 112, 105) if end else (139, 131, 123)
    tonefield = (
        1 + 0.082 * fine + 0.089 * coarseness + 0.052 * lumps + 0.025 * stains + 0.026 * noise(38, 19)
    )
    tonefield += 0.017 * falls - 0.028 * (index == 0) + 0.024 * (index == 2)
    img = tone(plaster, tonefield)
    residue = np.clip((-falls - 0.40) * 0.30 + stains * 0.19, 0, 0.72)
    img = mix(img, (86, 60, 39), residue * (0.12 + 0.29 * exp((z - 0.77) / 0.16)))
    img *= (
        1
        - (0.275 * exp(z / 0.106) + 0.065 * exp((z - 0.785) / 0.055) + 0.13 * exp(edge / 0.016))[
            :, :, None
        ]
    )
    # Broken aggregate is concentrated at the foot, chipped outer arrises and lifting eye.
    fracture = 1.55 * ((0.050 - edge) * 16 + 0.23 * stains + 0.18 * lumps + 0.11 * coarseness - 0.63)
    fracture += np.clip((0.164 - z) * 9, 0, 1) * np.clip((abs(u) - 0.62) * 13, 0, 1)
    fracture += 0.42 * exp(z / 0.048)
    radius = np.maximum((abs(u) - 0.098) / 0.012, (abs(z - 0.243) - 0.075) / 0.012)
    if not end:
        fracture += 6.7 * exp(radius / 1.47)
    pebbles = noise(95, 50) + 0.5 * lumps
    chips = tone((104, 91, 76), 0.93 + 0.23 * coarseness + 0.17 * fine + 0.27 * pebbles)
    chips = mix(chips, (208, 185, 152), np.clip((pebbles - 1.2) * 1.4, 0, 0.79))
    img = mix(img, chips, np.clip(fracture, 0, 1))
    # Pockmarks break up both the open fields and aggregate. Small pale lower lips.
    pores = 0.35 * fine + 0.58 * coarseness + 0.64 * lumps + noise(253, 132) * 0.59
    pits = np.clip((pores - 2.0) * 1.6, 0, 1)
    img += np.roll(pits, 1, axis=0)[:, :, None] * 37
    img = mix(img, (36, 28, 20), pits)
    for _ in range(467):
        j, k = rng.integers(10, W - 10), rng.integers(10, H - 10)
        ax, ay = rng.uniform(0.64, 3.25), rng.uniform(0.7, 3.1)
        rr, cc = np.mgrid[-4:5, -4:5]
        pocket = np.clip((1 - (cc / ax) ** 2 - (rr / ay) ** 2) * 2, 0, 1) * rng.uniform(0.52, 0.98)
        part = img[k - 4 : k + 5, j - 4 : j + 5]
        part += np.roll(pocket, 1, axis=0)[:, :, None] * 49
        part[:] = mix(part, (25, 23, 20), pocket)
    if not end:
        # Core pull and the recessed impression left by the horizontal form strip.
        groove = np.maximum(abs(z - 0.568) - 0.026, abs(u) - 0.624)
        img *= (
            1
            + (
                -0.068 * (groove < 0)
                - 0.24 * exp(groove / 0.004)
                - 0.17 * exp((z - 0.589) / 0.006) * (groove < 0.004)
                + 0.23 * exp((z - 0.538) / 0.006) * (groove < 0.008)
            )[:, :, None]
        )
        img *= 1 - (0.30 * exp((radius + 0.7) / 0.7))[:, :, None]
        img = mix(img, (38, 34, 30), np.clip((-radius - 1.26) * 1.47, 0, 1))
        # Chipped lower sill catches dust in front of the deep pocket.
        img += ((abs(u) < 0.091) * exp((z - 0.179) / 0.006) * (55 + 17 * pebbles))[:, :, None]
    return img


def rims():
    # Each boss gets a circumferential strip at the body texture's texel density.
    canvas(1664, 96)
    dz = (y * 96 - 17) / 500
    body = noise(228, 14)
    grit = noise(740, 45)
    dust = noise(W, H)
    rim = tone((117, 108, 98), 1 + 0.070 * body + 0.091 * grit + 0.103 * dust)
    rim *= 1 + (0.13 * exp((dz - 0.076) / 0.014) - 0.23 * exp(dz / 0.011))[:, :, None]
    rim = mix(rim, (66, 54, 43), np.clip((body - 0.59) * 1.03 + 0.26 * grit, 0, 1))
    rim = mix(rim, (208, 183, 150), np.clip((body - 1.36) * 2.6 + 0.39 * grit, 0, 1))
    rim = mix(rim, (29, 25, 20), np.clip((grit + 0.66 * dust - 1.9) * 1.78, 0, 1))
    return rim


tiles = [cast(i) for i in range(4)]
photo("Portland", np.vstack((rims(), np.hstack(tiles[2:]), np.hstack(tiles[:2]))))
