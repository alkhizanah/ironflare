import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scan
import wear
import detail

WANT = {
    "board0": (1.2, 1.18, 1.14), "board1": (1.2, 1.18, 1.14), "board2": (1.2, 1.18, 1.14), "board3": (1.2, 1.18, 1.14),
    "log": (1.08, 1.1, 1.12), "panel": (1.02, 1.1, 1.2), "panelgrey": (1.04, 1.1, 1.18), "cut": (.92, .88, .8),
    "shutter": (.9, .78, .76), "rock": (1.10, 1.02, .92), "masonry": (1.10, 1.02, .92), "block": (1.12, 1.03, .9),
    "lime": (1.37, 1.34, 1.42), "front": (1.37, 1.34, 1.42),
}
DARK = {"chalet": (.98, .94, .88), "cabin": (.98, .96, .92), "barn": (.98, .96, .92)}
TIMBER = {"panel", "panelgrey", "log", "board0", "board1", "board2", "board3"}
PAINTED = {"patrol": (.62, .98, .92), "starthut": (.5, .74, .76)}
STEEL = {"pylon", "chair", "mast"}


def means(path):
    sheet = np.asarray(Image.open(path).convert("RGB"), float)

    return {name: sheet[2 * y:2 * y + 2 * h, 2 * x:2 * x + 2 * w].mean((0, 1)) for name, (x, y, w, h) in scan.RECT.items()}


def recolour(mesh, name, before, after):
    colour = mesh.col[:, :3].astype(float)
    count = 0

    for ids in mesh.groups:
        try:
            kind = wear.swatch(mesh, ids)
        except ValueError:
            continue

        c = colour[ids]
        source = "panel" if kind == "panelgrey" else kind

        if kind == "snow":
            c = 255 - (255 - c) * np.array([.5, .56, .62])
        elif kind in ("glass", "liftglass"):
            c = c / c.max() * np.array([238, 242, 246])
        elif name in STEEL and kind in ("beam0", "beam1", "plate"):
            c = c * [1.12, 1.2, 1.12]
        elif name in PAINTED and source == "panel":
            c = c.mean(1, keepdims=True) * PAINTED[name] * before[source] / after[source] * (before[source] @ [.22, .66, .12] / before[source])
        elif kind in WANT and not (kind == "shutter" and c[:, 0].mean() > c[:, 1].mean()):
            deep = DARK.get(name, (1, 1, 1)) if kind in TIMBER else (1, 1, 1)
            c = c * (np.array(WANT[kind]) * deep * before[source] / after[source])
        elif source in before:
            c = c * (before[source] / after[source])

        peak = c.max()
        colour[ids] = c * min(1, 252 / peak) if peak > 0 else c
        count += len(ids)

    mesh.col[:, :3] = np.uint8(np.clip(colour, 0, 252) + .5)

    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    before, after = means(args.before), means(args.after)
    detail.STAMP = wear.STAMP
    change = 0

    for path in sorted(args.source.glob("*.glb")):
        name = path.name.split(".")[0]

        if name in detail.SCANNED_TREES or "impostor" in path.name:
            continue

        mesh = detail.Mesh(path)

        if not recolour(mesh, name, before, after):
            continue

        detail.stamp(mesh, args.out / path.name)
        change += (args.out / path.name).stat().st_size - path.stat().st_size

    print("bytes change", change)


main()
