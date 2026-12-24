import io
import json
import struct
import sys

import numpy as np
from PIL import Image


def retone(source, target, gain, contrast):
    data = open(source, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    scene = json.loads(data[20 : 20 + size])
    body = data[28 + size :]
    parts = [body[v.get("byteOffset", 0) :][: v["byteLength"]] for v in scene["bufferViews"]]

    for image in scene["images"]:
        sheet = np.asarray(Image.open(io.BytesIO(parts[image["bufferView"]])).convert("RGB"), float)
        mean = sheet.mean()
        light = sheet.mean(-1, keepdims=True)
        sheet = sheet * np.clip(light / mean, 0.2, 2) ** (contrast - 1) * np.array(gain)
        out = io.BytesIO()
        Image.fromarray(np.uint8(np.clip(sheet, 0, 255))).save(out, "JPEG", quality=92)
        parts[image["bufferView"]] = out.getvalue()

    packed = b""

    for view, part in zip(scene["bufferViews"], parts):
        packed += b"\0" * (-len(packed) % 4)
        view["byteOffset"], view["byteLength"] = len(packed), len(part)
        packed += part

    packed += b"\0" * (-len(packed) % 4)
    scene["buffers"][0]["byteLength"] = len(packed)
    text = json.dumps(scene, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(packed))
    open(target, "wb").write(head + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(packed), b"BIN\0") + packed)


if __name__ == "__main__":
    retone(sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(",")], float(sys.argv[4]))
