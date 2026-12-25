import json
import os
import shutil
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

KINDS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
KEEP = 0.27


def triangles(path):
    raw = open(path, "rb").read()
    size = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + size])
    body = 28 + size

    def read(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind, wide = np.dtype(KINDS[a["componentType"]]), WIDE[a["type"]]
        step = view.get("byteStride", kind.itemsize * wide)
        start = body + view.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.ndarray((a["count"], wide), kind, raw, start, (step, kind.itemsize))

    parts = [p for m in doc["meshes"] for p in m["primitives"]]
    return np.concatenate([read(p["attributes"]["POSITION"]).astype(float)[read(p["indices"]).reshape(-1, 3).astype(int)] for p in parts])


def outline(tris, low, scale):
    views = []
    for pair in ([0, 1], [2, 1], [0, 2]):
        image = Image.new("1", (100, 100))
        pen = ImageDraw.Draw(image)
        for t in (tris[:, :, pair] - low[pair]) * scale:
            pen.polygon([tuple(p) for p in t], fill=1)
        views.append(np.asarray(image))
    return views


def loss(full, low, scale, path):
    pairs = zip(full, outline(triangles(path), low, scale))
    return max(1 - (a & b).sum() / max((a | b).sum(), 1) for a, b in pairs)


if __name__ == "__main__":
    folder = sys.argv[1]
    for name in sys.argv[2:]:
        root = os.path.join(folder, name)
        steps = open(root + ".lods").read().split()
        errors, tail = [s for s in steps if s != "chain"], [s for s in steps if s == "chain"]
        points = triangles(root + ".glb")
        low = points.reshape(-1, 3).min(0)
        scale = 98 / np.ptp(points.reshape(-1, 3), axis=0).max()
        full = outline(points, low, scale)
        good = 0
        while good < len(errors) and loss(full, low, scale, f"{root}.lod{good + 1}.glb") <= KEEP:
            good += 1
        print(name, "keeps", good, "of", len(errors), "levels")
        if good == len(errors):
            continue
        for part in [""] + [f".lod{i + 1}" for i in range(good)]:
            for kind in (".glb", ".ao"):
                if os.path.exists(root + part + kind):
                    shutil.copyfile(root + part + kind, f"{root}.pc{part}{kind}")
        open(root + ".pc.lods", "w").write(" ".join(errors[:good] + tail) + "\n")
