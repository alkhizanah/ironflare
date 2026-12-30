"""Assemble the detailed Ironflare car parts into a portable, metre-scale GLB."""

import argparse
import json
import re
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CARS = ROOT / "src/client/assets/cars"
NAMES = ("veloce", "longtail", "biomanta")


def specification(folder):
    fleet = (ROOT / "src/client/fleet.zig").read_text()
    vehicle = (ROOT / "src/shared/vehicle.zig").read_text()
    index = int(re.search(r'\.kind = (\d+), \.dir = "' + re.escape(folder) + '"', fleet)[1])
    specs = vehicle.split("pub const specs = ", 1)[1].split("\n};", 1)[0]
    name = re.findall(r'\.name = "([^"]+)"', specs)[index]
    axles = vehicle.split("pub const axles = ", 1)[1].split("\n};", 1)[0]
    row = [line for line in axles.splitlines() if line.strip().startswith(".{")][index]
    points = re.findall(r"\.x = ([-\d.]+), \.y = ([-\d.]+), \.z = ([-\d.]+)", row)
    if len(points) != 2:
        raise ValueError(f"Missing axle coordinates for {name}")
    return name, [list(map(float, point)) for point in points]


def linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def tire_tangents(doc, prim, data):
    def read(index, columns):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        fmt = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]]
        offset = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(data, fmt, count=a["count"] * columns, offset=offset).reshape(-1, columns)

    attributes = prim["attributes"]
    pos = read(attributes["POSITION"], 3).astype(float)
    n = read(attributes["NORMAL"], 3).astype(float)
    uv = read(attributes["TEXCOORD_0"], 2).astype(float)
    i, j, k = read(prim["indices"], 1).reshape(-1, 3).T
    a, b = pos[j] - pos[i], pos[k] - pos[i]
    u, v = (uv[j] - uv[i]).T
    s, t = (uv[k] - uv[i]).T
    determinant = u * t - s * v
    weight = np.sign(determinant)[:, None]
    tangent, bitangent = np.zeros_like(n), np.zeros_like(n)
    for indices in (i, j, k):
        np.add.at(tangent, indices, (a * t[:, None] - b * v[:, None]) * weight)
        np.add.at(bitangent, indices, (b * u[:, None] - a * s[:, None]) * weight)
    tangent -= (tangent * n).sum(axis=1, keepdims=True) * n
    missing = np.linalg.norm(tangent, axis=1) < 1e-8
    tangent[missing] = np.cross(n[missing], np.eye(3)[np.abs(n[missing]).argmin(axis=1)])
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    sign = np.where((np.cross(n, tangent) * bitangent).sum(axis=1) < 0, -1, 1)
    return np.column_stack((tangent, sign)).astype("<f4")


def assemble(folder, output):
    name, axles = specification(folder)
    path = CARS / folder
    doc = dict(
        asset=dict(version="2.0", generator="Ironflare"),
        scene=0,
        scenes=[dict(name=name, nodes=[0])],
        nodes=[dict(name=name, children=[])],
        meshes=[],
        materials=[],
        accessors=[],
        bufferViews=[],
        extensionsUsed=["KHR_materials_clearcoat"],
    )
    binary = bytearray()

    def append(data):
        binary.extend(bytes(-len(binary) % 4))
        start = len(binary)
        binary.extend(data)
        return start

    normal = (path / "body.n2.png").read_bytes()
    doc["bufferViews"].append(dict(buffer=0, byteOffset=append(normal), byteLength=len(normal)))
    doc["images"] = [dict(name="Tire tread", mimeType="image/png", bufferView=0)]
    doc["textures"] = [dict(source=0)]
    _, coat, finish = (path / "body.coat").read_text().split()
    triangles = 0
    for part, label in (("body", "Body"), ("glass", "Glass"), ("wheel", "Front"), ("wheelR", "Rear")):
        raw = (path / (part + ".glb")).read_bytes()
        js = struct.unpack_from("<I", raw, 12)[0]
        src = json.loads(raw[20 : 20 + js])
        if len(src["meshes"]) != 1 or "textures" in src or len(src["buffers"]) != 1:
            raise ValueError(f"Unsupported source layout for {part}")
        start = append(raw[28 + js :])
        mesh = src["meshes"][0]
        mesh["name"] = label
        mat, acc, view = (len(doc[k]) for k in ("materials", "accessors", "bufferViews"))
        for i, m in enumerate(src["materials"]):
            pbr = m["pbrMetallicRoughness"]
            color = pbr["baseColorFactor"]
            color[:3] = [linear(c) for c in color[:3]]
            if "emissiveFactor" in m:
                m["emissiveFactor"] = [linear(c) for c in m["emissiveFactor"]]
            if part == "body" and i == 0:
                m["extensions"] = {
                    "KHR_materials_clearcoat": dict(clearcoatFactor=float(coat), clearcoatRoughnessFactor=float(finish))
                }
            if part.startswith("wheel") and i == 1:
                m["normalTexture"] = dict(index=0)
            m["name"] = label + " · " + m["name"]
        count = 0
        for prim in mesh["primitives"]:
            count += src["accessors"][prim["indices"]]["count"] // 3
            prim["indices"] += acc
            prim["material"] += mat
            prim["attributes"] = {key: idx + acc for key, idx in prim["attributes"].items()}
        for a in src["accessors"]:
            a["bufferView"] += view
        for b in src["bufferViews"]:
            b["byteOffset"] = start + b.get("byteOffset", 0)
        for key in ("materials", "accessors", "bufferViews"):
            doc[key].extend(src[key])
        for prim in mesh["primitives"]:
            if "normalTexture" not in doc["materials"][prim["material"]]:
                continue
            tangents = tire_tangents(doc, prim, binary)
            prim["attributes"]["TANGENT"] = len(doc["accessors"])
            doc["accessors"].append(
                dict(bufferView=len(doc["bufferViews"]), componentType=5126, count=len(tangents), type="VEC4")
            )
            doc["bufferViews"].append(
                dict(buffer=0, byteOffset=append(tangents.tobytes()), byteLength=tangents.nbytes, target=34962)
            )
        nodes = [dict(name=label)]
        if part.startswith("wheel"):
            x, y, z = axles[int(part == "wheelR")]
            nodes = [
                dict(name=f"{label} left", translation=[x, y, z]),
                dict(name=f"{label} right", translation=[-x, y, z], rotation=[0, 1, 0, 0]),
            ]
        for node in nodes:
            node["mesh"] = len(doc["meshes"])
            doc["nodes"][0]["children"].append(len(doc["nodes"]))
            doc["nodes"].append(node)
            triangles += count
        doc["meshes"].append(mesh)
    if not 29000 <= triangles <= 30000:
        raise ValueError(f"Unexpected desktop geometry for {name}: {triangles}")
    binary.extend(bytes(-len(binary) % 4))
    doc["buffers"] = [dict(byteLength=len(binary))]
    meta = json.dumps(doc, separators=(",", ":"), allow_nan=False).encode()
    meta += b" " * (-len(meta) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(binary), len(meta), b"JSON")
    output.write_bytes(header + meta + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
    print(f"{name} · {triangles:,} triangles · {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("car", choices=NAMES)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assemble(args.car, args.output)
