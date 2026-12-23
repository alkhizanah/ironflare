import hashlib
import importlib.util
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
GUNS = ROOT / "src/client/assets/guns"
MANIFEST = ROOT / "tools/etcgen.json"


def read(path):
    data = path.read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20 : 20 + n]), data[28 + n :]


def write(path, doc, blob):
    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 28 + len(js) + len(blob)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def scaled(raw, rough, metal):
    a = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), np.float32).copy()
    a[..., 1] *= rough
    a[..., 2] *= metal
    out = io.BytesIO()
    Image.fromarray(np.uint8(a + 0.5)).save(out, "JPEG", quality=90, subsampling=0, optimize=True)
    return out.getvalue()


def apply(path):
    doc, blob = read(path)
    edits = {}

    for m in doc["materials"]:
        pbr = m.get("pbrMetallicRoughness", {})
        ref = pbr.get("metallicRoughnessTexture")
        rough, metal = pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1)

        if not ref or (rough == 1 and metal == 1):
            continue

        edits[doc["textures"][ref["index"]]["source"]] = (rough, metal)
        pbr.pop("roughnessFactor", None)
        pbr.pop("metallicFactor", None)

    if not edits:
        return []

    views = doc["bufferViews"]
    owner = {im["bufferView"]: k for k, im in enumerate(doc["images"])}
    packed = b""

    for i, v in enumerate(views):
        raw = blob[v.get("byteOffset", 0) :][: v["byteLength"]]

        if owner.get(i) in edits:
            raw = scaled(raw, *edits[owner[i]])

        packed += b"\0" * (-len(packed) % 4)
        v["byteOffset"], v["byteLength"] = len(packed), len(raw)
        packed += raw

    write(path, doc, packed + b"\0" * (-len(packed) % 4))
    return sorted(edits)


def tool():
    sys.path.insert(0, str(ROOT / "tools"))
    import assetdeps

    assetdeps.ensure()
    spec = importlib.util.spec_from_file_location("etcgen", ROOT / "tools/etcgen.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def rows():
    for line in MANIFEST.read_text().split("\n"):
        row = line.strip().rstrip(",")

        if row.startswith('{"p"'):
            yield row, json.loads(row)


def record(before):
    etcgen = tool()
    fresh = {}

    for row, entry in rows():
        if before.get(entry["src"][0]) != entry["s"]:
            continue

        entry["s"] = etcgen.sha((GUNS.parent / entry["src"][0]).read_bytes())
        entry["o"] = etcgen.sha(etcgen.encode(entry, str(GUNS.parent)))
        fresh[row] = json.dumps(entry, separators=(",", ":"))

    text = MANIFEST.read_text()

    for old, new in fresh.items():
        text = text.replace(old, new)

    MANIFEST.write_text(text)
    print(len(fresh), "recipes")


if __name__ == "__main__":
    before = {}

    for name in sys.argv[1:]:
        path = GUNS / f"{name}.glb"
        old = hashlib.sha256(path.read_bytes()).hexdigest()
        done = apply(path)
        print(name, done)

        if done:
            before[f"guns/{name}.glb"] = old

    record(before)
