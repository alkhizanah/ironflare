import json
import shutil
import struct
import sys
from pathlib import Path

FLOOR = 600


def read(path):
    data = path.read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + size]), data[28 + size:]


def write(path, doc, blob):
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    blob += bytes(-len(blob) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(blob), len(meta), b"JSON") +
                     meta + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def faces(doc):
    total = 0
    for mesh in doc["meshes"]:
        for part in mesh["primitives"]:
            index = part["indices"] if "indices" in part else part["attributes"]["POSITION"]
            total += doc["accessors"][index]["count"] // 3
    return total


def layout(doc):
    return (doc["nodes"], [m.get("name") for m in doc.get("materials", [])],
            [p.get("material") for m in doc["meshes"] for p in m["primitives"]])


def allowed(stem):
    plain = Path(f"{stem}.glb")
    return max(faces(read(plain)[0]) * 2, FLOOR) if plain.is_file() else None


def steps_down(stem):
    words = Path(f"{stem}.hd.lods")
    text = words.read_text() if words.is_file() else ""
    return "foliage" not in text or "lean" in text


def lighter(stem):
    limit = allowed(stem)
    full, pixels = read(Path(f"{stem}.hd.glb"))
    if limit is None or not steps_down(stem) or faces(full) <= limit:
        return None
    step = Path(f"{stem}.hd.lod1.glb")
    if not step.is_file():
        return None
    doc, blob = read(step)
    if faces(doc) > limit or layout(doc) != layout(full) or doc.get("images"):
        return None
    for image in full.get("images", []):
        view = full["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        blob += bytes(-len(blob) % 4)
        image["bufferView"] = len(doc["bufferViews"])
        doc["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": view["byteLength"]})
        blob += pixels[start:start + view["byteLength"]]
    for key in ("images", "textures", "samplers", "materials"):
        if key in full:
            doc[key] = full[key]
    blob += bytes(-len(blob) % 4)
    doc["buffers"][0]["byteLength"] = len(blob)
    return doc, blob


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for model in sorted((root / "props").rglob("*.hd.glb")):
        stem = str(model)[:-len(".hd.glb")]
        shade = Path(f"{stem}.hd.lod1.ao")
        if Path(f"{stem}.hd.ao").is_file() != shade.is_file():
            continue
        made = lighter(stem)
        if made is None:
            continue
        target = out / model.relative_to(root)
        write(target, *made)
        if shade.is_file():
            shutil.copyfile(shade, target.with_suffix(".ao"))


if __name__ == "__main__":
    main()
