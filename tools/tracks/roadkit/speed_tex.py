import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "near"))

import paint
import textures
from textures import noise

TRACKS = HERE.parents[2] / "src/client/assets/tracks"
LAYERS = {"frostline": ("g8", 261, (0.985, 0.995, 1.02), 0.85), "mesa": ("g9", 262, (1.03, 1.0, 0.95), 0.95), "canopy": ("g10", 263, (0.99, 1.0, 1.01), 0.8)}
SPECKLE = 0.085
CLUMP = 0.05
CELL_SPECKLE = 46
CELL_CLUMP = 150


def speckled(size, seed, warm, contrast):
    base = paint.track_grain(size, seed, warm, contrast)
    fine = noise(size, CELL_SPECKLE, seed + 31) - 0.5
    mid = noise(size, CELL_SPECKLE * 2, seed + 32) - 0.5
    clump = noise(size, CELL_CLUMP, seed + 33) - 0.5
    chips = np.clip(noise(size, 24, seed + 34) - 0.64, 0, 1) * 1.4
    gain = 1 + SPECKLE * 2 * (fine * 0.65 + mid * 0.35) + CLUMP * 2 * clump + chips * 0.08

    return np.clip(base * gain[..., None], 0, 1)


def main():
    only = sys.argv[1:]

    for tag, (name, seed, warm, contrast) in LAYERS.items():
        if only and tag not in only:
            continue

        textures.out = TRACKS / tag
        textures.write(name, speckled(paint.SIZE, seed, warm, contrast))
        print("wrote", tag, name)


if __name__ == "__main__":
    main()
