import sys
from pathlib import Path

import numpy as np
from PIL import Image

CELL, EDGE, COLS = 96, 4, 5
BACK = (114, 121, 137)


def main(heads, sheet_path):
    old = Image.open(sheet_path).convert("RGBA").crop((0, 0, COLS * CELL, 2 * CELL))
    sheet = Image.new("RGBA", (COLS * CELL, 3 * CELL), BACK + (0,))
    sheet.paste(old)
    edge = np.asarray(old)[:CELL, :CELL, 3]

    for i, name in enumerate(("trooper", "heavy", "runner")):
        head = Image.open(Path(heads) / f"{name}.png").convert("RGBA")
        face = Image.new("RGBA", head.size, BACK + (255,))
        face.alpha_composite(head)
        small = np.asarray(face.convert("RGB").resize((CELL - EDGE * 2,) * 2, Image.LANCZOS, reducing_gap=3))
        cell = np.dstack([np.pad(small, ((EDGE, EDGE), (EDGE, EDGE), (0, 0)), "edge"), edge])
        sheet.paste(Image.fromarray(cell), (i * CELL, 2 * CELL))

    sheet.save(sheet_path, optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
