"""Move the scanned roadside cuttings onto the shared sandstone sheet.

    python3 rewrap.py <frontier_sections dir> <output dir>

The scans spread one 512 pixel photo over 15 to 23 metres. This keeps every
triangle, moves the photo's broad colour into the vertices and projects the
sheet at an even density. The matching .ao sidecars follow the new vertices.
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
METRES = 6.0
SHEET = 0.80
FLOOR = 0.78


def read(path):
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]

    return json.loads(data[20 : 20 + size]), data[28 + size :]


def values(doc, blob, index):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    width = WIDTH[accessor["type"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)

    if view.get("byteStride"):
        raise SystemExit("expected packed attributes")

    return np.frombuffer(blob, TYPES[accessor["componentType"]], accessor["count"] * width, start).reshape(-1, width)


def photo(doc, blob):
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view.get("byteOffset", 0)
    image = Image.open(io.BytesIO(blob[start : start + view["byteLength"]])).convert("RGB")

    return np.asarray(image.resize((32, 32), Image.Resampling.BOX), np.float64) / 255


def sample(image, uv):
    side = image.shape[0]
    at = uv * side - 0.5
    low = np.floor(at).astype(int)
    f = at - low
    pick = lambda dx, dy: image[(low[:, 1] + dy) % side, (low[:, 0] + dx) % side]
    top = pick(0, 0) * (1 - f[:, :1]) + pick(1, 0) * f[:, :1]
    bottom = pick(0, 1) * (1 - f[:, :1]) + pick(1, 1) * f[:, :1]

    return top * (1 - f[:, 1:]) + bottom * f[:, 1:]


def wrap(position, faces):
    corner = position[faces].astype(np.float64)
    flat = np.cross(corner[:, 1] - corner[:, 0], corner[:, 2] - corner[:, 0])
    flat = np.abs(flat / np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-12))
    side = np.where(flat[:, 0] > flat[:, 2] * 1.35, 0, 2)
    axis = np.where(flat[:, 1] > FLOOR, 1, side)
    x, y, z = corner[..., 0], corner[..., 1], corner[..., 2]
    u = np.where(axis[:, None] == 0, z, x)
    v = np.where(axis[:, None] == 1, z, -y)

    return axis, np.stack([u, v], -1) / METRES


def write(path, doc, position, normal, uv, colour, faces):
    chunks = [position.astype(np.float32), normal.astype(np.float32), uv.astype(np.float32), colour.astype(np.uint8), faces.astype(np.uint16).reshape(-1)]
    views, blob = [], b""

    for k, chunk in enumerate(chunks):
        blob += b"\0" * (-len(blob) % 4)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": chunk.nbytes, "target": 34963 if k == 4 else 34962})
        blob += chunk.tobytes()

    blob += b"\0" * (-len(blob) % 4)
    count = len(position)
    material = {"name": "sandstone", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.92}}
    out = {
        "asset": doc["asset"],
        "scene": 0,
        "scenes": doc["scenes"],
        "nodes": doc["nodes"],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "materials": [material],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": position.min(0).tolist(), "max": position.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5121, "normalized": True, "count": count, "type": "VEC4"},
            {"bufferView": 4, "componentType": 5123, "count": faces.size, "type": "SCALAR"},
        ],
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    text = json.dumps(out, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob))
    path.write_bytes(head + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def convert(source, target, image):
    doc, blob = read(source)
    primitive = doc["meshes"][0]["primitives"][0]
    names = primitive["attributes"]
    position, normal, old_uv, colour = (values(doc, blob, names[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0"))
    faces = values(doc, blob, primitive["indices"]).reshape(-1, 3).astype(np.int64)
    axis, uv = wrap(position, faces)
    corners = np.stack([faces.reshape(-1), np.repeat(axis, 3)], 1)
    keys, first, order = np.unique(corners, axis=0, return_index=True, return_inverse=True)
    origin = keys[:, 0]
    paint = colour.astype(np.float64)
    paint[:, :3] = np.clip(paint[:, :3] * sample(image, old_uv.astype(np.float64)) / SHEET, 0, 255)
    write(target, doc, position[origin], normal[origin], uv.reshape(-1, 2)[first], np.round(paint[origin]), order.reshape(-1, 3))
    baked = source.with_suffix(".ao")

    if baked.exists():
        data = np.frombuffer(baked.read_bytes(), np.uint8)

        if len(data) != len(position) + 1:
            raise SystemExit(f"{baked.name}: vertex count does not match")

        target.with_suffix(".ao").write_bytes(data[:1].tobytes() + data[1:][origin].tobytes())

    print(f"{source.name}: {len(faces)} tris, {len(position)} to {len(origin)} vertices, {source.stat().st_size} to {target.stat().st_size} bytes, colour {paint[:, :3].mean(0).round()}")


def main():
    root, out = Path(sys.argv[1]), Path(sys.argv[2])

    for name in ("cut", "buttress"):
        image = photo(*read(root / f"{name}.glb"))

        for level in ("", ".lod1", ".lod2"):
            convert(root / f"{name}{level}.glb", out / f"{name}{level}.glb", image)


if __name__ == "__main__":
    main()
