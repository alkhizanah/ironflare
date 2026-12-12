import io
import json
import os
import struct
import sys

sys.path.insert(0, os.environ.get("PYLIB", os.path.expanduser("~/.cache/battle/pylib")))

import etcpak
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CHARACTERS = []

MASK_SIZE = 512

UNIFORM = ("body_low", "hood", "skirt")
HANDS_FEET = ("finger", "palm", "thenar", "thumb", "knuckle", "gtab", "lod2_mitt", "boot", "sole", "gaiter", "gcuff", "shaft")
KEEP = (
    "head", "helmet", "visor", "cup", "hub", "shroud", "rail", "vrail", "light", "chin", "antenna", "glass", "gog", "glens",
    "lens", "nvg", "tube", "batt", "cable", "mandible", "knob", "grip", "slide_end", "radio", "wrap", "scrim", "veil", "mat",
)

ETC_SIZE = int(os.environ.get("CHAR_ETC", "1024"))

BULK = float(os.environ.get("CHAR_BULK", "1"))

GROWTH = {
    "DEF-upper_arm": (1.2, "DEF-forearm"),
    "DEF-forearm": (1.2, "DEF-hand"),
    "DEF-thigh": (1.08, "DEF-shin"),
    "DEF-shin": (1.08, "DEF-foot"),
    "DEF-shoulder": (1.1, None),
    "DEF-spine.003": (1.1, None),
    "DEF-spine.002": (1.07, None),
    "DEF-spine.001": (1.04, None),
}


def read(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    doc = json.loads(b[20 : 20 + n])
    bn = struct.unpack("<I", b[20 + n : 24 + n])[0]

    return doc, b[28 + n : 28 + n + bn]


def view_bytes(doc, blob, index):
    v = doc["bufferViews"][index]
    start = v.get("byteOffset", 0)

    return blob[start : start + v["byteLength"]]


def strip(doc, blob, keep_image):
    doc.pop("animations", None)

    if not keep_image:
        doc.pop("images", None)
        doc.pop("textures", None)
        doc.pop("samplers", None)

        for m in doc.get("materials", []):
            m.get("pbrMetallicRoughness", {}).pop("baseColorTexture", None)

    used_acc = set()

    for m in doc["meshes"]:
        for p in m["primitives"]:
            used_acc.update(p["attributes"].values())

            if "indices" in p:
                used_acc.add(p["indices"])

    for s in doc.get("skins", []):
        if "inverseBindMatrices" in s:
            used_acc.add(s["inverseBindMatrices"])

    acc_map = {}
    accessors = []

    for i, a in enumerate(doc["accessors"]):
        if i in used_acc:
            acc_map[i] = len(accessors)
            accessors.append(a)

    used_views = sorted({a["bufferView"] for a in accessors} | {im["bufferView"] for im in doc.get("images", [])})
    view_map = {}
    views = []
    out = bytearray()

    for old in used_views:
        data = view_bytes(doc, blob, old)

        while len(out) % 4:
            out.append(0)

        v = dict(doc["bufferViews"][old])
        v["byteOffset"] = len(out)
        v["byteLength"] = len(data)
        view_map[old] = len(views)
        views.append(v)
        out += data

    for a in accessors:
        a["bufferView"] = view_map[a["bufferView"]]

    for im in doc.get("images", []):
        im["bufferView"] = view_map[im["bufferView"]]

    for m in doc["meshes"]:
        for p in m["primitives"]:
            p["attributes"] = {k: acc_map[v] for k, v in p["attributes"].items()}

            if "indices" in p:
                p["indices"] = acc_map[p["indices"]]

    for s in doc.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = acc_map[s["inverseBindMatrices"]]

    while len(out) % 4:
        out.append(0)

    doc["accessors"] = accessors
    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(out)}]

    return doc, bytes(out)


def write(path, doc, blob):
    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 12 + 8 + len(js) + 8 + len(blob)
    data = struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob

    open(path, "wb").write(data)


