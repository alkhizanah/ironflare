import colorsys
import io
import os
import sys

import numpy as np
from PIL import Image

import glbtint

SAT = float(os.environ.get("SAT", "0.7"))
VAL = float(os.environ.get("VAL", "0.92"))
WARM = np.array([0.80, 0.74, 0.64])
PULL = float(os.environ.get("PULL", "0.08"))


def dust_rgb(c):
    h, s, v = colorsys.rgb_to_hsv(*c)
    r = np.array(colorsys.hsv_to_rgb(h, s * SAT, v * VAL))

    return list(r * (1 - PULL) + WARM * PULL * v)


def dust_img(a):
    rgb = a[:, :, :3]
    mx = rgb.max(2, keepdims=True)
    grey = rgb.mean(2, keepdims=True)
    out = grey + (rgb - grey) * SAT
    out = out * VAL
    out = out * (1 - PULL) + WARM * PULL * mx
    a[:, :, :3] = np.clip(out, 0, 1)

    return a


for path in sys.argv[1:]:
    doc, blob = glbtint.read(path)

    for m in doc.get("materials", []):
        p = m.setdefault("pbrMetallicRoughness", {})
        c = p.get("baseColorFactor", [1, 1, 1, 1])

        if c[:3] != [1, 1, 1]:
            srgb = [1.055 * x ** (1 / 2.4) - 0.055 if x > 0.0031308 else x * 12.92 for x in c[:3]]
            p["baseColorFactor"] = dust_rgb(srgb) + [c[3]]

    for img in doc.get("images", []):
        if "bufferView" not in img:
            continue

        bv = doc["bufferViews"][img["bufferView"]]
        o = bv.get("byteOffset", 0)
        im = Image.open(io.BytesIO(bytes(blob[o:o + bv["byteLength"]])))
        mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
        a = np.asarray(im.convert(mode)).astype(np.float32) / 255
        a = dust_img(a)
        out = io.BytesIO()
        Image.fromarray((a * 255).astype(np.uint8), mode).save(out, "PNG")
        data = out.getvalue()
        bv["byteOffset"] = len(blob)
        bv["byteLength"] = len(data)
        img["mimeType"] = "image/png"
        blob.extend(data)

    glbtint.write(path, doc, blob)
    print("dusted", path.split("/")[-2])
