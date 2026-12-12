import argparse
import json
from pathlib import Path
import struct
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor

CANOPIES = {"cherry", "maple", "tree", "bush"}
GLASS = np.array([.25, .33, .43])
FRAME = np.array([.62, .63, .64])
RENDER = {
    "white": ((.90, .885, .85), 2),
    "warm": ((.77, .74, .68), 2),
    "beige": ((.86, .80, .69), 2),
    "tile": ((.85, .845, .82), 4),
    "concrete": ((.71, .705, .69), 26),
    "cream": ((.91, .87, .76), 2),
    "charcoal": ((.33, .33, .335), 38),
    "brown": ((.38, .35, .32), 38),
    "cedar": ((.47, .43, .39), 34),
}
FINISH = {
    "shop2": ("beige", "brown"),
    "shop3": ("tile", "charcoal"),
    "corner": ("white", "charcoal"),
    "parlour": ("concrete", "charcoal"),
    "apartment": ("cream", "warm"),
    "wide": ("warm", "charcoal"),
    "konbini": ("white", "warm"),
    "tower": ("concrete", "warm"),
    "barhut": ("warm", "cedar"),
}


def paint(rgb, color, sel, h, target):
    tone, slot = RENDER[target]
    lum = rgb[sel] @ [.30, .59, .11]
    rel = np.clip((lum / max(lum.mean(), 1e-3)) ** .55, .6, 1.25)
    band = 1 - .07 * np.exp(-((((h[sel] + .15) % 3.1) - .15) ** 2) / .02)
    rgb[sel] = np.array(tone) * (rel * band)[:, None]
    color[sel, 3] = slot * (np.iinfo(color.dtype).max + 1) // 64


def facade(name, rgb, color, layer, xyz):
    x, h, z = xyz.T
    main, second = FINISH[name]
    wall = layer == 2
    lower = layer == 4
    trim = layer == 14
    if wall.any():
        paint(rgb, color, wall, h, main)
    if lower.any():
        paint(rgb, color, lower, h, second)
    if trim.any():
        paint(rgb, color, trim, h, "warm")
    seen = wall | lower | trim
    blotch = np.sin(1.7 * x + .6 * z + 2.1 * np.sin(.9 * h)) * np.cos(1.3 * z - .8 * x + .7 * h)
    streak = np.clip(np.sin(3.1 * x + 2.3 * z) * 1.4 - .4, 0, 1) * np.clip(1 - h / 9, 0, 1)
    foot = np.exp(-h / .6)
    rgb[seen] *= (1 + .04 * blotch[seen] - .07 * streak[seen] - .16 * foot[seen])[:, None]

    pane = layer == 20
    rgb[pane] = GLASS * np.clip(rgb[pane] @ [.3, .59, .11] / .3, .7, 1.3)[:, None] ** .3
    frame = layer == 30
    rgb[frame] = FRAME * np.clip(rgb[frame] @ [.3, .59, .11] / .6, .7, 1.3)[:, None] ** .35
    roof = layer == 12
    grey = rgb[roof] @ [.3, .59, .11]
    rgb[roof] = (grey[:, None] + (rgb[roof] - grey[:, None]) * .35) * .92


def canopy(name, rgb, layer, xyz, normal):
    leaves = layer == 1
    if not leaves.any():
        return
    pts = xyz[leaves]
    centre = pts.mean(0)
    span = np.maximum(pts.max(0) - pts.min(0), 1e-3)
    radial = (pts - centre) / span
    radial[:, 1] += .55
    radial /= np.linalg.norm(radial, axis=1, keepdims=True) + 1e-6
    soft = normal[leaves] * .25 + radial * .75
    normal[leaves] = soft / (np.linalg.norm(soft, axis=1, keepdims=True) + 1e-6)

    c = rgb[leaves]
    lum = c @ [.30, .59, .11]
    mean = lum.mean()
    c = mean + (c - mean) * .6
    g = c @ [.30, .59, .11]
    k = {"cherry": .80, "maple": .88, "tree": .82, "bush": .82}[name]
    c = g[:, None] + (c - g[:, None]) * k
    if name in {"tree", "bush"}:
        c = c * [1.0, .97, .96]
    rgb[leaves] = c


def weather(source, dest):
    name = source.name.split(".")[0]
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]

            def stream(key):
                return accessor(doc, data, 28 + length, attrs[key])

            color = stream("COLOR_0")
            maximum = np.iinfo(color.dtype).max
            rgb = color[:, :3].astype(float) / maximum
            layer = np.rint(color[:, 3].astype(float) * 64 / maximum).astype(int)
            xyz = stream("POSITION").astype(float)

            if name in FINISH:
                facade(name, rgb, color, layer, xyz)

            if name in CANOPIES:
                normal = stream("NORMAL")
                soft = normal.astype(float)
                canopy(name, rgb, layer, xyz, soft)
                normal[:] = soft.astype(normal.dtype)

            color[:, :3] = np.rint(np.clip(rgb, 0, 1) * 255) * (maximum // 255)
    dest.write_bytes(data)


def main():
    parser = argparse.ArgumentParser()
    for key in ("originals", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    for name in sorted(set(FINISH) | CANOPIES):
        for source in sorted(args.originals.glob(name + ".*glb")):
            weather(source, args.output / source.name)


if __name__ == "__main__":
    main()
