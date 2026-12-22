"""Rebuild the timber, paint and stone charts of the Frontier sheet from scans.

fr_weather.py calls sheet() with the frontier.jpg left by fr_joinery.py. Signs,
glass, cactus skin, canvas, tin and lamps stay as they are. Each new chart keeps
the mean colour of the chart it replaces, so the vertex pigments still fit.
"""
import numpy as np
from PIL import Image, ImageFilter

from finish import RECT
from fr_patina import chart
from fr_photo_sources import photo

ORE = (512, 384, 256, 96)
DECK = (512, 480, 256, 96)
TIMBER = (512, 832, 256, 32)
STRAP = (512, 864, 256, 32)
OLD_STRAP = (512, 864, 160, 32)
BARK = (0, 832, 512, 64)
LUMA = np.array([.24, .63, .13])


def pixels(page, rect):
    x, y, w, h = rect

    return np.asarray(page.crop((x + 6, y + 6, x + w - 6, y + h - 6)), float)


def fit(image, rect, scale=1):
    size = ((rect[2] - 12) * scale, (rect[3] - 12) * scale)

    return np.asarray(image.resize(size, Image.Resampling.LANCZOS), float)


def crisp(rgb, amount=.45, radius=1.1):
    soft = Image.fromarray(np.uint8(np.clip(rgb, 0, 255))).filter(ImageFilter.GaussianBlur(radius))

    return rgb + amount * (rgb - np.asarray(soft, float))


def match(rgb, reference, contrast, tint=.5):
    flat = rgb.reshape(-1, 3)
    grey = (rgb @ LUMA)[..., None]
    muted = grey + (rgb - grey) * tint
    shade = (muted - (muted.reshape(-1, 3)).mean(0)) / max((flat @ LUMA).std(), 1)

    return np.asarray(reference) + shade * contrast


