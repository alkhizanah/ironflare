"""Pack CC0 Poly Haven surface scans into photo_surfaces.jpg for fr_weather.py.

Pass a directory holding <name>_diff.jpg, <name>_ao.jpg and <name>_nor.jpg at
1K for each name below. The occlusion and the normal map are baked into the
colour here, so the game keeps a single albedo sheet. The packed sheet is a
recipe input and is never shipped.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
CELL = 512
COLUMNS = 4
NAMES = (
    "rough_wood", "green_rough_planks", "wood_peeling_paint_weathered", "cliff_side",
    "rock_face_03", "sandstone_blocks_05", "sandstone_cracks",
)
RELIEF = {"cliff_side": .95, "rock_face_03": .9}


def lit(folder, name):
    def layer(kind):
        return np.asarray(Image.open(folder / f"{name}_{kind}.jpg").convert("RGB"), float) / 255

    colour, occlusion, normal = layer("diff"), layer("ao")[:, :, :1], layer("nor") * 2 - 1
    slope = normal @ np.array([-.38, .62, .69]) - .69
    shade = (.42 + .58 * occlusion) * (1 + RELIEF.get(name, .6) * slope[..., None])

    return Image.fromarray(np.uint8(np.clip(colour * shade * 255, 0, 255)))


def photo(name):
    index = NAMES.index(name)
    left, top = index % COLUMNS * CELL, index // COLUMNS * CELL

    with Image.open(HERE / "photo_surfaces.jpg") as sheet:
        return sheet.convert("RGB").crop((left, top, left + CELL, top + CELL))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scans", type=Path)
    args = parser.parse_args()
    rows = -(-len(NAMES) // COLUMNS)
    sheet = Image.new("RGB", (COLUMNS * CELL, rows * CELL))

    for index, name in enumerate(NAMES):
        tile = lit(args.scans, name).resize((CELL, CELL), Image.Resampling.LANCZOS)
        sheet.paste(tile, (index % COLUMNS * CELL, index // COLUMNS * CELL))

    sheet.save(HERE / "photo_surfaces.jpg", quality=88, optimize=True)


if __name__ == "__main__":
    main()
