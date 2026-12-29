"""Bake Frontier Town's two sandstone charts and the tile on the cliff skirt.

Run with the textures directory at 3834f242 and a separate output directory.
The repeat and orientation of the cliff normal are shared with Frontier Race.
Keep the race normal intact and follow its erosion in the town albedo.
"""
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from finish import etc_mips
from fr_ground_layers import LUMA, SIZE, blur, load, noise, soft


def stone(level, cracks, vein, mean):
    # The iron-rich cores are exposed along joints. The silica crust is
    # paler, with a chalk lip where water trickles over a bed edge.
    stain = soft(-0.4, 1.5, vein) * soft(1.4, 0.65, level)
    chalk = soft(0.98, 1.43, level) * soft(0.6, -0.6, vein)
    tint = 1 + stain[..., None] * [0.034, -0.041, -0.038]
    tint += chalk[..., None] * [-0.036, 0.055, 0.123]
    tint += cracks[..., None] * [-0.12, -0.10, 0.025]
    albedo = tint * np.maximum(level[..., None], 0.15)
    albedo *= mean / albedo.mean(axis=(0, 1))
    return Image.fromarray(np.uint8(np.clip(albedo + 0.5, 0, 255)))


def courses(luma, rng):
    # In the wall projection texture U is vertical. Read across the scan
    # for the sedimentary courses, bending them over successive shoulders.
    v, u = np.indices(luma.shape)
    down = u + noise(rng, 142, 91) * 14 + noise(rng, 24, 19) * 3.5 + noise(rng, 3) * 0.8
    along = v + noise(rng, 47, 73) * 17
    beds = luma[np.rint(down).astype(int) % SIZE, np.rint(along).astype(int) % SIZE]
    # Irregular thickness and broken ledges keep the same joint from
    # running the full width of a cliff. The darkest band sits below it.
    cuts = np.array([0, 84, 217, 271, 476, 608, 757, 833, SIZE])
    local = down % SIZE
    index = np.searchsorted(cuts, local, side="right") - 1
    edge = local - cuts[index]
    exposure = soft(-0.45, 0.67, noise(rng, 55, 99))
    seam = np.exp(-edge / 10) * exposure
    lip = np.exp(-(cuts[index + 1] - local) / 13) * exposure
    grain = np.maximum(beds / blur(beds, 38, 33), 0.18)
    return grain ** 0.72 * (1 - 0.58 * seam + 0.22 * lip)


def cliff(source, out):
    rng = np.random.default_rng(231)
    sample = load(source / "frontier_cliff_a.jpg")
    normal = load(source / "frontier_cliff_n.jpg")
    luma = sample @ LUMA
    # U runs downhill, V along the rim. Long flutes shed rock across shorter
    # cross joints. A narrow streak continues below each chipped shelf.
    flute = noise(rng, 96, 14) + 0.43 * noise(rng, 28, 4)
    bedding = noise(rng, 4, 57) + 0.4 * noise(rng, 2, 12)
    cavities = soft(0.83, 0.44, normal[..., 2])
    fractures = soft(0.17, 0.015, np.abs(flute)) * soft(-0.6, 0.9, bedding)
    shelves = soft(0.13, 0.014, np.abs(bedding)) * soft(0.32, 1.7, flute)
    relief = 1.0 - 0.27 * fractures - 0.32 * shelves - 0.13 * cavities
    relief += 0.11 * (np.roll(fractures, 4, axis=0) + np.roll(shelves, -3, axis=1))
    columns = luma / blur(luma, 43, 26)
    level = columns ** 0.29 * courses(luma, rng) * relief
    level *= 1.0 + 0.052 * bedding + 0.033 * flute
    result = stone(level, cavities + fractures, noise(rng, 58, 62), [153, 122, 111])
    out.mkdir(exist_ok=True)
    result.save(out / "frontier_cliff_a.jpg", quality=87, subsampling=0, optimize=True)


def chart(tile, seed, mean):
    sample = np.asarray(tile, float)
    luma = sample @ LUMA
    rng = np.random.default_rng(seed)
    weather = blur(rng.standard_normal(luma.shape), 9, 43)
    weather /= weather.std()
    # Retain the scanned chips but soften the regular stripes of the old
    # cap rock. Split the broader courses with a few deep running seams.
    level = (luma / blur(luma, 23)) ** 0.76 * (blur(luma, 23) / luma.mean()) ** 0.4
    fissure = soft(0.13, 0.01, np.abs(weather)) * soft(1.1, 0.7, level)
    level *= 1.0 - 0.42 * fissure + 0.06 * weather
    painted = stone(level, fissure, weather, mean)
    return np.pad(np.asarray(painted)[14:-14, 14:-14], ((14, 14), (14, 14), (0, 0)), mode="edge")


def atlas(source, out):
    image = Image.open(source / "frontier.jpg")
    strata = chart(image.crop((0, 768, 512, 1152)), 142, [156, 122, 106])
    rock = chart(image.crop((512, 768, 1024, 1152)), 307, [153, 134, 122])
    # Both charts are MCU-aligned. Copy the remaining JPEG coefficients
    # verbatim, including all timber, masonry and sign lettering.
    with TemporaryDirectory() as folder:
        patch = Path(folder) / "stone.jpg"
        Image.fromarray(np.hstack([strata, rock])).save(patch, qtables=image.quantization, subsampling=0)
        subprocess.run(["jpegtran", "-optimize", "-drop", "+0+768", str(patch),
                        "-outfile", str(out / "frontier.jpg"), image.filename], check=True)
    etc_mips(out / "frontier.etc", Image.open(out / "frontier.jpg").convert("RGB"))


if __name__ == "__main__":
    source, out = map(Path, sys.argv[1:])
    out.mkdir(exist_ok=True)
    cliff(source / "terrain", out / "terrain")
    atlas(source, out)
