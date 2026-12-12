import io
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import glbtint

path = sys.argv[1]
size = int(os.environ.get("SIZE", "9"))
doc, blob = glbtint.read(path)

for img in doc.get("images", []):
    bv = doc["bufferViews"][img["bufferView"]]
    o = bv.get("byteOffset", 0)
    im = Image.open(io.BytesIO(bytes(blob[o:o + bv["byteLength"]]))).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    lum = a.mean(2)
    dark = Image.fromarray(((lum < 90) * 255).astype(np.uint8))
    closed = np.asarray(dark.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))) > 0
    fill = closed & (lum >= 90)
    light = Image.fromarray(((lum > 170) * 255).astype(np.uint8))
    lclosed = np.asarray(light.filter(ImageFilter.MaxFilter(size)).filter(ImageFilter.MinFilter(size))) > 0
    lfill = lclosed & (lum <= 170) & ~fill
    blur = np.asarray(im.filter(ImageFilter.MedianFilter(size if size % 2 else size + 1))).astype(np.float32)
    dark_col = np.median(a[(lum < 90) & ~fill], axis=0) if ((lum < 90) & ~fill).any() else np.array([30, 30, 32])
    light_col = np.median(a[(lum > 170)], axis=0) if (lum > 170).any() else np.array([220, 220, 220])
    a[fill] = dark_col
    a[lfill] = light_col
    out = io.BytesIO()
    Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(out, "PNG")
    data = out.getvalue()
    bv["byteOffset"] = len(blob)
    bv["byteLength"] = len(data)
    img["mimeType"] = "image/png"
    blob.extend(data)
    print("detext", img.get("name"), f"dark-fill {fill.mean() * 100:.2f}% light-fill {lfill.mean() * 100:.2f}%")

glbtint.write(path, doc, blob)