def grain(crop, rect, fine=0):
    scan = photo("rough_wood").rotate(90, expand=True)
    broad = crisp(fit(scan.crop(crop), rect), .55)

    if not fine:
        return broad

    twice = Image.new("RGB", (1024, 1024))

    for index in range(4):
        tile = scan if index % 3 else scan.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        twice.paste(tile, (index % 2 * 512, index // 2 * 512))

    narrow = crisp(fit(twice.crop((0, 0, 1024, 1024 * rect[3] // rect[2])), rect), .8)

    return broad + fine * (narrow - narrow.reshape(-1, 3).mean(0))


def strand(crop, rect, fine):
    level = grain(crop, rect, fine) @ LUMA
    reach = np.arange(-9, 10)
    weight = np.exp(-(reach / 4.5) ** 2)
    padded = np.pad(level, ((0, 0), (9, 9)), mode="reflect")
    along = sum(w * padded[:, 9 + r:9 + r + level.shape[1]] for r, w in zip(reach, weight)) / weight.sum()
    low = Image.fromarray(np.uint8(np.clip(along, 0, 255))).filter(ImageFilter.GaussianBlur(5))
    fibre = along - .8 * np.asarray(low, float) + .22 * (level - along)
    fibre = (fibre - fibre.mean()) / fibre.std()
    lines = np.random.default_rng(rect[0] + rect[1]).normal(0, 1, (level.shape[0], level.shape[1] + 48))
    kernel = np.exp(-(np.linspace(-2, 2, 49)) ** 2)
    lines = np.stack([np.convolve(row, kernel, "valid") for row in lines])
    lines /= lines.std()
    fibre = .7 * fibre + .85 * np.where(lines < 0, lines * 1.3, lines * .7)

    return np.clip(np.where(fibre < 0, fibre * 1.25, fibre * .8), -3.4, 1.6)


def nails(rgb, columns, rows, seed, streak=17, size=1.25, rust=(.62, .40, .26), squash=1.):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:rgb.shape[0], :rgb.shape[1]]

    for column in columns:
        for row in rows:
            cx = column + rng.uniform(-1.1, 1.1)
            cy = row + rng.uniform(-1.6, 1.6)
            along, across = (x - cx) / squash, y - cy
            length = streak * rng.uniform(.55, 1.25)
            trail = np.where(along < 0, np.exp(along / length), np.exp(-along / 1.6)) * np.exp(-(across / 1.35) ** 2)
            stain = np.clip(.62 * trail + .55 * np.exp(-(along ** 2 + across ** 2) / 7), 0, .85)[..., None]
            rgb = rgb * (1 - stain) + rgb * np.asarray(rust) * 1.12 * stain
            radius = np.hypot(along, across)
            rgb = rgb * (1 - .78 * np.clip(size + .5 - radius, 0, 1))[..., None]
            rgb = rgb + (46 * np.exp(-((along + .5) ** 2 + (across + .6) ** 2) / .5))[..., None]

    return rgb


def weathered(page):
    rect = RECT["wood"]
    old = pixels(page, rect).reshape(-1, 3).mean(0)
    rgb = match(grain((0, 0, 512, 512), rect, .5), old * [.99, 1.01, 1.03], 33, .75)
    tone = np.asarray(Image.fromarray(np.uint8(rgb @ LUMA)).filter(ImageFilter.GaussianBlur(9)), float)
    warm = np.clip((np.mean(tone) - tone) / 18, -1, 1)[..., None]
    rgb = rgb * (1 + warm * [.045, -.005, -.06])
    rows = np.arange(6, rect[3] - 14, 13)
    rgb = nails(rgb, (6, 84, 160, rect[2] - 19), rows, 41)
    chart(page, rect, rgb)


def stacked(source, crops):
    scan = photo(source)
    height = 384 // len(crops)
    image = Image.new("RGB", (512, height * len(crops)))

    for index, (low, high) in enumerate(crops):
        lane = scan.crop((0, low, 512, high)).resize((512, height), Image.Resampling.LANCZOS)
        image.paste(lane.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if index % 2 else lane, (0, index * height))

    return image


def painted(page, name, source, crops, chipped, contrast, seed):
    rect = RECT[name]
    old = pixels(page, rect).reshape(-1, 3)
    coat = np.median(old, axis=0)
    scan = crisp(fit(stacked(source, crops), rect), .5)
    level = scan @ LUMA
    base = np.median(level)
    fibre = strand((0, 40, 512, 420), rect, .8)

    if source == "wood_peeling_paint_weathered":
        bare = np.clip((scan[..., 0] - scan[..., 2] - 8) / 34, 0, 1)
    else:
        bare = np.clip((level - base - 17) / 30, 0, 1)

    bare = np.clip(bare * chipped, 0, 1)[..., None]
    skin = coat + (np.clip(level - base, -40, 14) * (1 - bare[..., 0]) * .55 + fibre * contrast)[..., None]
    timber = np.array([150, 131, 111]) + fibre[..., None] * 24
    lip = np.clip(bare[..., 0] - np.roll(bare[..., 0], 1, axis=0), -1, 1)[..., None]
    rgb = skin * (1 - bare) + timber * bare - lip * 34
    rgb = nails(rgb, (6, 118, rect[2] - 19), np.arange(8, rect[3] - 14, 21), seed, streak=13)
    chart(page, rect, rgb)


def pigmented(page):
    rect = RECT["pigmented_wood"]
    fibre = strand((0, 60, 512, 330), rect, 1.)
    chips = crisp(fit(photo("wood_peeling_paint_weathered").crop((0, 150, 512, 420)), rect), .4)
    bare = np.clip((chips[..., 0] - chips[..., 2] - 12) / 30, 0, 1) * .4
    face = 216 + fibre * 37
    rgb = face[..., None] * (1 - bare[..., None]) + (np.array([168, 150, 130]) + fibre[..., None] * 34) * bare[..., None]
    rgb = nails(rgb, (6, 122, rect[2] - 19), (9, 34, 59, 84, 108), 77, streak=15)
    chart(page, rect, rgb)


def shutter(page):
    rect = RECT["shutter"]
    old = pixels(page, rect).mean(2)
    fibre = strand((0, 200, 340, 440), rect, .8)
    rgb = (.60 * (old - old.mean()) + 206 + np.clip(fibre * 21, -70, 32))[..., None] * [1.0, .99, .975]
    rgb = nails(rgb, (15, 80), (10, 33, 55), 19, streak=9)
    chart(page, rect, rgb)


def strips(page):
    strap = pixels(page, OLD_STRAP)
    old = 176.
    fibre = grain((0, 330, 512, 372), TIMBER)
    level = fibre @ LUMA
    y, x = np.mgrid[:20, :244]
    tone = old + 30 * (level - level.mean()) / level.std()
    tone -= 34 * np.exp(-np.minimum(x, 243 - x) / 5)
    tone += 30 * np.exp(-((y - 1.4) / 1.2) ** 2) - 58 * np.exp(-np.minimum(y, 19 - y) / .95)

    for start, end, depth in ((6, 74, 70), (13, 46, 62), (9, -58, 66), (15, -34, 58)):
        reach = np.clip(1 - x / end, 0, 1) if end > 0 else np.clip(1 - (243 - x) / -end, 0, 1)
        tone -= depth * np.exp(-((y - start - .8 * np.sin(x * .13 + start)) / .7) ** 2) * reach

    rgb = tone[..., None] * [1.03, .99, .93]
    rgb = nails(rgb, (17, 226), (9.5,), 7, streak=26, size=1.9, squash=1.55)
    chart(page, TIMBER, rgb)
    page.paste(0, STRAP[:2] + (STRAP[0] + STRAP[2], STRAP[1] + STRAP[3]))
    metal = Image.fromarray(np.uint8(strap)).resize((244, 20), Image.Resampling.LANCZOS)
    chart(page, STRAP, crisp(np.asarray(metal, float), .35))


def planks(page):
    ore = page.crop((RECT["ore"][0] + 6, RECT["ore"][1] + 6, RECT["ore"][0] + 250, RECT["ore"][1] + 186))
    rgb = np.zeros((84, 244, 3))
    y, x = np.mgrid[:21, :244]
    lanes = ((0, 64, 1.0), (118, 186, .90), (236, 300, 1.06), (352, 420, .95))

    for index, (low, high, level) in enumerate(lanes):
        board = photo("rough_wood").rotate(90, expand=True).crop((0, low, 512, high)).resize((244, 21), Image.Resampling.LANCZOS)
        if index % 2:
            board = board.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        fibre = crisp(np.asarray(board, float), .55) @ LUMA
        tone = 180 * level + 31 * np.clip((fibre - fibre.mean()) / fibre.std(), -2.7, 1.9)
        worn = np.exp(-((x - 122) / 74) ** 2)
        tone += 13 * worn - 30 * np.exp(-np.minimum(x, 243 - x) / 4)
        tone += 26 * np.exp(-((y - 2.2) / 1.1) ** 2) - 92 * np.exp(-np.minimum(y, 20 - y) / .72)
        rows = nails(tone[..., None] * [1.035, .99, .925], (17, 226), (6, 15), 90 + index, streak=10, size=1.5, squash=1.9)
        rgb[index * 21:index * 21 + 21] = rows

    chart(page, ORE, np.asarray(ore.resize((244, 84), Image.Resampling.LANCZOS), float))
    chart(page, DECK, rgb)


def stone(page):
    strata = RECT["strata"]
    beds = crisp(fit(photo("cliff_side"), strata), .5)
    chart(page, strata, match(beds, pixels(page, strata).reshape(-1, 3).mean(0) * [1.05, 1.05, 1.05], 37, .78))
    rock = RECT["rock"]
    face = crisp(fit(photo("rock_face_03").crop((0, 60, 512, 444)), rock), .6)
    chart(page, rock, match(face, pixels(page, rock).reshape(-1, 3).mean(0), 34, .85))
    adobe = RECT["adobe"]
    lime = crisp(fit(photo("sandstone_cracks").crop((0, 0, 512, 384)), adobe), .55)
    chart(page, adobe, match(lime, pixels(page, adobe).reshape(-1, 3).mean(0), 19, .8))
    masonry = RECT["masonry"]
    wall = crisp(fit(photo("sandstone_blocks_05").crop((0, 88, 340, 328)), masonry), .4)
    chart(page, masonry, match(wall, pixels(page, masonry).reshape(-1, 3).mean(0), 31, 1.3))
    ashlar = RECT["ashlar"]
    block = crisp(fit(photo("sandstone_blocks_05").crop((216, 7, 328, 85)), ashlar), .5)
    level = block @ LUMA
    y, x = np.mgrid[:level.shape[0], :level.shape[1]]
    edge = np.minimum.reduce((x, y, level.shape[1] - 1 - x, level.shape[0] - 1 - y))
    tone = 207 + 21 * np.clip((level - level.mean()) / level.std(), -2.6, 2.1) - 62 * np.exp(-edge / 1.4)
    chart(page, ashlar, tone[..., None] * [1.0, .992, .975])


def bark(page):
    y, x = np.mgrid[:52, :500]
    scan = photo("rough_wood").rotate(90, expand=True)
    long = Image.new("RGB", (1024, 150))
    long.paste(scan.crop((0, 120, 512, 270)), (0, 0))
    long.paste(scan.crop((0, 120, 512, 270)).transpose(Image.Transpose.FLIP_LEFT_RIGHT), (512, 0))
    fibre = crisp(np.asarray(long.resize((500, 52), Image.Resampling.LANCZOS), float), .7) @ LUMA
    old = pixels(page, BARK)
    furrow = old @ LUMA
    tone = 25 * np.clip((fibre - fibre.mean()) / fibre.std(), -2.6, 1.9) + 1.25 * (furrow - furrow.mean())
    chart(page, BARK, old.reshape(-1, 3).mean(0) * [1.02, 1.12, 1.26] + tone[..., None])


def sheet(source, etc_mips, output):
    page = Image.open(source).convert("RGB")
    weathered(page)
    painted(page, "teal", "green_rough_planks", ((86, 162), (178, 266), (284, 374), (390, 480)), 1.3, 15, 11)
    painted(page, "red", "wood_peeling_paint_weathered", ((0, 380),), .72, 16, 12)
    painted(page, "cream", "green_rough_planks", ((392, 480), (180, 268), (88, 162), (286, 374)), 1.2, 19, 13)
    pigmented(page)
    shutter(page)
    strips(page)
    planks(page)
    bark(page)
    stone(page)
    page.save(output / "frontier.jpg", quality=90, optimize=True, subsampling=0)
    etc_mips(output / "frontier.etc", Image.open(output / "frontier.jpg").convert("RGB"))

    return page
