"""Bake Japan HD finishes and matching LODs from their individual painted UV layouts.

python3 tools/blender/japan_surface_tags.py ORIGINAL_JAPAN STAGING_JAPAN
Keep the original inputs. Use --check to compare against the staged output.
"""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from islands_finish import ENAMEL, GLASS, MATTE, METAL, PAINT, RUST, STONE, TIMBER, get, read, split


# Bounds in units of 1/256 of the full kit-specific sheet. Regions are
# ordered from large assemblies to small fittings. Omitted regions keep the
# original shader response, including any homogeneous finish in finish.zig.
FACADE = {
    "apartment": [
        (0, 128, 150, 230, ENAMEL),
        (181, 125, 256, 215, ENAMEL),
        (151, 169, 184, 207, GLASS),
        (184, 185, 201, 206, GLASS),
        (235, 119, 253, 139, GLASS),
        (239, 139, 256, 171, GLASS),
        (246, 190, 256, 207, GLASS),
    ],
    "barhut": [
        (0, 0, 256, 71, PAINT),
        (155, 0, 256, 207, PAINT),
        (0, 169, 106, 186, PAINT),
        (76, 185, 106, 240, PAINT),
        (0, 186, 76, 218, ENAMEL),
        (233, 213, 249, 237, GLASS),
    ],
    "corner": [
        (0, 148, 256, 204, ENAMEL),
        (72, 149, 104, 185, TIMBER),
        (104, 149, 171, 171, GLASS),
        (218, 149, 252, 169, GLASS),
        (139, 171, 214, 187, MATTE),
        (232, 170, 241, 187, GLASS),
    ],
    "konbini": [
        (0, 66, 177, 126, ENAMEL),
        (0, 66, 45, 126, TIMBER),
        (131, 66, 177, 126, TIMBER),
        (79, 132, 245, 157, MATTE),
        (79, 157, 197, 200, ENAMEL),
        (197, 157, 238, 218, TIMBER),
        (20, 216, 88, 237, ENAMEL),
        (157, 217, 199, 241, MATTE),
        (199, 217, 215, 236, GLASS),
    ],
    "parlour": [
        (51, 0, 181, 124, ENAMEL),
        (128, 128, 249, 186, ENAMEL),
        (129, 186, 152, 215, GLASS),
        (170, 186, 188, 201, GLASS),
        (133, 229, 251, 242, MATTE),
    ],
    "shop2": [
        (0, 0, 256, 71, PAINT),
        (191, 73, 254, 116, TIMBER),
        (244, 116, 254, 132, GLASS),
        (16, 195, 56, 222, GLASS),
        (56, 195, 78, 218, ENAMEL),
        (151, 218, 224, 238, MATTE),
        (56, 218, 150, 238, ENAMEL),
    ],
    "shop3": [
        (242, 2, 256, 22, GLASS),
        (158, 65, 250, 108, TIMBER),
        (232, 127, 248, 193, GLASS),
        (232, 193, 254, 210, ENAMEL),
        (0, 226, 84, 245, MATTE),
        (154, 218, 210, 242, GLASS),
    ],
    "tower": [
        (0, 136, 150, 210, ENAMEL),
        (180, 135, 245, 157, GLASS),
        (180, 157, 212, 177, GLASS),
        (11, 210, 32, 230, GLASS),
    ],
    "wide": [
        (139, 0, 220, 52, TIMBER),
        (222, 1, 251, 20, GLASS),
        (239, 20, 255, 59, GLASS),
        (226, 55, 242, 79, GLASS),
        (148, 152, 217, 199, ENAMEL),
        (149, 213, 216, 225, PAINT),
    ],
}
FITTINGS = {
    # Small panels and inserts in assets which already have an overall finish.
    "ac": (MATTE, [(0, 136, 112, 220, METAL), (111, 149, 176, 215, METAL), (0, 220, 172, 254, METAL)]),
    "bikerack": (MATTE, [(23, 22, 77, 255, ENAMEL), (127, 51, 162, 251, ENAMEL)]),
    "meter": (MATTE, [(84, 94, 135, 130, GLASS), (82, 171, 123, 207, GLASS), (214, 172, 255, 201, GLASS)]),
    "postbox": (MATTE, [(130, 5, 186, 37, METAL), (98, 184, 127, 251, METAL)]),
    "shutter": (MATTE, [(0, 128, 62, 255, STONE), (62, 120, 120, 162, METAL)]),
    "toolshed": (MATTE, [(0, 0, 121, 29, METAL), (120, 0, 245, 27, RUST)]),
    # Textile, paper lanterns, rubber and electrical insulation stay diffuse.
    "awning": (MATTE, [(171, 34, 203, 256, ENAMEL), (209, 45, 219, 256, METAL)]),
    "barrow": (ENAMEL, [(183, 17, 238, 142, MATTE), (3, 168, 101, 190, TIMBER), (242, 45, 255, 237, RUST)]),
    "bench": (TIMBER, [(166, 62, 192, 248, ENAMEL), (0, 64, 162, 79, RUST)]),
    "bin": (MATTE, [(0, 128, 127, 256, METAL)]),
    "board": (TIMBER, [(124, 80, 199, 255, PAINT), (101, 32, 124, 126, METAL)]),
    "compost": (TIMBER, [(0, 199, 52, 256, MATTE), (31, 30, 202, 47, RUST)]),
    "cone": (MATTE, [(0, 126, 110, 145, PAINT), (0, 170, 166, 195, PAINT)]),
    "drop": (MATTE, [(177, 33, 224, 256, METAL)]),
    "drum": (MATTE, [(0, 128, 127, 256, METAL)]),
    "greenhouse": (
        GLASS,
        [
            (153, 0, 242, 64, MATTE),
            (172, 111, 208, 150, TIMBER),
            (0, 236, 256, 256, STONE),
            (100, 172, 105, 214, ENAMEL),
        ],
    ),
    "grill": (
        RUST,
        [
            (0, 0, 255, 17, METAL),
            (76, 87, 116, 141, TIMBER),
            (116, 87, 151, 141, MATTE),
            (204, 214, 240, 246, METAL),
        ],
    ),
    "kanji": (TIMBER, [(93, 7, 181, 253, PAINT), (185, 5, 246, 70, ENAMEL), (242, 71, 255, 253, METAL)]),
    "lamp": (
        ENAMEL,
        [
            (0, 157, 78, 256, GLASS),
            (86, 39, 98, 71, GLASS),
            (208, 87, 223, 127, GLASS),
            (201, 199, 210, 231, GLASS),
        ],
    ),
    "lantern": (MATTE, [(0, 15, 162, 106, ENAMEL), (192, 46, 241, 106, ENAMEL)]),
    "laundry": (MATTE, [(0, 0, 11, 255, METAL), (203, 0, 220, 250, METAL)]),
    "mirror": (ENAMEL, [(77, 86, 106, 116, GLASS), (117, 84, 170, 138, GLASS), (0, 215, 230, 227, METAL)]),
    "noren": (MATTE, [(0, 9, 255, 74, TIMBER), (216, 75, 253, 255, TIMBER)]),
    "pole": (
        MATTE,
        [
            (0, 107, 74, 256, TIMBER),
            (73, 174, 139, 256, TIMBER),
            (87, 53, 132, 86, METAL),
            (162, 206, 219, 256, TIMBER),
            (222, 12, 244, 197, METAL),
        ],
    ),
    "ramen": (
        MATTE,
        [
            (0, 0, 253, 52, TIMBER),
            (0, 52, 249, 96, PAINT),
            (0, 96, 106, 126, TIMBER),
            (149, 147, 235, 211, TIMBER),
            (213, 184, 255, 228, TIMBER),
        ],
    ),
    "signal": (ENAMEL, [(238, 144, 255, 190, GLASS), (0, 89, 80, 119, GLASS)]),
    "stairs": (ENAMEL, [(0, 98, 80, 156, METAL), (196, 0, 212, 250, METAL)]),
    "vending": (
        ENAMEL,
        [
            (114, 33, 182, 77, GLASS),
            (182, 30, 241, 75, GLASS),
            (169, 123, 195, 226, METAL),
            (191, 179, 224, 224, MATTE),
        ],
    ),
    "wheelie": (MATTE, [(0, 35, 64, 78, METAL), (228, 17, 247, 125, METAL)]),
}