def etc(im, path, size):
    im = im.convert("RGBA").resize((size, size), Image.LANCZOS)
    chain = [im]

    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        chain.append(chain[-1].resize((max(4, w // 2), max(4, h // 2)), Image.LANCZOS))

    out = bytearray(b"DFE2")
    out += struct.pack("<HHBB", size, size, len(chain), 0)

    for level in chain:
        w, h = level.size
        data = etcpak.compress_etc2_rgb(level.tobytes(), w, h)
        out += struct.pack("<I", len(data)) + data

    open(path, "wb").write(out)


def part(name):
    if name in UNIFORM:
        return 0

    if name in ("gstrapL", "gstrapR") or name.startswith(HANDS_FEET):
        return 2

    if name == "gstrap" or name.endswith("_mag") or name.startswith(KEEP):
        return None

    return 1


def mask(work, base, path):
    faces = json.load(open(os.path.join(work, "parts.json")))
    big = MASK_SIZE * 4
    layers = [Image.new("L", (big, big), 0) for _ in range(3)]
    pens = [ImageDraw.Draw(m) for m in layers]

    for name, loop in faces:
        k = part(name)

        if k is None:
            continue

        pens[k].polygon([(u * big, (1 - v) * big) for u, v in loop], fill=255)

    grown = [m.filter(ImageFilter.MaxFilter(9)).resize((MASK_SIZE, MASK_SIZE), Image.BOX) for m in layers]
    out = Image.merge("RGB", grown)
    out.save(path + ".png", optimize=True)
    etc(out, path + ".etc", MASK_SIZE)

    rgb = base.convert("RGB").resize((MASK_SIZE, MASK_SIZE), Image.BOX)
    lum = [0.3 * r + 0.59 * g + 0.11 * b for r, g, b in zip(*[iter(rgb.tobytes())] * 3)]
    means = []

    for m in grown:
        w = [p / 255 for p in m.tobytes()]
        total = sum(w)
        means.append(sum(a * b for a, b in zip(lum, w)) / total / 255 if total > 0 else 0.5)

    return means


def accessor(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    kind = {5121: np.uint8, 5123: np.uint16, 5126: np.float32}[a["componentType"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    count = a["count"] * width
    stride = v.get("byteStride", 0)

    if stride and stride != width * np.dtype(kind).itemsize:
        raise ValueError("interleaved accessor")

    return np.frombuffer(blob, kind, count, start).reshape(a["count"], width).copy(), start


def bulk(doc, blob):
    if BULK == 0:
        return blob

    skin = doc["skins"][0]
    joints = skin["joints"]
    names = [doc["nodes"][k]["name"] for k in joints]
    ibm, _ = accessor(doc, blob, skin["inverseBindMatrices"])
    heads = np.array([np.linalg.inv(m.reshape(4, 4).T)[:3, 3] for m in ibm])
    index = {n: i for i, n in enumerate(names)}
    axes = []

    for n in names:
        side = n[-2:] if n.endswith((".L", ".R")) else ""
        stem = n[: -len(side)] if side else n
        rule = GROWTH.get(stem)

        if rule is None:
            axes.append(None)
            continue

        grow, child = rule

        if stem in ("DEF-shoulder", "DEF-spine.003", "DEF-spine.002", "DEF-spine.001"):
            a, b = heads[index["DEF-spine.001"]], heads[index["DEF-neck"]]
        else:
            a, b = heads[index[n]], heads[index[child + side]]

        axis = (b - a) / np.linalg.norm(b - a)
        axes.append((1 + (grow - 1) * BULK, a, axis))

    out = bytearray(blob)

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            pos, start = accessor(doc, blob, attrs["POSITION"])
            ids, _ = accessor(doc, blob, attrs["JOINTS_0"])
            weights, _ = accessor(doc, blob, attrs["WEIGHTS_0"])
            weights = weights.astype(np.float64)

            if weights.max() > 1.5:
                weights /= 255 if weights.max() <= 255 else 65535

            moved = np.zeros_like(pos, dtype=np.float64)

            for k in range(4):
                for j, rule in enumerate(axes):
                    if rule is None:
                        continue

                    sel = ids[:, k] == j

                    if not sel.any():
                        continue

                    grow, a, axis = rule
                    rel = pos[sel] - a
                    radial = rel - np.outer(rel @ axis, axis)
                    moved[sel] += radial * (grow - 1) * weights[sel, k][:, None]

            new = (pos + moved).astype(np.float32)
            out[start : start + new.nbytes] = new.tobytes()
            acc = doc["accessors"][attrs["POSITION"]]
            acc["min"] = new.min(axis=0).tolist()
            acc["max"] = new.max(axis=0).tolist()

    return bytes(out)


def pack(src, dst, name, source, work):
    doc, blob = read(os.path.join(src, f"{source}.glb"))
    image = Image.open(io.BytesIO(view_bytes(doc, blob, doc["images"][0]["bufferView"])))
    doc, blob = strip(doc, blob, True)
    write(os.path.join(dst, f"{name}.glb"), doc, bulk(doc, blob))

    for k in (1, 2):
        d, b = read(os.path.join(src, f"{source}_lod{k}.glb"))
        d, b = strip(d, b, False)
        write(os.path.join(dst, f"{name}.lod{k}.glb"), d, bulk(d, b))

    etc(image, os.path.join(dst, f"{name}.m1.etc"), ETC_SIZE)

    means = mask(os.path.join(src, work), image, os.path.join(dst, f"{name}.mask"))
    open(os.path.join(dst, f"{name}.parts"), "wb").write(struct.pack("<3f", *means))


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.cache/df-patches/realchar")
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "src", "client", "assets", "characters")
    only = sys.argv[3:]

    for name, source, work in CHARACTERS:
        if only and name not in only:
            continue

        pack(src, dst, name, source, work)
        print(name)


main()
