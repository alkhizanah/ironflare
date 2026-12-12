import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw

import swat_paint as sp

S = 1024


def cloth_map(parts):
    im = Image.new("L", (S, S), 0)
    pen = ImageDraw.Draw(im)

    for name, loop in json.load(open(parts)):
        if name.startswith("body_low"):
            pen.polygon([(u * S, (1 - v) * S) for u, v in loop], fill=255)

    return np.asarray(im) > 127


def save(path, doc, blob):
    import struct

    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 28 + len(js) + len(blob)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def run(d, parts, k, name):
    cloth = cloth_map(parts)

    for suffix in (".glb", ".lod1.glb", ".lod2.glb"):
        soften(os.path.join(d, name + suffix), cloth, k)


def soften(path, cloth, k):
    doc, blob = sp.read(path)
    pr = doc["meshes"][0]["primitives"][0]
    P = sp.accessor(doc, blob, pr["attributes"]["POSITION"])
    N = sp.accessor(doc, blob, pr["attributes"]["NORMAL"])
    uv = sp.accessor(doc, blob, pr["attributes"]["TEXCOORD_0"])
    px = np.clip((uv[:, 0] * S).astype(int), 0, S - 1)
    py = np.clip((uv[:, 1] * S).astype(int), 0, S - 1)
    hit = cloth[py, px]
    axis = np.zeros_like(N)
    arm = (np.abs(P[:, 0]) > 0.2) & (P[:, 1] > 1.3)
    axis[arm, 0] = 1.0
    axis[~arm, 1] = 1.0
    out = N - axis * ((N * axis).sum(1) * (1 - k))[:, None]
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-6)[:, None]
    N[hit] = out[hit]
    a = doc["accessors"][pr["attributes"]["NORMAL"]]
    v = doc["bufferViews"][a["bufferView"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    raw = bytearray(blob)
    raw[start : start + N.nbytes] = N.astype(np.float32).tobytes()
    save(path, doc, bytes(raw))
    print("SOFT", os.path.basename(path), int(hit.sum()), len(N))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else "swat")
