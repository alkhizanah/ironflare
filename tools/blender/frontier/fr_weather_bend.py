"""Add scanned sandstone relief to a neutral rock study.

    python3 fr_weather_bend.py <study.jpg> <staging directory>

Reads a 256 px study such as strata_bend_study.jpg from fr_strata.py --race and
writes strata_bend_weathered.jpg and .etc with the same mean. The bend rocks in
the game share frontier_rock.jpg from tools/blender/desert_race_road/sandstone.py,
and this file refuses to write into the game's own assets.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from finish import etc_mips
from fr_photo_sources import photo
from fr_strata import staging

LUMA = np.array([.24, .63, .13])


def wrapped_blur(level, radius):
    tiled = Image.fromarray(np.uint8(np.clip(np.tile(level, (3, 3)), 0, 255)))
    size = level.shape[0]

    return np.asarray(tiled.filter(ImageFilter.GaussianBlur(radius)), float)[size:size * 2, size:size * 2]


def bend_rock(source, output):
    old = np.asarray(Image.open(source).convert("L"), float)
    scan = np.asarray(photo("cliff_side").resize((256, 256), Image.Resampling.LANCZOS), float) @ LUMA
    relief = scan - wrapped_blur(scan, 14)
    relief += .6 * (scan - wrapped_blur(scan, 1.2))
    relief = np.clip(relief / relief.std(), -2.8, 2)
    tone = .72 * (old - old.mean()) + 27 * relief
    tone = np.clip(old.mean() + tone - tone.mean(), 0, 255)

    for _ in range(4):
        tone = np.clip(tone + old.mean() - tone.mean(), 0, 255)

    page = Image.fromarray(np.uint8(tone)).convert("RGB")
    page.save(output / "strata_bend_weathered.jpg", quality=90, optimize=True)
    etc_mips(output / "strata_bend_weathered.etc", Image.open(output / "strata_bend_weathered.jpg").convert("RGB"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    staging(args.output)
    args.output.mkdir(parents=True, exist_ok=True)
    bend_rock(args.source, args.output)


if __name__ == "__main__":
    main()
