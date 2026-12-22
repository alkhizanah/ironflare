"""Crop the CC0 Poly Haven scans behind the winter prop atlas into photo.jpg.

Run once with the folder holding the 2k maps named <asset>_<diff|nor|ao>.jpg.
The crops carry their own scanned relief, lit from the top of each swatch.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
LUMA = np.array([.22, .66, .12])
SHEET = (1024, 1216)
BOARDS = (
    ("weathered_plank_siding", 0, ((219, 368), (656, 807), (1241, 1392), (1682, 1835))),
    ("weathered_brown_planks", 0, ((393, 552), (1024, 1181), (1338, 1495))),
    ("wood_planks", 0, ((513, 761), (1180, 1426))),
    ("weathered_planks", 1, ((342, 572), (1033, 1261), (1492, 1722))),
)
FIELDS = {
    "rough_wood": ((0, 384, 512, 192), (0, 0, 2048, 2048), 1, 1.5),
    "marble_cliff_03": ((512, 384, 512, 384), (0, 0, 2048, 2048), 0, 2.0),
    "dark_rock_02": ((0, 576, 512, 384), (0, 0, 2048, 2048), 0, 2.2),
    "snow_02": ((512, 768, 512, 256), (100, 0, 2048, 1024), 0, 2.4),
    "snow_01": ((512, 1024, 256, 192), (0, 500, 900, 1200), 0, 1.6),
    "rusty_metal_04": ((0, 960, 256, 256), (0, 0, 1400, 1400), 0, 1.0),
    "metal_plate_02": ((256, 960, 256, 256), (0, 0, 1300, 1300), 0, 1.3),
}


def lit(folder, name, turn, gain):
    diff, normal, ao = (np.asarray(Image.open(folder / f"{name}_{tag}.jpg").convert(mode).resize((2048, 2048)), float)
                        for tag, mode in (("diff", "RGB"), ("nor", "RGB"), ("ao", "L")))
    n = normal / 127.5 - 1

    if turn:
        diff, ao = np.rot90(diff), np.rot90(ao)
        n = np.rot90(n)
        n = np.dstack((-n[..., 1], n[..., 0], n[..., 2]))

    light = n @ np.array([-.28, .62, .73])
    relief = 1 + gain * (light - np.median(light))
    cavity = .38 + .62 * (ao / 255) ** 1.4

    return diff * (np.clip(relief, .35, 1.9) * cavity)[..., None]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("maps", type=Path)
    args = parser.parse_args()
    sheet = Image.new("RGB", SHEET)
    fit = lambda a, w, h: Image.fromarray(np.uint8(np.clip(a, 0, 255))).resize((w, h), Image.Resampling.LANCZOS)
    row = 0

    for name, turn, spans in BOARDS:
        a = lit(args.maps, name, turn, 1.5)

        for top, bottom in spans:
            sheet.paste(fit(a[top + 14:bottom - 12], 1024, 32), (0, row * 32))
            row += 1

    for name, ((x, y, w, h), box, turn, gain) in FIELDS.items():
        a = lit(args.maps, name, turn, gain)
        sheet.paste(fit(a[box[1]:box[3], box[0]:box[2]], w, h), (x, y))

    sheet.save(HERE / "photo.jpg", quality=93, subsampling=0, optimize=True)


main()
