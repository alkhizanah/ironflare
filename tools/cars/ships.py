import io
import json
import os
import struct
import sys

from PIL import Image


def read(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]

    return json.loads(data[20 : 20 + n]), data[28 + n :]


def write(path, doc, blob):
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    blob += b"\0" * (-len(blob) % 4)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def trim(path, painted):
    doc, blob = read(path)
    images = doc.pop("images", [])
    textures = doc.pop("textures", [])
    held = None

    for m in doc["materials"]:
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            m.pop(k, None)

        pbr = m["pbrMetallicRoughness"]
        pbr.pop("metallicRoughnessTexture", None)

        if painted and "baseColorTexture" in pbr:
            held = textures[pbr["baseColorTexture"]["index"]]["source"]
            pbr["baseColorTexture"] = {"index": 0}
        else:
            pbr.pop("baseColorTexture", None)

    if held is None:
        doc.pop("samplers", None)
    else:
        doc["images"] = [images[held]]
        doc["textures"] = [{"source": 0}]
        doc.pop("samplers", None)

    gone = {i["bufferView"] for k, i in enumerate(images) if k != held}
    keep = [i for i in range(len(doc["bufferViews"])) if i not in gone]
    out = b""
    views = []

    for i in keep:
        v = doc["bufferViews"][i]
        at = v.get("byteOffset", 0)
        data = blob[at : at + v["byteLength"]]

        for m in doc.get("images", []):
            if m["bufferView"] == i and m["mimeType"] == "image/png" and len(data) > 2000000:
                flat = io.BytesIO()
                Image.open(io.BytesIO(data)).convert("RGB").save(flat, "JPEG", quality=93, subsampling=0)
                data = flat.getvalue()
                m["mimeType"] = "image/jpeg"

        views.append(dict(v, byteOffset=len(out), byteLength=len(data)))
        out += data
        out += b"\0" * (-len(out) % 4)

    for a in doc["accessors"]:
        a["bufferView"] = keep.index(a["bufferView"])

    for i in doc.get("images", []):
        i["bufferView"] = keep.index(i["bufferView"])

    doc["bufferViews"], doc["buffers"] = views, [{"byteLength": len(out)}]
    write(path, doc, out)


root = sys.argv[1]
whole = {"ship_patrol": ("body", "gun"), "ship_frigate": ("body", "gun", "barrel", "radar")}

for kind, names in whole.items():
    home = os.path.join(root, kind)

    for part in names:
        for lod in ("", ".lod1", ".lod2"):
            trim(os.path.join(home, part + lod + ".glb"), part == "body" and not lod)

    for name in os.listdir(home):
        if name.startswith("spare"):
            os.remove(os.path.join(home, name))
