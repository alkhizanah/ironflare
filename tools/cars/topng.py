import io
import sys

from PIL import Image

import glbtint

for path in sys.argv[1:]:
    doc, blob = glbtint.read(path)
    n = 0

    for img in doc.get("images", []):
        if img.get("mimeType") == "image/png" or "bufferView" not in img:
            continue

        bv = doc["bufferViews"][img["bufferView"]]
        o = bv.get("byteOffset", 0)
        im = Image.open(io.BytesIO(bytes(blob[o:o + bv["byteLength"]])))
        out = io.BytesIO()
        im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(out, "PNG")
        data = out.getvalue()
        bv["byteOffset"] = len(blob)
        bv["byteLength"] = len(data)
        img["mimeType"] = "image/png"
        blob.extend(data)
        n += 1

    glbtint.write(path, doc, blob)
    print(path.split("/")[-1], "converted", n)
