import json
import os
import struct
import sys

BARE = ("pods", "turret", "radar")


def strip(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + n])
    blob = data[28 + n :]
    gone = {i["bufferView"] for i in doc.pop("images", [])}
    doc.pop("textures", None)
    doc.pop("samplers", None)

    for m in doc["materials"]:
        m["pbrMetallicRoughness"].pop("baseColorTexture", None)

    keep = [i for i in range(len(doc["bufferViews"])) if i not in gone]
    out = b""
    views = []

    for i in keep:
        v = doc["bufferViews"][i]
        start = v.get("byteOffset", 0)
        views.append(dict(v, byteOffset=len(out)))
        out += blob[start : start + v["byteLength"]]
        out += b"\0" * (-len(out) % 4)

    for a in doc["accessors"]:
        a["bufferView"] = keep.index(a["bufferView"])

    doc["bufferViews"], doc["buffers"] = views, [{"byteLength": len(out)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(out)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(out), 0x004E4942) + out)


for part in BARE:
    strip(os.path.join(sys.argv[1], f"{part}.glb"))
