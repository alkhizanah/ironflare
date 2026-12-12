import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image


def read(path):
    b = open(path, "rb").read()
    jl = struct.unpack_from("<I", b, 12)[0]
    doc = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl = struct.unpack_from("<I", b, off)[0]
    blob = bytearray(b[off + 8:off + 8 + bl])

    return doc, blob


def write(path, doc, blob):
    pad = lambda x, f: x + f * ((4 - len(x) % 4) % 4)
    js = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    blob = pad(bytes(blob), b"\0")
    doc["buffers"][0]["byteLength"] = len(blob)
    js = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")

    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def recolor(doc, match, rgb):
    for m in doc.get("materials", []):
        if match.lower() in m.get("name", "").lower():
            p = m.setdefault("pbrMetallicRoughness", {})
            a = p.get("baseColorFactor", [1, 1, 1, 1])[3]
            p["baseColorFactor"] = [*rgb, a]
            print("recolor", m["name"], rgb)


def lift(doc, blob, floor):
    for img in doc.get("images", []):
        bv = doc["bufferViews"][img["bufferView"]]
        start, n = bv.get("byteOffset", 0), bv["byteLength"]
        im = Image.open(io.BytesIO(bytes(blob[start:start + n]))).convert("RGBA")
        a = np.asarray(im).astype(np.float32) / 255
        lum = a[:, :, :3].mean(2)
        dark = lum < floor
        a[dark, :3] = a[dark, :3] * 0.5 + floor * 0.75
        out = io.BytesIO()
        Image.fromarray((a * 255).astype(np.uint8)).save(out, "PNG")
        data = out.getvalue()
        bv["byteOffset"] = len(blob)
        bv["byteLength"] = len(data)
        img["mimeType"] = "image/png"
        blob.extend(data)
        print("lift", img.get("name"), f"{dark.mean() * 100:.0f}%")


if __name__ == "__main__":
    path = sys.argv[1]
    doc, blob = read(path)

    for spec in os.environ.get("RECOLOR", "").split(";"):
        if spec.strip():
            name, vals = spec.split("=")
            recolor(doc, name, [float(v) for v in vals.split(",")])

    if os.environ.get("LIFT"):
        lift(doc, blob, float(os.environ["LIFT"]))

    write(path, doc, blob)
