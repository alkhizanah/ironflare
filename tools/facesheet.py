import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CELL, EDGE, COLS = 96, 4, 5
PLAIN = (800, 0.06)
FRAME = {
    "blue_summit": (740, 0.05),
    "echo": (770, 0.05),
    "abyss": (740, 0.05),
    "dune": (770, 0.05),
    "olive_sentinel": (780, 0.06),
}


def roster():
    text = (ROOT / "src/client/soldier.zig").read_text()
    names = re.search(r"pub const looks: .*? = \.\{(.*?)\};", text).group(1)

    return re.findall(r'"([a-z0-9_]+)"', names)


def portrait(path, side, above):
    image = Image.open(path).convert("RGB")
    pixels = np.asarray(image).astype(int)
    body = np.abs(pixels - pixels[4, 4]).max(2) > 9
    top = np.flatnonzero(body.sum(1) > 6)[0]
    across = np.flatnonzero(body[top : top + 330].sum(0) > 30)
    x = int((across[0] + across[-1]) / 2 - side / 2)
    y = int(top - side * above)
    face = image.crop((x, y, x + side, y + side))

    return np.asarray(face.resize((CELL - EDGE * 2,) * 2, Image.LANCZOS, reducing_gap=3))


def main(shots, sheet_path):
    names = roster()
    edge = np.asarray(Image.open(sheet_path).convert("RGBA"))[:CELL, :CELL, 3]
    rows = -(-len(names) // COLS)
    sheet = np.zeros((rows * CELL, COLS * CELL, 4), np.uint8)
    sheet[..., :3] = (114, 121, 137)

    for i, name in enumerate(names):
        y, x = i // COLS * CELL, i % COLS * CELL
        face = portrait(Path(shots) / f"{name}.rest.lod0.final.head.png", *FRAME.get(name, PLAIN))
        sheet[y : y + CELL, x : x + CELL, :3] = np.pad(face, ((EDGE, EDGE), (EDGE, EDGE), (0, 0)), "edge")
        sheet[y : y + CELL, x : x + CELL, 3] = edge

    Image.fromarray(sheet).save(sheet_path, optimize=True)


if __name__ == "__main__":
    main(*sys.argv[1:3])
