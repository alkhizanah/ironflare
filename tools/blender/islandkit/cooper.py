import argparse
import json
import math
import struct
from pathlib import Path

TIERS = {
    "hd": (22, 4),
    "hd.lod1": (20, 3),
    "hd.lod2": (18, 3),
    "hd.lod": (12, 0),
    "ph": (24, 4),
    "ph.lod1": (14, 0),
    "ph.lod2": (8, 0),
    "ph.lod": (10, 0),
}
HOOPS = (
    (0.070, 0.122, 0.371, 0.390, 682, 498, 524, True),
    (0.214, 0.266, 0.414, 0.423, 2, 32, 567, False),
    (0.642, 0.694, 0.426, 0.417, 2, 69, 569, False),
    (0.809, 0.861, 0.388, 0.370, 759, 501, 521, True),
)


def cask(sides, bevels, hd):
    positions, normals, coords, colors, faces = [], [], [], [], []
    vertex = {}

    def point(i, y, r):
        angle = math.tau * (i % sides) / sides
        return r * math.cos(angle), y, r * math.sin(angle)

    def put(p, n, u, v, metal=False, tone=255):
        color = (tone, tone, tone, (253 if metal else 250) if hd else 255)
        key = p, n, u, v, color
        if key not in vertex:
            vertex[key] = len(positions)
            positions.append(p)
            normals.append(n)
            coords.append((u / 1024, v / 1024))
            colors.append(color)
        return vertex[key]

    def strip(rows, chart, metal=False):
        for half in (0, 1):
            last = None
            for y, radius, slope, across, tone in rows:
                row = []
                for j in range(sides // 2 + 1):
                    i = half * (sides // 2) + j
                    p = point(i, y, radius)
                    length = math.hypot(*slope)
                    n = point(i, slope[1] / length, slope[0] / length)
                    u, v = chart(half, 2 * j / sides, across)
                    row.append(put(p, n, u, v, metal, tone))
                if last is not None:
                    for a, b, c, d in zip(last, row, row[1:], last[1:]):
                        faces.extend(((a, b, c), (a, c, d)))
                last = row

    def wood(rows):
        strip([(y, r, (1, (y - 0.46) * 0.94), y, 255) for y, r in rows],
              lambda h, t, y: (3 + 633 * t, 577 + 444 * h - 438 * y / 0.914))

    def cap(y, radius, top):
        ring = []
        for i in range(sides):
            p = point(i, y, radius)
            ix = put(p, (0, 1 if top else -1, 0), 821 + p[0] * 456, 354 + p[2] * 445)
            ring.append(ix)
        for j in range(1, sides - 1):
            a, b, c = ring[0], ring[j], ring[j + 1]
            faces.append((a, c, b) if top else (a, b, c))

    cap(0, 0.334, False)
    row = [(0, 0.334)]
    for k, (lo, hi, r0, r1, u, v, span, vertical) in enumerate(HOOPS):
        if k == 2 and sides >= 12:
            row.append((0.465, 0.442))
        beveled = k >= 4 - bevels
        front = r0 + (0 if beveled else 0.009)
        back = r1 + (0 if beveled else 0.009)
        wood(row + [(lo, front)])
        row = [(hi, back)]
        ny = (r0 - r1) / (hi - lo)
        if beveled:
            rows = [(lo, r0, (0.32, -1), -3, 196), (lo + 0.005, r0 + 0.011, (1, ny - 0.14), 1, 255),
                    (hi - 0.005, r1 + 0.011, (1, ny + 0.14), 22, 255), (hi, r1, (0.32, 1), 26, 245)]
        else:
            rows = [(lo, front, (1, ny), 0, 245), (hi, back, (1, ny), 23, 255)]
        def steel(h, t, a):
            if k == 1 and h == 1:
                return 646 + a, 457 + 562 * t
            if vertical:
                return u + h * 38 + a, v + 1 + t * (span - 2)
            return u + 1 + t * (span - 2), v + h * 37 + 23 - a
        strip(rows, steel, True)

    wood(row + [(0.914, 0.348)])
    if sides >= 14:
        lip = [(0.914, 0.348, (0.6, 1), 22, 230), (0.920, 0.341, (0.08, 1), 18, 255),
               (0.920, 0.319, (-0.08, 1), 8, 251), (0.912, 0.313, (-1, 0.6), 3, 215)]
        if sides < 22:
            lip = [lip[0], lip[2]]
        elif sides == 22:
            lip = [lip[0], lip[2], lip[3]]
        strip(lip, lambda h, t, v: (3 + (h + t) * 506, v))
        y, r = lip[-1][:2]
        strip([(y, r, (-1, 0.1), 29, 212), (0.872, 0.307, (-1, 0.1), 44, 162)],
              lambda h, t, v: (574 + 316 * t, v + 15 * h))
    elif sides >= 10:
        strip([(0.914, 0.348, (0, 1), 22, 245), (0.872, 0.307, (-1, 0.2), 3, 162)],
              lambda h, t, v: (3 + (h + t) * 506, v))
    if sides == 8:
        cap(0.914, 0.348, True)
    else:
        cap(0.872, 0.307, True)
    return positions, normals, coords, colors, faces


def rebuild(source, output, tier):
    raw = source.read_bytes()
    stop = 20 + struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:stop])
    blob = raw[stop + 8:]
    arrays = cask(*TIERS[tier], tier.startswith("hd"))
    streams = []
    for rows, fmt in zip(arrays, ("<3f", "<3f", "<2f", "<4B", "<3H")):
        streams.append(b"".join(struct.pack(fmt, *r) for r in rows))
    new_count = len(arrays[-1]) * 3
    if new_count > doc["accessors"][4]["count"]:
        raise ValueError(f"{tier} exceeds the original triangle count")
    for i, a in enumerate(doc["accessors"]):
        a["count"] = new_count if i == 4 else len(arrays[0])
    for k, fun in (("min", min), ("max", max)):
        doc["accessors"][0][k] = [fun(axis) for axis in zip(*arrays[0])]
    result = bytearray()
    for i, view in enumerate(doc["bufferViews"]):
        off, size = view["byteOffset"], view["byteLength"]
        data = streams[i] if i < 5 else blob[off:off + size]
        view.update(byteOffset=len(result), byteLength=len(data))
        result.extend(data)
        result.extend(bytes(-len(result) % 4))
    doc["buffers"][0]["byteLength"] = len(result)
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    output.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(result), len(header), b"JSON")
                       + header + struct.pack("<I4s", len(result), b"BIN\0") + result)
    print(tier, len(arrays[0]), new_count // 3, output.stat().st_size - len(raw))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Refit the harbour cask to the existing atlas. Bake prop AO after packing.")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3] / "src/client/assets/props/islands"
    args.output.mkdir(parents=True, exist_ok=True)
    for name in TIERS:
        file = f"barrel.{name}.glb"
        rebuild(root / file, args.output / file, name)
