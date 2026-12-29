"""Surface artwork in material space. The board atlas has separate fronts and bases."""

from pathlib import Path
from PIL import Image
import numpy as np

D = Path("/home/siduck/ssd/tmp/boards_mif_006")
D.mkdir(exist_ok=True)
rng = np.random.default_rng(60250)


def canvas(w, h):
    global W, H, x, y
    W, H = w, h
    y, x = np.mgrid[:h, :w].astype("f")
    y = 0.99999 - y / h
    x /= w


def noise(w, h=None):
    a = rng.normal(size=(h or w, w)).astype("f")
    return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))


def mix(a, b, f):
    return a + (np.float32(b) - a) * np.clip(f, 0, 1)[:, :, None]


def tone(c, f):
    return np.float32(c) * f[:, :, None]


def exp(x):
    return np.exp(-x * x)


def photo(name, a):
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(
        D / (name + ".jpg"), quality=92, subsampling=0
    )


def deck(color, front):
    # Map the whole rectangular canvas over a shaped rail, retaining a narrow exposed maple rim.
    g = noise(W, H)
    dry = noise(95, 430)
    scuff = noise(47, 210)
    patch = noise(12, 39)
    f = 1 + 0.047 * patch + 0.078 * dry + 0.035 * noise(58, 4) + 0.038 * g + 0.018 * noise(15, 121)
    d = np.minimum(x, 1 - x)
    r = np.minimum(d, 4.7 * np.minimum(y, 1 - y))
    f *= 1 - 0.12 * exp((r - 0.021) / 0.024) - 0.09 * exp((y - 0.03) / 0.04)
    # Bleached noses and duller wax at the heel. The coloured enamel thins over
    # a warm maple rail, with brighter small nicks and darker ground-in dust.
    ageing = 1 + 0.067 * exp((y - 0.884) / 0.083) - 0.039 * exp((y - 0.142) / 0.123)
    edge = exp((d - 0.044) / 0.044)
    underpaint = 0.12 * exp((d - 0.061) / 0.048) * np.clip(0.87 + 0.63 * patch + 0.45 * scuff, 0, 1)
    base = tone(
        color, f * ageing * (1 if front else 1.052) * (1 + edge * (0.053 * patch + 0.064 * scuff - 0.052))
    )
    # UV bleaching and compacted crystals are strongest along the exposed nose.
    if front:
        haze = exp((y - 0.871) / 0.081) * (0.84 + 0.13 * patch + 0.17 * scuff)
        base += tone((13, 13, 12), haze)
    base = mix(base, tone((188, 148, 99), f), underpaint)
    if front:
        # A single worn slash across the waist. Scale the lettering in metres relative to the sidecut.
        mask = np.minimum(0.35 - abs(x - 0.5), 0.14 - abs((y - 0.483) * 4.65 - 0.49 * (x - 0.5)))
        base = mix(base, tone((253, 220, 200), f + .072 * g), mask * 190 - 0.41 * dry - 0.65 * g)
        # Shadowed wear rings where boots attach to the varnish.
        for v in (0.275, 0.688):
            m = np.hypot((x - 0.495) / 0.365, (y - v + 0.014 * (x - 0.5)) / 0.047)
            base *= (1 - 0.46 * exp(m * 0.91) - 0.1 * exp((m - 1) / 0.22))[:, :, None]
            base = mix(base, (126, 89, 54), 0.33 * dry + 0.15 * g + exp((m - 1) / 0.13) * 0.49 - 0.94)
    scrape = noise(141, 35) + 0.62 * noise(92, 11) + 0.41 * dry
    base = mix(base, (213, 197, 167), 0.43 * (scrape - 2.08) + 0.12 * g)
    chip = 0.030 - r + 0.011 * patch + 0.011 * scuff + 0.005 * dry + 0.004 * g
    base = mix(
        base,
        tone((201, 142, 77), f),
        np.maximum(
            chip * 224, np.maximum(dry * 0.92 + g * 0.32 + scuff * 0.34 + exp(r / 0.087) * 0.54 - 2.19, 0)
        ),
    )
    base = mix(base, (56, 47, 38), (0.006 - r) * 245 + g * 0.23)
    # Residual granular snow seen on the shoulder and pressed into the steel carrier.
    crust = (
        0.42 * scuff
        + 0.49 * dry
        + 0.44 * g
        + 0.21 * patch
        + 0.76 * exp((y - 0.95) / 0.044)
        + 0.38 * exp(d / 0.17)
        + 1.23 * exp((y - 0.032) / 0.035)
        - 1.86
    )
    if not front:
        crust -= 0.22
    base *= (1 - 0.32 * exp((crust + 0.055) / 0.16))[:, :, None]
    return mix(base, tone((221, 230, 233), 1 + 0.08 * g), crust * 3)


