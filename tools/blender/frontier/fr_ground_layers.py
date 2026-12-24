"""Paint the Frontier Town cliff and town floor layers.

    python3 fr_ground_layers.py <terrain directory> [output directory]

Reads rock_sandstone and dry_ground (CC0, Poly Haven cliff_side and
dry_ground_rocks) as they were at commit 703d4887 and writes frontier_cliff_a/n.jpg and frontier_town_a/n.jpg.
Cliff walls are sampled with the first texture axis running down the wall, so
the sandstone beds become the upright blocky columns of the lower cliffs. One cliff tile covers
8 m and one floor tile covers 4.2 m. Both sheets tile.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 1024
LUMA = np.array([.2126, .7152, .0722])
CLIFF_MEAN = np.array([.665, .425, .285])
SAND = np.array([.700, .462, .322])
ROCK = np.array([.625, .385, .250])
OXIDE = np.array([.655, .385, .235])


def soft(low, high, value):
    k = np.clip((value - low) / (high - low), 0, 1)

    return k * k * (3 - 2 * k)


def blur(image, sx, sy=None):
    sy = sx if sy is None else sy
    fy = np.fft.fftfreq(image.shape[0])[:, None] * 2 * np.pi
    fx = np.fft.rfftfreq(image.shape[1])[None] * 2 * np.pi
    kernel = np.exp(-.5 * ((fx * sx) ** 2 + (fy * sy) ** 2))
    planes = image[..., None] if image.ndim == 2 else image
    out = np.stack([np.fft.irfft2(np.fft.rfft2(planes[..., k]) * kernel, image.shape[:2]) for k in range(planes.shape[2])], 2)

    return out[..., 0] if image.ndim == 2 else out


def noise(rng, sx, sy=None):
    field = blur(rng.normal(size=(SIZE, SIZE)), sx, sy)

    return field / field.std()


def load(path):
    return np.asarray(Image.open(path).convert("RGB").resize((SIZE, SIZE), Image.LANCZOS), float) / 255


def save(folder, name, colour, slope, cavity, quality=92):
    normal = np.dstack((slope * .5 + .5, cavity))
    Image.fromarray(np.uint8(np.clip(colour, 0, 1) * 255 + .5)).save(folder / f"{name}_a.jpg", quality=quality, subsampling=0, optimize=quality < 92)
    Image.fromarray(np.uint8(np.clip(normal, 0, 1) * 255 + .5)).save(folder / f"{name}_n.jpg", quality=91, subsampling=0)
    print(name, "mean", (colour.reshape(-1, 3).mean(0)).round(4))


def slopes(height, strength):
    dx = np.roll(height, -1, 1) - np.roll(height, 1, 1)
    dy = np.roll(height, -1, 0) - np.roll(height, 1, 0)
    normal = np.dstack((-dx * strength, dy * strength, np.ones_like(height)))

    return (normal / np.linalg.norm(normal, axis=2, keepdims=True))[..., :2]


def ramp(value, stops):
    places = [place for place, _ in stops]

    return np.stack([np.interp(value, places, [tone[k] for _, tone in stops]) for k in range(3)], -1)


def cells(rng, count, across, along):
    spots = rng.random((count, 2)) * SIZE
    weight = rng.uniform(-17, 20, count)
    rows, columns = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    rows += noise(rng, 34) * 7 + noise(rng, 9) * 1.8
    columns += noise(rng, 34) * 7 + noise(rng, 9) * 1.8
    best = np.full((SIZE, SIZE), 1e9)
    second = np.full((SIZE, SIZE), 1e9)
    owner = np.zeros((SIZE, SIZE), int)

    for k, (row, column) in enumerate(spots):
        dy = np.abs((rows - row + SIZE / 2) % SIZE - SIZE / 2) / along
        dx = np.abs((columns - column + SIZE / 2) % SIZE - SIZE / 2) / across
        away = (dx ** 3 + dy ** 3) ** (1 / 3) - weight[k]
        near = away < best
        second = np.where(near, best, np.minimum(second, away))
        owner = np.where(near, k, owner)
        best = np.where(near, away, best)

    return owner, second - best


def folds(rng, count, across, along):
    spots = np.stack((rng.random(count) * SIZE, (np.arange(count) * .618034 % 1 + rng.uniform(-.03, .03, count)) * SIZE), 1)[:, ::-1]
    rows, columns = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    joint, _ = cells(np.random.default_rng(11), 90, 4.2, 1.)
    rows += noise(rng, 90, 34) * 10 + np.random.default_rng(23).normal(0, 5, 90)[joint] + np.abs(noise(rng, 24, 10)) * 4 + noise(rng, 7, 3) * 1.1
    columns += noise(rng, 60, 20) * 12
    best = np.full((SIZE, SIZE), 1e9)
    second = np.full((SIZE, SIZE), 1e9)
    owner = np.zeros((SIZE, SIZE), int)
    side = np.zeros((SIZE, SIZE))

    for k, (row, column) in enumerate(spots):
        dy = (rows - row + SIZE / 2) % SIZE - SIZE / 2
        dx = (columns - column + SIZE / 2) % SIZE - SIZE / 2
        away = np.abs(dy) / across + (np.abs(dx) / along) ** 1.5
        near = away < best
        second = np.where(near, best, np.minimum(second, away))
        owner = np.where(near, k, owner)
        side = np.where(near, dy, side)
        best = np.where(near, away, best)

    gap = second - best
    rise = np.hypot(np.roll(gap, -1, 0) - np.roll(gap, 1, 0), np.roll(gap, -1, 1) - np.roll(gap, 1, 1)) / 2

    return owner, gap / np.maximum(blur(rise, 5), .006), side


def sanded(source):
    rng = np.random.default_rng(7402)
    tone = load(source / "forest_rock_a.jpg") @ LUMA
    relief = load(source / "forest_rock_n.jpg")
    worn = relief[..., 2]
    flat = tone / np.maximum(blur(tone, 40), .01)
    flat = np.clip(flat / flat.mean(), .25, 2.2)
    crisp = np.clip(tone / np.maximum(blur(tone, 3), .01), .5, 1.5)
    lit = np.clip((relief[..., :2] * 2 - 1) @ np.array([-.55, .83]), -.75, .75)
    crevice = soft(.75, .3, worn)
    bare = noise(rng, 58, 74) + .6 * noise(rng, 20, 26) + .3 * noise(rng, 7, 8) + .3 * (flat - 1) / flat.std()
    bare = soft(.1, .7, bare)
    beds = noise(rng, 11, 170) * .6 + noise(rng, 5, 90) * .4
    grit = noise(rng, 1.1) * .045 + noise(rng, 3) * .04 + noise(rng, 9) * .035
    stone = flat ** .34 * crisp ** .55 * (1 - .2 * crevice) * (1 + .09 * np.clip(beds, -2, 2)) * (1 + .3 * lit)
    dust = (1 + grit) * flat ** .13 * crisp ** .3 * (1 - .08 * crevice) * (1 + .22 * lit)
    warm = soft(-.6, 1.4, noise(rng, 40, 120))[..., None]
    rock = ROCK + (OXIDE - ROCK) * warm
    bare = bare[..., None]
    colour = SAND * dust[..., None] * (1 - bare) + rock * stone[..., None] * bare
    broad = blur(colour, 110)
    colour *= (broad.reshape(-1, 3).mean(0) / broad) ** .7

    return colour * CLIFF_MEAN / colour.reshape(-1, 3).mean(0)


def cliff(source, out):
    rng = np.random.default_rng(3911)
    photo = load(source / "rock_sandstone_a.jpg")
    relief = load(source / "rock_sandstone_n.jpg")
    dice = np.random.default_rng(58)
    count = 12
    owner, seam, side = folds(dice, count, 122, 640)
    _, split_seam = cells(np.random.default_rng(11), 90, 4.2, 1.)
    lean = dice.uniform(.45, 1.1, count)[owner] * np.sign(dice.random(count) - .36)[owner]
    _, rib = cells(np.random.default_rng(31), 60, 9, 1.)
    ridge = 1 - np.exp(-seam / 19) + .16 * (1 - np.exp(-rib / 6))
    height = 26 * ridge + side * lean * .2 * soft(0, 16, seam) + noise(rng, 70, 9) * 1.5 + noise(rng, 60, 22) * 3
    height -= 3.2 * np.exp(-(split_seam / 2.6) ** 2) * soft(-.3, .8, noise(rng, 60, 40))
    form = slopes(blur(height, 1.1), .34)
    tone = photo @ LUMA
    flat = tone / np.maximum(blur(tone, 26), .05)
    flat /= flat.mean()
    cavity = relief[..., 2]
    crevice = soft(.75, .25, cavity)
    gap = np.exp(-(seam / 3.) ** 1.2) * np.clip(.85 + .25 * noise(rng, 60, 14), .3, 1.1)
    hair = np.exp(-(split_seam / 1.5) ** 2) * soft(-.4, .7, noise(rng, 50, 30))
    lit = np.clip(form @ np.array([-.55, .83]), -.75, .75)
    worn = np.clip(cavity ** .7 * (1 - .5 * gap) * (1 - .25 * hair), 0, 1)
    colour = sanded(source)
    xy = relief[..., :2] * 2 - 1
    xy -= xy.reshape(-1, 2).mean(0)
    save(out, "frontier_cliff", colour, np.clip(xy * .75 + form * .72, -.92, .92), worn, 89)


def rock(rng, reach, clod):
    span = int(reach * 1.5) + 3
    yy, xx = np.mgrid[-span:span + 1, -span:span + 1] / reach
    turn = rng.uniform(0, np.pi)
    a = xx * np.cos(turn) + yy * np.sin(turn)
    b = (yy * np.cos(turn) - xx * np.sin(turn)) * rng.uniform(1.15, 1.75)
    round_ = np.hypot(a, b)
    cut = np.zeros_like(a)

    for k in range(7):
        angle = (k + rng.uniform(-.35, .35)) * 2 * np.pi / 7
        cut = np.maximum(cut, (a * np.cos(angle) + b * np.sin(angle)) / rng.uniform(.68, .98))

    edge = round_ * .45 + cut * .62
    dome = np.sqrt(np.clip(1 - edge ** 2.4, 0, 1))
    tilt = rng.uniform(0, 2 * np.pi)
    lean = a * np.cos(tilt) + b * np.sin(tilt)
    crown = np.minimum(dome, .8 + .35 * lean) - .16 - .3 * soft(.1, 1, lean)

    if clod:
        crown = crown * (.72 + .28 * np.sin(a * 5 + rng.uniform(0, 6)) * np.sin(b * 6 + rng.uniform(0, 6)))

    return np.clip(crown, 0, 1), soft(.0, .2, crown), soft(1.6, .9, edge), span


def scatter(rng, groups, sizes):
    height = np.zeros((SIZE, SIZE))
    body = np.zeros((SIZE, SIZE))
    skirt = np.zeros((SIZE, SIZE))
    tint = np.zeros((SIZE, SIZE))
    odds = groups.ravel() / groups.sum()

    for count, low, high, rise, clods in sizes:
        for spot in rng.choice(SIZE * SIZE, count, p=odds):
            reach = low + (high - low) * rng.random() ** 1.8
            clod = rng.random() < clods
            crown, cover, near, span = rock(rng, reach, clod)
            at = np.ix_((np.arange(-span, span + 1) + spot // SIZE) % SIZE, (np.arange(-span, span + 1) + spot % SIZE) % SIZE)

            if (body[at] * cover).max() > .2:
                continue

            height[at] += crown * reach * rise * rng.uniform(.7, 1.15)
            body[at] = np.maximum(body[at], cover * (.25 if clod else 1))
            skirt[at] = np.maximum(skirt[at], near * (1 - cover))
            tint[at] += cover * rng.uniform(-1, 1)

    return height, body, skirt, tint


def raked(rng, across, along):
    field = noise(rng, across, along)
    rows, columns = np.mgrid[0:SIZE, 0:SIZE]
    drift = noise(rng, 80) * 26 + noise(rng, 26) * 5
    slip = noise(rng, 30) * 5

    return field[np.rint(rows + slip).astype(int) % SIZE, np.rint(columns + rows + drift).astype(int) % SIZE]


def town(source, out):
    rng = np.random.default_rng(1871)
    photo = load(source / "dry_ground_a.jpg")
    tone = photo @ LUMA
    grit = np.clip(tone / np.maximum(blur(tone, 9), .05), .5, 1.3) - 1
    grit -= grit.mean()
    empty = noise(rng, 58)
    groups = soft(-.5, 1.4, empty) ** 1.3 + .07
    ridge = raked(rng, 10, 24)
    fold = raked(rng, 4.5, 10)
    strength = soft(-.6, 1.1, noise(rng, 48))
    crest = (np.maximum(ridge, -.8) * .34 + np.maximum(noise(rng, 11), -.7) * .3 + np.maximum(fold, -.5) * .06) * (.3 + .7 * strength)
    height, body, skirt, tint = scatter(rng, groups, [(150, 8, 15, 1.35, .3), (900, 4.5, 9, 1.4, .4), (2600, 2, 4.4, 1.05, .4)])
    swell = noise(rng, 17) * .8
    lumps = noise(rng, 5, 4) + .5 * noise(rng, 2.4)
    crumb = soft(.2, 1.5, lumps) * (.35 + 1.1 * soft(-.4, 1.4, .8 * empty + .7 * ridge * strength)) * 1.7
    soil = crest + swell + crumb + skirt * .7 + grit * .8
    relief = blur(soil, .8) * (1 - body) + (blur(crest + swell, 3) + height + grit * .3) * body + height * (1 - body)
    slope = slopes(relief, .42)
    hollow = np.clip(blur(relief, 7) - relief, 0, 4) / 4
    cavity = 1 - .55 * soft(.04, .75, hollow) * (1 - body * .7) - .08 * skirt
    lee = np.zeros((SIZE, SIZE))

    for step in range(1, 9):
        lee = np.maximum(lee, np.roll(height, (round(step * .61), round(step * .79)), (0, 1)) - step * .9)

    lee = blur(soft(.3, 5, lee) * (1 - body), .8)
    facing = np.clip(slope @ np.array([-.61, .79]), -.6, .6)
    earth = np.array([.578, .432, .287])
    worn = np.array([.430, .285, .178])
    dust = np.array([.690, .535, .365])
    pebble = np.array([.640, .490, .345])
    low = soft(.2, -1.3, noise(rng, 26) + .35 * noise(rng, 9))
    colour = earth + (worn - earth) * low[..., None] * .16
    colour += (dust - colour) * (soft(.2, 1.6, noise(rng, 22) + .3 * noise(rng, 7)) * .2)[..., None]
    colour += (pebble - colour) * (body * .85)[..., None]
    shade = (1 + grit * 1.0 * (1 - .6 * body)) * (1 - .64 * lee) + .045 * noise(rng, 1.3) + .1 * noise(rng, 5) + .12 * tint * body + .27 * facing - .15 * skirt * soft(.1, .6, hollow)
    colour *= np.clip(shade, .4, 1.36)[..., None]
    owner, seam = cells(np.random.default_rng(97), 300, 1, 1)
    parched = .6 * soft(.75, 1.6, noise(np.random.default_rng(12), 62)) * (1 - body)
    gap = np.exp(-(seam / 1.5) ** 2) * parched
    curl = np.exp(-((seam - 4.6) / 2.2) ** 2) * parched
    plate = np.random.default_rng(31).normal(0, .085, 300)[owner] * parched * soft(1, 4, seam)
    colour *= ((1 - .58 * gap) * (1 + .15 * curl + plate))[..., None]
    crust = noise(np.random.default_rng(77), 30) + .3 * noise(np.random.default_rng(78), 5)
    flake = soft(-.03, .05, crust - .35)
    rim = np.exp(-((crust - .3) / .06) ** 2)
    colour *= .98 * (1 + .1 * flake - .1 * rim * (1 - body))[..., None]
    slope = np.clip(slope + slopes(-7 * np.exp(-(seam / 2.4) ** 2) * parched, .3), -.95, .95)
    cavity = cavity * (1 - .4 * gap)
    broad = blur(colour, 120)
    colour *= (broad.reshape(-1, 3).mean(0) / broad) ** .8
    save(out, "frontier_town", colour, slope, cavity)


def main():
    source = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else source
    cliff(source, out)
    town(source, out)


if __name__ == "__main__":
    main()
