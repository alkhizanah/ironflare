import array
import json
import struct
import sys

SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
UV_SCALE = 64.0


def pad(b, fill=b"\0"):
    return b + fill * ((4 - len(b) % 4) % 4)


def pack(path):
    data = open(path, "rb").read()
    n = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + n])
    at = 20 + n
    blen = struct.unpack_from("<I", data, at)[0]
    blob = data[at + 8:at + 8 + blen]
    chunks = []

    for a in doc["accessors"]:
        v = doc["bufferViews"][a["bufferView"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        size = SIZE[a["componentType"]] * WIDTH[a["type"]] * a["count"]
        raw = blob[start:start + size]

        if a["componentType"] == 5123 and a.get("normalized") and a["type"] == "VEC4":
            src = array.array("H")
            src.frombytes(raw)
            raw = bytes(min(255, int(x / 65535.0 * 255.0 + 0.5)) for x in src)
            a["componentType"] = 5121

        if a["componentType"] == 5126 and a["type"] == "VEC2":
            src = array.array("f")
            src.frombytes(raw)
            out16 = array.array("H", (max(0, min(65535, int((x / UV_SCALE + 0.5) * 65535.0 + 0.5))) for x in src))
            raw = out16.tobytes()
            a["componentType"] = 5123
            a["normalized"] = True
            a.pop("min", None)
            a.pop("max", None)

        chunks.append((raw, v.get("target")))

    out = b""
    views = []

    for i, (raw, target) in enumerate(chunks):
        view = {"buffer": 0, "byteOffset": len(out), "byteLength": len(raw)}

        if target:
            view["target"] = target

        views.append(view)
        doc["accessors"][i]["bufferView"] = i
        doc["accessors"][i].pop("byteOffset", None)
        out += pad(raw)

    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(out)}]
    text = pad(json.dumps(doc, separators=(",", ":")).encode(), b" ")
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + out
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        pack(p)
