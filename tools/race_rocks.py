import json
import struct
import sys
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parent.parent
props = root / "src/client/assets/props"
out = root / "src/shared/race_rocks.bin"

rocks = [
    "frontier_ph/slab",
    "frontier_ph/shelf",
    "frontier_ph/escarpment.lod1",
    "frontier_ph/spire",
    "frontier_study/strata",
    "frontier_study/ledge",
    "frontier_study/boulder_01",
    "frontier_study/fallen_block",
    "frontier_bend/bend_cliff",
    "frontier_sections/cut",
]
longest = 48
levels = 24


def triangles(path):
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + size])
    blob = data[20 + size + 8 :]
    kinds = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    width = {"SCALAR": 1, "VEC3": 3}

    def read(index):
        a = doc["accessors"][index]
        view = doc["bufferViews"][a["bufferView"]]
        kind = np.dtype(kinds[a["componentType"]])
        n = width[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", kind.itemsize * n)
        raw = np.frombuffer(blob, np.uint8, count=stride * (a["count"] - 1) + kind.itemsize * n, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], kind.itemsize * n), (stride, 1))

        return np.frombuffer(rows.copy().tobytes(), kind).reshape(a["count"], n)

    faces = []

    for m in doc["meshes"]:
        for p in m["primitives"]:
            spots = read(p["attributes"]["POSITION"]).astype(np.float64)
            order = read(p["indices"]).reshape(-1) if "indices" in p else np.arange(len(spots))
            faces.append(spots[order].reshape(-1, 3, 3))

    return np.concatenate(faces)


def columns(faces):
    lo = faces.min((0, 1))
    hi = faces.max((0, 1))
    cell = max(hi[0] - lo[0], hi[2] - lo[2]) / longest
    nx = int(np.ceil((hi[0] - lo[0]) / cell))
    nz = int(np.ceil((hi[2] - lo[2]) / cell))
    hits = [[[] for _ in range(nx)] for _ in range(nz)]
    offsets = (0.17, 0.5, 0.83)

    for a, b, c in faces:
        det = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])

        if abs(det) < 1e-9:
            continue

        up = det < 0
        x0 = max(0, int((min(a[0], b[0], c[0]) - lo[0]) / cell))
        x1 = min(nx - 1, int((max(a[0], b[0], c[0]) - lo[0]) / cell))
        z0 = max(0, int((min(a[2], b[2], c[2]) - lo[2]) / cell))
        z1 = min(nz - 1, int((max(a[2], b[2], c[2]) - lo[2]) / cell))

        for iz in range(z0, z1 + 1):
            for ix in range(x0, x1 + 1):
                for k, oz in enumerate(offsets):
                    for j, ox in enumerate(offsets):
                        x = lo[0] + (ix + ox) * cell
                        z = lo[2] + (iz + oz) * cell
                        u = ((x - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (z - a[2])) / det
                        v = ((b[0] - a[0]) * (z - a[2]) - (x - a[0]) * (b[2] - a[2])) / det

                        if u < 0 or v < 0 or u + v > 1:
                            continue

                        hits[iz][ix].append((k * 3 + j, a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1]), up))

    step = (hi[1] - lo[1]) / 254
    top = np.zeros((nz, nx), np.uint8)
    low = np.zeros((nz, nx), np.uint8)

    for iz in range(nz):
        for ix in range(nx):
            tops = []
            lows = []

            for k in range(9):
                ray = sorted((y, up) for j, y, up in hits[iz][ix] if j == k)

                if not ray:
                    continue

                tops.append(ray[-1][0])
                lows.append(lo[1] if ray[0][1] else ray[0][0])

            if len(tops) < 3:
                continue

            top[iz, ix] = 1 + round((float(np.median(tops)) - lo[1]) / step)
            low[iz, ix] = round((float(np.median(lows)) - lo[1]) / step)

    return lo, cell, step, top, low


def packed(grid):
    flat = np.diff(grid.reshape(-1).astype(int), prepend=0)
    nibbles = []
    at = 0

    while at < len(flat):
        run = 0

        while at + run < len(flat) and flat[at + run] == 0 and run < 258:
            run += 1

        if run >= 18:
            nibbles += [15, (run - 3) >> 4, (run - 3) & 15]
            at += run
        elif run >= 3:
            nibbles += [14, run - 3]
            at += run
        elif abs(flat[at]) <= 6:
            nibbles.append(int(flat[at]) + 6)
            at += 1
        else:
            raw = int(flat[at]) + 32
            nibbles += [13, raw >> 4, raw & 15]
            at += 1

    return nibbles


blob = bytearray()
stream = []
total = 0

for name in rocks:
    lo, cell, step, top, low = columns(triangles(props / f"{name}.glb"))
    nz, nx = top.shape
    coarse = step * 254 / (levels - 1)
    tops = np.where(top > 0, 1 + np.round((top.astype(float) - 1) / 254 * (levels - 1)), 0).astype(int)
    lows = np.where((low * step > 0.8) & (top > 0), np.floor(low / 254 * (levels - 1)), 0).astype(int)
    blob += struct.pack("<fffffBB", lo[0], lo[1], lo[2], cell, coarse, nx, nz)
    stream += packed(tops) + packed(lows)
    total += nx * nz * 2
    print(f"{name:34} {nx}x{nz} cell {cell:.2f} step {coarse:.2f} filled {(top > 0).mean():.2f}")

if len(stream) % 2:
    stream.append(0)

blob += bytes(a << 4 | b for a, b in zip(stream[::2], stream[1::2]))
out.write_bytes(blob)
print(out, len(blob), "bytes, unpacked", total, file=sys.stderr)
