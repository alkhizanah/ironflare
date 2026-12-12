import io
import sys

import numpy as np
from PIL import Image

import glbtint

RUBBER = 0.17

for path in sys.argv[1:]:
    doc, blob = glbtint.read(path)

    for m in doc.get("materials", []):
        p = m.setdefault("pbrMetallicRoughness", {})
        c = p.get("baseColorFactor", [1, 1, 1, 1])

        if "baseColorTexture" not in p and max(c[:3]) < RUBBER:
            p["baseColorFactor"] = [RUBBER, RUBBER, RUBBER * 1.04, c[3]]

    for img in doc.get("images", []):
        bv = doc["bufferViews"][img["bufferView"]]
        o = bv.get("byteOffset", 0)
        im = Image.open(io.BytesIO(bytes(blob[o:o + bv["byteLength"]])))
        mode = "RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"
        a = np.asarray(im.convert(mode)).astype(np.float32) / 255
        lum = a[:, :, :3].mean(2)
        dark = lum < RUBBER
        a[dark, :3] = RUBBER * 0.8 + a[dark, :3] * 0.6
        out = io.BytesIO()
        Image.fromarray((a * 255).astype(np.uint8), mode).save(out, "PNG")
        data = out.getvalue()
        bv["byteOffset"] = len(blob)
        bv["byteLength"] = len(data)
        img["mimeType"] = "image/png"
        blob.extend(data)

    glbtint.write(path, doc, blob)
    print("tyres", path.split("/")[-2])
