import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter


def images(path):
    raw = Path(path).read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    doc, body = json.loads(raw[20:20 + size]), raw[28 + size:]

    def load(slot):
        view = doc["bufferViews"][doc["images"][doc["textures"][slot["index"]]["source"]]["bufferView"]]
        at = view.get("byteOffset", 0)

        return Image.open(io.BytesIO(body[at:at + view["byteLength"]])).convert("RGB")

    material = doc["materials"][0]
    normal = material.get("normalTexture")

    return load(material["pbrMetallicRoughness"]["baseColorTexture"]), load(normal) if normal else None


def painted(base, size, strength):
    grey = np.asarray(base.convert("L").resize((size, size), Image.LANCZOS), np.float32) / 255
    tone = np.log(grey + 0.06)
    height = 0.55 * (gaussian_filter(tone, 0.8) - gaussian_filter(tone, 5)) + 0.9 * (gaussian_filter(tone, 3) - gaussian_filter(tone, 18))
    height = np.tanh(height * 2.2) / 2.2
    dy, dx = np.gradient(height)

    return -dx * strength, dy * strength


def main():
    source, target, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
    authored, relief = float(sys.argv[4]), float(sys.argv[5])
    base, normal = images(source)
    x, y = painted(base, size, relief)

    if normal and authored:
        n = np.asarray(normal.resize((size, size), Image.LANCZOS), np.float32) / 127.5 - 1
        z = np.maximum(n[..., 2], 0.3)
        x, y = x + n[..., 0] / z * authored, y + n[..., 1] / z * authored

    out = np.dstack((x, y, np.ones_like(x)))
    out /= np.linalg.norm(out, axis=2, keepdims=True)
    out[..., 2] = np.maximum(out[..., 2], 0.4)
    print(Path(target).name, "tilt", np.hypot(x, y).mean().round(3), "authored", normal is not None)
    Image.fromarray(np.uint8(np.clip(out * 127.5 + 128, 0, 255))).save(target, **({"quality": 90, "subsampling": 0} if target.endswith("jpg") else {}))


main()
