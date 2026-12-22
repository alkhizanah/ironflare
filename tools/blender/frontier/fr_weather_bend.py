"""Add scanned sandstone relief to the bend rock sheet.

Run once on the asset root left by fr_strata.py and fr_drylands.py (repository
commit b3ae933c):

    python3 fr_weather_bend.py <clean asset root> <staging root>

The rock sheet stays neutral, tileable and 256 px wide with its old mean, so the
vertex colours of the bend rocks keep their hue. Bend meshes do not change.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from finish import etc_mips
from fr_photo_sources import photo

LUMA = np.array([.24, .63, .13])


def wrapped_blur(level, radius):
    tiled = Image.fromarray(np.uint8(np.clip(np.tile(level, (3, 3)), 0, 255)))
    size = level.shape[0]

    return np.asarray(tiled.filter(ImageFilter.GaussianBlur(radius)), float)[size:size * 2, size:size * 2]


def bend_rock(source, output):
    old = np.asarray(Image.open(source / "frontier_bend_rock.jpg").convert("L"), float)
    scan = np.asarray(photo("cliff_side").resize((256, 256), Image.Resampling.LANCZOS), float) @ LUMA
    relief = scan - wrapped_blur(scan, 14)
    relief += .6 * (scan - wrapped_blur(scan, 1.2))
    relief = np.clip(relief / relief.std(), -2.8, 2)
    tone = .72 * (old - old.mean()) + 27 * relief
    tone = np.clip(old.mean() + tone - tone.mean(), 0, 255)

    for _ in range(4):
        tone = np.clip(tone + old.mean() - tone.mean(), 0, 255)

    page = Image.fromarray(np.uint8(tone)).convert("RGB")
    page.save(output / "frontier_bend_rock.jpg", quality=90, optimize=True)
    etc_mips(output / "frontier_bend_rock.etc", Image.open(output / "frontier_bend_rock.jpg").convert("RGB"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate staging directory.")

    textures = args.output / "textures"
    textures.mkdir(parents=True, exist_ok=True)
    bend_rock(args.source / "textures", textures)


if __name__ == "__main__":
    main()
