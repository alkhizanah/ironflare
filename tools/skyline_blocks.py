"""Bake Neon City's tower modules for Skyline's existing one-texture batch."""
from pathlib import Path
import json
import struct

import numpy as np

CLIENT = Path(__file__).resolve().parents[1] / "src/client"
MODULES = ["stack_ink", "stack_ox", "stack_plum", "sky_a", "sky_b", "sky_c", "sky_g"]


def load(name):
    data = (CLIENT / "assets/props/neon" / (name + ".far.glb")).read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+size])
    arrays = []
    for a in doc["accessors"]:
        buf = doc["bufferViews"][a["bufferView"]]
        kind = {5126: "<f4", 5121: "u1", 5123: "<u2"}[a["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        assert "byteStride" not in buf
        offset = size + 28 + buf.get("byteOffset", 0) + a.get("byteOffset", 0)
        arrays.append(np.frombuffer(data, kind, a["count"] * width, offset).reshape(-1, width))
    return arrays


def bake(name):
    points, normals, uv, colors, indices = load(name)
    # Leave the trim, window recesses and illuminated signs in 3D. Drop
    # hidden caps and sub-pixel equipment before uploading to the race batch.
    faces = indices.reshape(-1, 6)
    assert np.array_equal(faces[:, [0, 2]], faces[:, [3, 4]])
    radius = np.abs(points).max(axis=0)
    baked = bytearray()
    for face in faces:
        i = face[0]
        pts = points[face[[0, 1, 2, 5]]]
        glass = uv[i, 0] >= 0
        sign = uv[i, 0] < -2
        area = np.linalg.norm(np.cross(pts[1]-pts[0], pts[2]-pts[0]))
        if normals[i, 1] < -0.5 or (normals[i, 1] > 0.5 and area < 36):
            continue
        if not glass and area < (0.6 if sign else 26):
            continue
        if glass:
            # Place the bottom edge first for the facade's vertical UV axis.
            j = np.argmin(pts[:, 1] + np.roll(pts[:, 1], -1))
            pts = np.roll(pts, -j, axis=0)
        rgb = colors[i, :3]
        kind = 221 if sign else 167 if glass else 0
        baked.extend(bytes([*rgb, kind]))
        baked.extend(np.rint(pts / radius * 32767).astype("<i2").tobytes())
    count = len(baked) // 28
    assert 0 < count <= 56
    print(name, count * 2, "triangles")
    return bytes([count]) + baked


if __name__ == "__main__":
    (CLIENT / "skyline_blocks.bin").write_bytes(b"".join(map(bake, MODULES)))
