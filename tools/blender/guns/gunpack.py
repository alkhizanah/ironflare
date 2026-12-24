import io
import json
import struct
import sys
from pathlib import Path

import etcpak
import numpy as np
from PIL import Image

MAX_WIDTH = 2048
ETC_WIDTH = 1024


def read_glb(path):
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + n])
    m = struct.unpack("<I", data[20 + n : 24 + n])[0]

    return doc, data[28 + n : 28 + n + m]


def write_glb(path, doc, blob):
    while len(blob) % 4:
        blob += b"\0"

    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 12 + 8 + len(js) + 8 + len(blob)
    Path(path).write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


def fit(im):
    w, h = im.size

    if w <= MAX_WIDTH:
        return im

    return im.resize((MAX_WIDTH, max(4, h * MAX_WIDTH // w)), Image.Resampling.LANCZOS)


def etc_write(im, path):
    im = im.convert("RGBA")

    if im.size[0] > ETC_WIDTH:
        im = im.resize((ETC_WIDTH, max(4, im.size[1] * ETC_WIDTH // im.size[0])), Image.Resampling.LANCZOS)

    w, h = im.size
    chain = [im]

    while min(chain[-1].size) > 4:
        cw, ch = chain[-1].size
        chain.append(chain[-1].resize((max(4, cw // 2), max(4, ch // 2)), Image.Resampling.LANCZOS))

    out = bytearray(b"DFE2") + struct.pack("<HHBB", w, h, len(chain), 0)

    for level in chain:
        lw, lh = level.size
        data = etcpak.compress_etc2_rgb(level.tobytes(), lw, lh)
        out += struct.pack("<I", len(data)) + data

    Path(path).write_bytes(out)


def pack(src, dst):
    doc, blob = read_glb(src)
    views = doc["bufferViews"]
    images = []

    for img in doc.get("images", []):
        v = views[img["bufferView"]]
        raw = blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]
        images.append(Image.open(io.BytesIO(raw)))

    role = {}

    for m in doc.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})

        for key, kind in (("baseColorTexture", "base"), ("metallicRoughnessTexture", "mr")):
            if key in pbr:
                role[doc["textures"][pbr[key]["index"]]["source"]] = kind

        if "normalTexture" in m:
            role[doc["textures"][m["normalTexture"]["index"]]["source"]] = "normal"

    keep_alpha = {doc["textures"][m["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"] for m in doc.get("materials", []) if m.get("alphaMode", "OPAQUE") != "OPAQUE" and "baseColorTexture" in m.get("pbrMetallicRoughness", {})}
    fitted = [fit(im) for im in images]
    out = bytearray()
    new_views = []

    def add(data):
        while len(out) % 4:
            out.append(0)

        new_views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(data)})
        out.extend(data)

        return len(new_views) - 1

    remap = {}

    for i, v in enumerate(views):
        if any(img.get("bufferView") == i for img in doc.get("images", [])):
            continue

        start = v.get("byteOffset", 0)
        nv = dict(v)
        idx = add(blob[start : start + v["byteLength"]])
        nv["byteOffset"] = new_views[idx]["byteOffset"]
        new_views[idx] = nv
        remap[i] = idx

    for a in doc.get("accessors", []):
        a["bufferView"] = remap[a["bufferView"]]

    for k, (img, im) in enumerate(zip(doc.get("images", []), fitted)):
        buf = io.BytesIO()

        if k in keep_alpha:
            im.save(buf, "PNG", optimize=True)
            img["mimeType"] = "image/png"
        else:
            im.convert("RGB").save(buf, "JPEG", quality=92 if role.get(k) == "normal" else 90, optimize=True)
            img["mimeType"] = "image/jpeg"

        img["bufferView"] = add(buf.getvalue())

    for m in doc.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})

        if "metallicRoughnessTexture" not in pbr:
            continue

        mr = np.asarray(fitted[doc["textures"][pbr["metallicRoughnessTexture"]["index"]]["source"]].convert("RGB"), np.float32) / 255
        used = mr[..., 0] > 0.05

        if not used.any():
            used = np.ones(mr.shape[:2], bool)

        rough = float(mr[..., 1][used].mean()) * pbr.get("roughnessFactor", 1.0)
        metal = float(mr[..., 2][used].mean()) * pbr.get("metallicFactor", 1.0)
        m.setdefault("extras", {}).update({"sourceRoughness": round(rough, 3), "sourceMetallic": round(metal, 3)})
        print("SURFACE", m.get("name"), "rough", round(rough, 3), "metal", round(metal, 3))

    doc["bufferViews"] = new_views
    write_glb(dst, doc, bytes(out))
    etc_maps(dst, doc, fitted)
    print("PACK", dst, Path(dst).stat().st_size, "images", [f"{im.size[0]}x{im.size[1]}" for im in fitted])


def etc_maps(dst, doc, fitted):
    stem = str(dst)[:-4]

    for j, m in enumerate(doc.get("materials", []), 1):
        pbr = m.get("pbrMetallicRoughness", {})

        if "baseColorTexture" in pbr:
            etc_write(fitted[doc["textures"][pbr["baseColorTexture"]["index"]]["source"]], f"{stem}.m{j}.etc")

        if "normalTexture" in m:
            etc_write(fitted[doc["textures"][m["normalTexture"]["index"]]["source"]], f"{stem}.m{j}n.etc")

        if "metallicRoughnessTexture" in pbr:
            etc_write(fitted[doc["textures"][pbr["metallicRoughnessTexture"]["index"]]["source"]], f"{stem}.m{j}r.etc")


def etc_only(path):
    doc, blob = read_glb(path)
    images = []

    for img in doc.get("images", []):
        v = doc["bufferViews"][img["bufferView"]]
        start = v.get("byteOffset", 0)
        images.append(Image.open(io.BytesIO(blob[start : start + v["byteLength"]])))

    etc_maps(path, doc, images)
    print("ETC", path)


if __name__ == "__main__":
    if sys.argv[1] == "--etc":
        for p in sys.argv[2:]:
            etc_only(p)
    else:
        pack(sys.argv[1], sys.argv[2])
