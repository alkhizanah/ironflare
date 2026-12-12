import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import swat_paint as sp
from PIL import Image

folder, name, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
path = os.path.join(folder, name + ".glb")
doc, blob = sp.read(path)
view = doc["bufferViews"][doc["images"][0]["bufferView"]]
start = view.get("byteOffset", 0)
image = Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGB")

if image.width > size:
    image = image.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=92, subsampling=0)
    sp.replace_image(path, path, buf.getvalue())

sp.etc(image, os.path.join(folder, name + ".m1.etc"), size)
print("TEXTURE", name, size, os.path.getsize(path), os.path.getsize(os.path.join(folder, name + ".m1.etc")))
