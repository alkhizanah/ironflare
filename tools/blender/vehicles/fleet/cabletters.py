import io
import json
import struct
import sys

import numpy as np
from PIL import Image, JpegImagePlugin

INK = [
    ((554, 411, 701, 460), -42, 362, 3),
    ((536, 472, 697, 492), -42, 380, 3),
    ((755, 456, 904, 505), -42, 408, 3),
    ((761, 511, 899, 529), -42, 430, 5),
    ((899, 513, 922, 529), -42, 434, -4),
]
TRUNK_NUMBER = (1051, 1884, 1067, 1973)
TRUNK_FILL = 14


def read(path):
    data = open(path, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + size])
    start = 20 + size + 8
    blob = data[start : start + doc["buffers"][0]["byteLength"]]

    return doc, blob


def write(path, doc, blob):
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob += b"\0" * (-len(blob) % 4)
    total = 12 + 8 + len(text) + 8 + len(blob)
    out = struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(text), 0x4E4F534A) + text
    out += struct.pack("<II", len(blob), 0x004E4942) + blob

    open(path, "wb").write(out)


def replace_view(doc, blob, index, data):
    views = doc["bufferViews"]
    parts = []

    for i, view in enumerate(views):
        start = view.get("byteOffset", 0)
        parts.append(data if i == index else blob[start : start + view["byteLength"]])

    out = bytearray()

    for view, part in zip(views, parts):
        out += b"\0" * (-len(out) % 4)
        view["byteOffset"] = len(out)
        view["byteLength"] = len(part)
        out += part

    doc["buffers"][0]["byteLength"] = len(out)

    return bytes(out)


def blur(img, reach):
    padded = np.pad(img, ((0, 0), (reach, reach), (0, 0)), mode="edge")
    sums = np.cumsum(np.pad(padded, ((0, 0), (1, 0), (0, 0))), axis=1)

    return (sums[:, 2 * reach + 1 :] - sums[:, : -2 * reach - 1]) / (2 * reach + 1)


def move_ink(px, source, box, shift, grain, lead):
    x0, y0, x1, y1 = box
    h = y1 - y0
    region = source[y0:y1, x0:x1].astype(np.float32)
    top = y0 - lead if lead > 0 else y1 - lead - 3
    above = blur(source[top : top + 3, x0:x1].astype(np.float32), 8).mean(0)
    below = blur(source[y1 : y1 + 3, x0:x1].astype(np.float32), 8).mean(0)
    t = ((np.arange(h, dtype=np.float32) + 0.5) / h)[:, None, None]
    paint = above[None] * (1 - t) + below[None] * t
    patch = source[grain : grain + h, x0:x1].astype(np.float32)
    grit = np.clip(patch / np.maximum(blur(patch, 8), 1), 0.85, 1.1)
    ink = np.clip(region / np.maximum(paint, 1), 0, 1)
    px[y0:y1, x0:x1] = np.clip(paint * grit + 0.5, 0, 255).astype(np.uint8)
    target = px[y0 + shift : y1 + shift, x0:x1].astype(np.float32)
    px[y0 + shift : y1 + shift, x0:x1] = np.clip(target * ink + 0.5, 0, 255).astype(np.uint8)


def clear_number(px):
    x0, y0, x1, y1 = TRUNK_NUMBER
    px[y0:y1, x0:x1] = px[y0:y1, x0 + TRUNK_FILL : x1 + TRUNK_FILL]


def main(src, dst):
    doc, blob = read(src)
    index = doc["images"][0]["bufferView"]
    view = doc["bufferViews"][index]
    start = view.get("byteOffset", 0)
    original = Image.open(io.BytesIO(blob[start : start + view["byteLength"]]))
    px = np.array(original.convert("RGB"))

    source = px.copy()

    for box, shift, grain, lead in INK:
        move_ink(px, source, box, shift, grain, lead)

    clear_number(px)

    buf = io.BytesIO()
    Image.fromarray(px).save(buf, "JPEG", qtables=original.quantization, subsampling=JpegImagePlugin.get_sampling(original))
    blob = replace_view(doc, blob, index, buf.getvalue())

    write(dst, doc, blob)


main(sys.argv[1], sys.argv[2])
