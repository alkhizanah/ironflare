import io
import json
import struct
import sys

import numpy as np
from PIL import Image

DEPTH = 0.15


def load(path):
    raw = open(path, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20 : 20 + n])
    size = struct.unpack("<I", raw[20 + n : 24 + n])[0]

    return doc, raw[28 + n : 28 + n + size]


def mesh(path):
    doc, blob = load(path)
    p = doc["meshes"][0]["primitives"][0]

    def read(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        kind = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4", 5121: "u1"}[a["componentType"]])
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        step = v.get("byteStride", kind.itemsize * wide)

        return np.array(np.ndarray((a["count"], wide), kind, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (step, kind.itemsize)))

    return read(p["attributes"]["POSITION"]).astype(np.float64), read(p["attributes"]["TEXCOORD_0"]).astype(np.float64), read(p["indices"]).reshape(-1, 3).astype(int)


def part(doc, blob, i):
    v = doc["bufferViews"][i]

    return blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]


def main():
    base, picture, out, *shade = sys.argv[1:]
    doc, blob = load(base)
    slot = doc["images"][0]["bufferView"]
    cap = doc["bufferViews"][slot]["byteLength"]
    image = Image.open(picture).convert("RGB")

    if shade:
        ao = np.asarray(Image.open(shade[0]).convert("L"), np.float32)[..., None] / 255
        image = Image.fromarray((np.asarray(image, np.float32) * (1 - DEPTH * (1 - ao)) + 0.5).astype(np.uint8))

    image.save(out[: -len("glb")] + "color.png")

    for q in range(96, 70, -1):
        buf = io.BytesIO()
        image.save(buf, "JPEG", quality=q, subsampling=0, optimize=True)

        if buf.tell() <= cap:
            break

    doc["images"][0]["mimeType"] = "image/jpeg"
    body = b""

    for i, v in enumerate(doc["bufferViews"]):
        data = buf.getvalue() if i == slot else part(doc, blob, i)
        body += b"\0" * (-len(body) % 4)
        v["byteOffset"], v["byteLength"] = len(body), len(data)
        body += data

    body += b"\0" * (-len(body) % 4)
    doc["buffers"][0]["byteLength"] = len(body)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    open(out, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(body), 0x004E4942) + body)
    old, new = load(base), load(out)
    same = all(part(*old, i) == part(*new, i) for i in range(len(doc["bufferViews"])) if i != slot)
    drop = lambda d: {k: v for k, v in d.items() if k not in ("bufferViews", "buffers", "images")}
    print(out.split("/")[-1], "quality", q, "image", buf.tell(), "of", cap, "geometry identical", same and drop(old[0]) == drop(new[0]), flush=True)


if __name__ == "__main__":
    main()