def steel():
    # Longitudinal UVs for painted box section. Browning along the folded and abraded edges.
    canvas(256, 768)
    d = np.minimum(x, 1 - x)
    g = noise(W, H)
    n = noise(47, 185)
    f = 1 + 0.113 * g + 0.107 * n + 0.064 * noise(22, 37) + 0.071 * noise(56, 8) + 0.062 * noise(7, 13)
    f += (
        0.38 * exp((x - 0.037) / 0.019) - 0.33 * exp((x - 0.09) / 0.027) + 0.27 * exp((d - 0.017) / 0.016)
    )
    base = tone((66, 63, 62), f)
    f0 = 0.68 * g + 0.46 * n + 0.44 * noise(18, 98) + 0.35 * noise(13, 31) + 1.29 * exp(d / 0.085)
    base = mix(base, tone((143, 95, 63), f), 0.86 * (f0 - 1.26))
    base = mix(base, tone((189, 174, 149), f), (f0 - 2.06) * 1.34)
    salt = g * 0.45 + n * 0.39 + noise(14, 49) * 0.25 + exp(d / 0.028) * 0.6 - 1.48
    photo("Gunmetal", mix(base, (220, 224, 225), salt * 1.83))
    photo("Nickel", tone((179, 174, 164), f * 0.98 - 0.28 * exp((x - 0.61) / 0.072)))
    photo("Rubber", mix(tone((44, 42, 41), f), tone((117, 105, 91), f), 0.55 * (f0 - 1.84)))
    # The longitudinal wood core is recessed between a steel blade and dyed resin.
    core = tone((194, 139, 76), 1 + 0.1 * noise(37, 10) + 0.058 * g + 0.075 * n)
    core = mix(core, (73, 50, 36), exp((x - 0.34) / 0.038) + exp((x - 0.61) / 0.019))
    core = mix(core, tone((161, 158, 155), f), (0.207 - d) * 81)
    photo("Maple", mix(core, (44, 43, 42), (0.08 - d) * 102))
    # Fit a wet collar, stamped washer and small domed screw to each cross rail.
    # The six full-height rods use this tile once, without repeating it on the posts.
    canvas(96, 2048)
    g = noise(W, H)
    n = noise(19, 180)
    grain = .163*g+.128*n+.09*noise(6, 193)
    stained = tone((73,69,68),1+grain+.36*exp((x-.11)/.057)-.24*exp((x-.93)/.081))
    stained=mix(stained,(189,129,85),.48*g+.64*n+exp((x-.048)/.112)*.75-1.05)
    for z in (.65,.959,1.268,1.577,1.886):
        a,b=x-.5,(.442+1.74*y-z)/.035
        r = np.hypot(a,b)
        stained*= (1-.58*exp(r/.59))[:,:,None]
        stained=mix(stained,tone((106,96,86),.86+grain-.34*np.sin(np.arctan2(b,a))),(.465-r)*81)
        stained=mix(stained,(23,20,17),(.411-r)*85)
        cap=tone((172,167,158),1+.47*np.sin(np.arctan2(b,a))+.11*g-.42*exp(r/.085))
        stained=mix(stained,cap,(.333-r)*89)
        stained+=tone((84,81,75),exp(np.hypot(a+.108,b-.107)/.079))
    photo('Riveted',stained)
    canvas(384, 384)
    clumps = noise(11)
    drift = noise(42)
    frost = noise(144)
    scatter = noise(W)
    exposure = 1.065 + 0.067 * clumps + 0.084 * drift + 0.059 * frost + 0.061 * scatter
    # Wind-compressed blue-grey undercut beneath a sun-catching surface.
    shadow = exp((y - 0.032 + 0.021 * clumps + 0.015 * drift + 0.015 * scatter) / 0.098)
    worn = mix(tone((250, 253, 255), exposure), tone((159, 177, 202), exposure), shadow)
    photo("Powder", worn)


