import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/foliage")]

import etcgen
import foliage
import suburb

PETAL = np.array([1.0, 0.9, 0.95])
LEAF = np.array([0.74, 0.44, 0.72])
BARK_EDGE = 0.447
KINDS = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


class Tree:
    def __init__(self, path):
        self.data = bytearray(path.read_bytes())
        size = struct.unpack_from("<I", self.data, 12)[0]
        self.doc = json.loads(self.data[20 : 20 + size])
        self.start = 28 + size
        prim = self.doc["meshes"][0]["primitives"][0]
        names = prim["attributes"]
        self.pos, self.nrm, self.uv, self.col = (self.stream(names[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
        self.idx = self.stream(prim["indices"]).reshape(-1, 3)

    def stream(self, index):
        acc = self.doc["accessors"][index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        width = WIDTH[acc["type"]]

        return np.frombuffer(self.data, KINDS[acc["componentType"]], acc["count"] * width, self.start + view.get("byteOffset", 0) + acc.get("byteOffset", 0)).reshape(-1, width)


def pale(tree):
    r, g, b = tree.col[:, :3].astype(float).T
    petal = (b > g) & (g < r * 0.98)
    tree.col[petal, :3] = np.rint(np.clip(r[petal, None] * PETAL, 0, 255)).astype(np.uint8)

    return int(petal.sum())


def crimson(tree):
    leaf = tree.uv[:, 0] % 1 > BARK_EDGE
    tree.col[leaf, :3] = np.rint(tree.col[leaf, :3] * LEAF).astype(np.uint8)

    return int(leaf.sum())


def card(tree, image, stem):
    hero = dict(
        pos=tree.pos.astype(float),
        nrm=tree.nrm.astype(float),
        uv=tree.uv.astype(float),
        col=tree.col.astype(float) / 255,
        idx=tree.idx,
        tex=np.asarray(image.convert("RGBA")).astype(float) / 255,
        shade=0.83 + 0.17 * tree.nrm[:, 1].clip(0, 1),
    )
    foliage.impostor([hero], str(stem), 1.06)
    far = Path(f"{stem}.impostor.glb")
    doc, blob = etcgen.read_glb(far)
    pixels = np.asarray(etcgen.glb_image(far, 0))
    compact = suburb.with_mask(np.rint(pixels[:, :, :3].astype(float) / 5) * 5, pixels, 2)
    suburb.save(far, doc, blob, compact)
    foliage.write_etc(f"{stem}.impostor.m1.etc", compact, True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    for name, paint in (("cherry", pale), ("maple", crimson)):
        for level in ("", ".lod1", ".lod2"):
            path = args.source / f"{name}{level}.glb"
            tree = Tree(path)

            if not args.keep:
                print(path.name, "leaf vertices", paint(tree), "of", len(tree.col))

            (args.output / path.name).write_bytes(tree.data)

            if not level:
                card(tree, etcgen.glb_image(path, 0), args.output / name)


if __name__ == "__main__":
    main()