def apply(path, fallback, charts):
    doc, data, raw = read(path)
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            material = doc["materials"][primitive.get("material", 0)]
            assert material.get("alphaMode", "OPAQUE") == "OPAQUE"
            attrs = primitive["attributes"]
            rgba = get(doc, data, attrs["COLOR_0"])
            assert rgba.dtype in (np.uint8, np.uint16) and rgba.shape[1] == 4
            scale = np.iinfo(rgba.dtype).max // 255
            face = get(doc, data, primitive["indices"]).reshape(-1, 3)
            u, v = get(doc, data, attrs["TEXCOORD_0"])[face].mean(1).T * 256
            labels = np.full(len(face), fallback, np.uint8)
            for x0, y0, x1, y1, value in charts:
                labels[(u >= x0) & (u < x1) & (v >= y0) & (v < y1)] = value
            # Only write a connected group when all its faces agree, and
            # no original vertex has an authored alpha value.
            group = split(face)
            lo = np.full(len(rgba), 255, np.uint8)
            hi = np.zeros(len(rgba), np.uint8)
            np.minimum.at(lo, group, labels)
            np.maximum.at(hi, group, labels)
            blocked = group[(rgba[face, 3] != MATTE * scale).any(1)]
            hi[blocked] = MATTE
            mask = (lo[group] == hi[group]) & (labels != MATTE)
            rgba[face[mask], 3] = labels[mask, None].astype(rgba.dtype) * scale
            assert not np.ptp(rgba[face, 3], axis=1).any()
            yield Counter(map(int, labels[mask])), raw


def main(source, target, check):
    if source.resolve() == target.resolve():
        raise ValueError("Use a separate output directory")
    if not check:
        target.mkdir(exist_ok=True, parents=True)
    rules = {**{k: (STONE, v) for k, v in FACADE.items()}, **FITTINGS}
    for name, (fallback, charts) in sorted(rules.items()):
        for path in sorted(source.glob(name + ".hd*.glb")):
            counts = Counter()
            for delta, raw in apply(path, fallback, charts):
                counts.update(delta)
            if not counts:
                continue
            target_file = target / path.name
            if check:
                assert raw == target_file.read_bytes(), path
            else:
                target_file.write_bytes(raw)
            print(path.name, sum(counts.values()), dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    main(args.original, args.output, args.check)
