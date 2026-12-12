import io
import json
import struct
import sys
from pathlib import Path

from PIL import Image


def read(path):
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20 : 20 + n])
    rest = b[20 + n :]
    m = struct.unpack("<I", rest[:4])[0]

    return j, rest[8 : 8 + m]


def write(path, j, blob):
    s = json.dumps(j, separators=(",", ":")).encode()
    s += b" " * ((4 - len(s) % 4) % 4)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    total = 12 + 8 + len(s) + 8 + len(blob)
    Path(path).write_bytes(b"glTF" + struct.pack("<II", 2, total) + struct.pack("<I", len(s)) + b"JSON" + s + struct.pack("<I", len(blob)) + b"BIN\0" + blob)


def repack(src, dst, size):
    j, blob = read(src)

    for m in j.get("materials", []):
        pbr = m.get("pbrMetallicRoughness", {})
        pbr.pop("metallicRoughnessTexture", None)
        pbr["metallicFactor"] = 0
        pbr.setdefault("roughnessFactor", 0.85)
        m.pop("emissiveTexture", None)
        m.pop("emissiveFactor", None)
        m.pop("extensions", None)
        m["doubleSided"] = False

        if m.get("alphaMode") == "BLEND":
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = 0.5

    used = set()

    for m in j.get("materials", []):
        for key in ("normalTexture",):
            if key in m:
                used.add(j["textures"][m[key]["index"]]["source"])

        bc = m.get("pbrMetallicRoughness", {}).get("baseColorTexture")

        if bc:
            used.add(j["textures"][bc["index"]]["source"])

    views = j["bufferViews"]
    chunks = []

    for vi, v in enumerate(views):
        data = blob[v.get("byteOffset", 0) : v.get("byteOffset", 0) + v["byteLength"]]
        img = next((ii for ii, im in enumerate(j.get("images", [])) if im.get("bufferView") == vi), None)

        if img is not None:
            if img not in used:
                data = b""
            else:
                im = Image.open(io.BytesIO(data))
                alpha = im.mode in ("RGBA", "LA") and min(im.getchannel("A").getextrema()) < 250
                im = im.convert("RGBA" if alpha else "RGB")

                if im.size[0] > size:
                    im = im.resize((size, size), Image.LANCZOS)

                out = io.BytesIO()

                if alpha:
                    im.save(out, "PNG", optimize=True)
                    j["images"][img]["mimeType"] = "image/png"
                else:
                    im.save(out, "JPEG", quality=90)
                    j["images"][img]["mimeType"] = "image/jpeg"

                data = out.getvalue()

        chunks.append(data)

    new = bytearray()

    for v, data in zip(views, chunks):
        while len(new) % 4:
            new += b"\0"

        v["byteOffset"] = len(new)
        v["byteLength"] = len(data)
        new += data

    j["buffers"][0]["byteLength"] = len(new) + ((4 - len(new) % 4) % 4)
    write(dst, j, bytes(new))


def bounds(path):
    j, blob = read(path)
    lo, hi = [1e9] * 3, [-1e9] * 3

    for mesh in j["meshes"]:
        for p in mesh["primitives"]:
            a = j["accessors"][p["attributes"]["POSITION"]]
            lo = [min(x, y) for x, y in zip(lo, a["min"])]
            hi = [max(x, y) for x, y in zip(hi, a["max"])]

    return lo, hi


if __name__ == "__main__":
    repack(sys.argv[1], sys.argv[2], int(sys.argv[3]))