def strap():
    # Stitched harness and stamped teeth. Paint individual bevels, brass rivets and the sprung jaw.
    canvas(512, 104)
    d = np.minimum(y, 1 - y)
    g = noise(W, H)
    f = 1 + 0.084 * g + 0.087 * noise(130, 38) + 0.083 * noise(42, 6) + 0.052 * noise(15, 15)
    f *= (
        1
        + 0.34 * exp((d - 0.098) / 0.052)
        - 0.54 * exp((d - 0.045) / 0.027)
        - 0.27 * exp((d - 0.203) / 0.017)
    )
    base = tone((79, 51, 39), f)
    base = mix(base, (208, 165, 112), exp((d - 0.143) / 0.019) * (0.17 + 0.95 * ((x * 48) % 1 < 0.64)))
    base = mix(base, tone((44, 39, 39), f), np.minimum(x - 0.29, 0.245 - abs(y - 0.5)) * 67)
    base = mix(
        base,
        tone((125, 125, 119), f * (0.84 + 0.41 * np.sin(287 * x))),
        np.minimum(x - 0.314, 0.191 - abs(y - 0.5)) * 128,
    )
    for xc in [0.111, 0.932]:
        r = np.hypot((x - xc) * 4.92, y - 0.5)
        base = mix(base, tone((200, 174, 137), f * (1 + 0.31 * np.sin(26 * y))), (0.141 - r) * 77)
        base = mix(base, (52, 47, 41), (0.059 - r) * 88)
    photo("Harness", base)
    canvas(192, 128)
    d = np.maximum(abs(x - 0.5), abs(y - 0.5))
    f = (
        1
        + 0.07 * noise(W, H)
        + 0.12 * noise(79, 11)
        + 0.14 * np.cos(23 * y)
        - 0.4 * exp((d - 0.47) / 0.04)
    )
    base = mix(tone((164, 162, 156), f), tone((51, 48, 46), f), (0.306 - d) * 83)
    base = mix(base, tone((174, 169, 158), f), (0.066 - abs(x - 0.5)) * 175)
    photo("Ratchet", base)


canvas(204, 960)
photo(
    "Enamel",
    np.concatenate(
        [
            deck(color, front)
            for front in (True, False)
            for color in [(75, 136, 151), (165, 55, 46), (58, 91, 121)]
        ],
        axis=1,
    ),
)
steel()
strap()

# Molded carbon heel with padded channels, relief slots, bright screw heads and a ribbed footbed.
canvas(190, 210)
g = noise(W, H)
d = np.minimum(x, 1 - x)
shade = 1 + 0.083 * g + 0.05 * noise(31, 19) + 0.035 * noise(103, 58)
r = np.hypot((x - 0.5) / 0.25, (y - 0.36) / 0.255)
plate = tone(
    (48, 46, 45),
    shade
    * (
        1
        + 0.26 * exp((d - 0.056) / 0.026)
        + 0.28 * exp((y - 0.922) / 0.026)
        - 0.22 * exp((y - 0.87) / 0.054)
    ),
)
for cx in [0.31, 0.69]:
    k = np.hypot((x - cx) / 0.077, (y - 0.46) / 0.215)
    plate = mix(plate, tone((20, 23, 25), shade), (0.94 - k) * 41)
    plate = mix(plate, tone((108, 108, 107), shade), exp((k - 1.1) / 0.091) * 0.92)
# Nickel dots pick out the liner, with an inset slot at each exposed shoulder.
for xx in (.26,.74):
    r=np.hypot((x-xx)*.59,y-.536)
    plate=mix(plate,(18,20,21),(.039-r)*228)
    plate=mix(plate,tone((121,130,135),1+.17*g),(.024-r)*200)
    plate+=tone((88,85,82),exp((r-.021)/.005))
photo("Padding", plate)
canvas(256, 128)
d = np.minimum(y, 1 - y)
r = np.hypot((x - 0.5) / 0.455, (y - 0.443) / 0.43)
shade = 1 + 0.071 * noise(W, H) + 0.044 * noise(45, 8) + 0.057 * noise(59, 48) + 0.078 * np.cos(127 * x)
plate = tone(
    (51, 48, 46),
    shade
    * (
        1
        + 0.44 * exp((d - 0.06) / 0.026)
        - 0.52 * exp((r - 0.74) / 0.078)
        + 0.4 * exp((r - 0.87) / 0.039)
    ),
)
for xx in [0.155, 0.813]:
    k = np.hypot((x - xx) * 2, y - 0.28)
    plate = mix(plate, tone((163, 157, 149), shade), (0.072 - k) * 70)
    plate = mix(plate, (43, 42, 41), (0.033 - k) * 140)
photo("Sole", plate)
