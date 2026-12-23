"""Build the bend rocks as stacked sandstone ledges and broken slabs.

    python3 ledgerock.py <output directory>

Every level of detail stays at or below the triangle count of the rock it
replaces and inside the same bounds. The beds follow the lines painted in the
ledge sheet, so each painted undercut sits under a modelled lip.
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strata import ledge_lines

LINES = ledge_lines()
TONE = np.array([0.665, 0.585, 0.53])
CLIFF = {"low": (-10.5, -1.24, -3.70), "high": (9.9, 8.78, 3.70), "tile": 6.6, "blocks": 11, "seed": 5, "lean": 0.40}
SHELF = {"low": (-4.55, -1.21, -2.62), "high": (4.3, 3.28, 2.62), "tile": 4.4, "blocks": 8, "seed": 23, "lean": 0.44}


class Mesh:
    def __init__(self):
        self.points, self.normals, self.coords, self.colours, self.faces = [], [], [], [], []

    def add(self, point, normal, coord, tone):
        self.points.append(point)
        self.normals.append(normal / max(np.linalg.norm(normal), 1e-9))
        self.coords.append(coord)
        self.colours.append(np.clip(TONE * tone, 0, 1))

        return len(self.points) - 1

    def face(self, a, b, c):
        p = [self.points[k] for k in (a, b, c)]
        turn = np.cross(p[1] - p[0], p[2] - p[0])

        if np.linalg.norm(turn) < 1e-6:
            return

        out = sum(self.normals[k] for k in (a, b, c))
        self.faces.append((a, b, c) if turn @ out > 0 else (a, c, b))

    def write(self, path):
        arrays = [np.array(self.points, np.float32), np.array(self.normals, np.float32), np.array(self.coords, np.float32)]
        colour = np.uint8(np.round(np.array(self.colours) * 255))
        arrays.append(np.concatenate([colour, np.full((len(colour), 1), 255, np.uint8)], 1))
        arrays.append(np.array(self.faces, np.uint16).reshape(-1))
        views, blob = [], b""

        for k, a in enumerate(arrays):
            blob += b"\0" * (-len(blob) % 4)
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": 34963 if k == 4 else 34962})
            blob += a.tobytes()

        blob += b"\0" * (-len(blob) % 4)
        count = len(self.points)
        kinds = [(5126, "VEC3"), (5126, "VEC3"), (5126, "VEC2"), (5121, "VEC4"), (5123, "SCALAR")]
        slots = [{"bufferView": k, "componentType": t, "count": count, "type": w} for k, (t, w) in enumerate(kinds)]
        slots[0] |= {"min": arrays[0].min(0).tolist(), "max": arrays[0].max(0).tolist()}
        slots[3]["normalized"] = True
        slots[4]["count"] = arrays[4].size
        doc = {
            "asset": {"version": "2.0", "generator": "ledgerock.py"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": path.stem}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
            "materials": [{"name": "sandstone", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.92}}],
            "accessors": slots,
            "bufferViews": views,
            "buffers": [{"byteLength": len(blob)}],
        }
        text = json.dumps(doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        head = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(blob))
        path.write_bytes(head + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
        print(f"{path.name}: {len(self.faces)} triangles, {count} vertices, {path.stat().st_size} bytes, {arrays[0].min(0).round(2)} {arrays[0].max(0).round(2)}")


class Butte:
    def __init__(self, spec):
        rng = np.random.default_rng(spec["seed"])
        self.low, self.high = np.array(spec["low"]), np.array(spec["high"])
        self.tile, self.lean = spec["tile"], spec["lean"]
        self.half = (self.high - self.low)[[0, 2]] / 2
        self.mid = (self.high + self.low)[[0, 2]] / 2
        n = spec["blocks"]
        cuts = np.sort((np.arange(n) + rng.uniform(-0.32, 0.32, n)) / n)
        self.cuts = cuts * 2 * np.pi
        self.jut = rng.uniform(0.80, 1.0, n)
        self.rise = rng.uniform(0.52, 1.0, n)
        self.rise[rng.choice(n, max(2, n // 3), replace=False)] = 1
        self.drift = rng.uniform(-0.028, 0.028, (n, 64))
        height = self.high[1] - self.low[1]
        lines = np.concatenate([LINES[:-1] + k for k in range(4)]) * self.tile
        self.lines = lines[(lines > 0.30) & (lines < height - 0.22)]
        self.proud = rng.uniform(-1, 1, 64)
        self.shade = rng.uniform(-1, 1, (n, 64))
        self.wave = rng.uniform(0, 2 * np.pi, (64, 3))
        self.terrace = np.cumsum(rng.choice([0, 0.25, 1.0, 2.6], 64, p=[0.35, 0.30, 0.20, 0.15]))

    def layers(self, count):
        height = self.high[1] - self.low[1]
        want = np.linspace(0, height, count + 1)[1:-1]
        keep = sorted({int(np.abs(self.lines - y).argmin()) for y in want})
        edges = np.concatenate([[0], self.lines[keep], [height]])

        return edges

    def block(self, angle):
        return (np.searchsorted(self.cuts, angle % (2 * np.pi), side="right") - 1) % len(self.cuts)

    def reach(self, angle, layer, h):
        c, s = np.cos(angle), np.sin(angle)
        k = 2.5
        base = (abs(c) ** k + abs(s) ** k) ** (-1 / k)
        n = self.block(angle)
        last = max(self.depth - 1, 1)
        step = self.terrace[layer] / max(self.terrace[last], 1e-6)
        size = 1 - self.lean * (0.45 * h**1.2 + 0.55 * step)
        size *= self.jut[n] + self.drift[n, layer]
        size += 0.035 * np.sin(3 * angle + self.wave[layer, 0]) + 0.022 * np.sin(7 * angle + self.wave[layer, 1]) + 0.014 * np.sin(13 * angle + self.wave[layer, 2])
        size += (0.030 if self.proud[layer] > -0.15 else -0.040) * (0.6 + 0.4 * abs(self.proud[layer]))

        if h > self.rise[n]:
            size *= 0.74

        if layer == 0:
            size = max(size, 0.88) * 1.04

        return base * min(size, 1.0)

    def ring(self, angles, layer, h):
        return np.array([[np.cos(a), np.sin(a)] for a in angles]) * np.array([self.reach(a, layer, h) for a in angles])[:, None] * self.half + self.mid

    def angles(self, count):
        hard = np.concatenate([self.cuts - 0.012, self.cuts + 0.012]) if count > 3 * len(self.cuts) else self.cuts
        rest = max(count - len(hard), 0)
        out = list(np.sort(hard % (2 * np.pi)))

        for _ in range(rest):
            points = self.ring(np.array(out), 0, 0)
            gap = np.linalg.norm(np.roll(points, -1, 0) - points, axis=1)
            k = int(gap.argmax())
            a, b = out[k], out[(k + 1) % len(out)] + (2 * np.pi if k == len(out) - 1 else 0)
            out.append((a + b) / 2 % (2 * np.pi))
            out.sort()

        return np.array(out[:count] if len(out) > count else out)

    def build(self, around, count):
        mesh = Mesh()
        edges = self.layers(count)
        self.depth = len(edges) - 1
        angles = self.angles(around)
        n = len(angles)
        height = edges[-1]
        rings = [self.ring(angles, k, (edges[k] + edges[k + 1]) / 2 / height) for k in range(len(edges) - 1)]
        reach = np.full(n, 99.0)

        for k, ring in enumerate(rings):
            away = np.linalg.norm(ring - self.mid, axis=1)
            keep = np.minimum(1, reach * 1.035 / away)
            rings[k] = self.mid + (ring - self.mid) * keep[:, None]
            reach = np.minimum(reach, away * keep) if k else away

        rng = np.random.default_rng(9)
        sag = rng.uniform(-0.035, 0.035, (len(edges), n)) * height * 0.35
        sag[0] = 0
        sag[-1] = -np.abs(sag[-1]) * 3.2
        dip = np.array([(np.cos(a) * 0.020 + np.sin(a) * 0.012) * height for a in angles])
        sag[1:] += dip * np.linspace(0.4, 1, len(edges) - 1)[:, None] - max(dip.max(), 0) * 0.5
        level = [self.low[1] + edges[k] + sag[k] for k in range(len(edges))]
        middle = self.low[1] + height / 2

        for k, ring in enumerate(rings):
            nxt = np.roll(ring, -1, 0)
            side = nxt - ring
            length = np.linalg.norm(side, axis=1)
            facing = np.stack([side[:, 1], -side[:, 0]], 1) / np.maximum(length, 1e-6)[:, None]
            facing *= np.sign((facing * (ring - self.mid)).sum(1).mean())
            before = np.roll(facing, 1, 0)
            soft = (facing * before).sum(1) > 0.80
            run = np.concatenate([[0], np.cumsum(length)])
            wraps = max(1, round(run[-1] / self.tile))
            run = run / run[-1] * wraps
            above = rings[k + 1] if k + 1 < len(rings) else None
            covered = np.zeros(n) if above is None else np.linalg.norm(above - self.mid, axis=1) - np.linalg.norm(ring - self.mid, axis=1)
            lid = np.clip(1.10 - np.maximum(covered, 0) * 1.5, 0.45, 1.10)
            slope = 0.10 if k else 0.34

            for i in range(n):
                j = (i + 1) % n
                tone = 1 + 0.13 * self.shade[self.block(angles[i] + 0.006), k]
                ends = []

                for m, near in ((i, before[i]), (j, facing[j])):
                    push = facing[i] + near if soft[m] else facing[i]
                    push = push / np.linalg.norm(push)
                    at = run[i] if m == i else run[i + 1]
                    x, z = ring[m]
                    lo, hi = level[k][m], level[k + 1][m]
                    joint = facing[m] + before[m]
                    flare = joint / max(np.linalg.norm(joint), 0.6) * (0.10 if k else 0.0) * (hi - lo)
                    ends.append((
                        mesh.add(np.array([x - flare[0], lo, z - flare[1]]), np.array([push[0], slope - 0.22, push[1]]), (at, -(edges[k] / self.tile)), tone * (0.74 if k else 0.86)),
                        mesh.add(np.array([x, hi, z]), np.array([push[0], slope + 0.16, push[1]]), (at, -(edges[k + 1] / self.tile)), tone * lid[m]),
                    ))

                (a, b), (c, d) = ends
                mesh.face(a, c, d)
                mesh.face(a, d, b)

            inner = above if above is not None else None

            if inner is None:
                centre = mesh.add(np.array([self.mid[0], self.low[1] + height, self.mid[1]]), np.array([0, 1.0, 0]), (self.mid[0] / self.tile, 0.31), 1.12)
                rim = [mesh.add(np.array([ring[i][0], level[k + 1][i], ring[i][1]]), np.array([facing[i][0] * 0.25, 1, facing[i][1] * 0.25]), (ring[i][0] / self.tile, 0.31 + (ring[i][1] - self.mid[1]) / self.tile * 0.4), 1.18) for i in range(n)]

                for i in range(n):
                    mesh.face(centre, rim[i], rim[(i + 1) % n])
            else:
                flare = self.flare(inner, level[k + 2] - level[k + 1])
                out, inn = [], []

                for i in range(n):
                    over = covered[i] > 0
                    up = np.array([0, -1.0 if over else 1.0, 0])
                    x, z = ring[i]
                    p, q = inner[i] - flare[i]
                    out.append(mesh.add(np.array([x, level[k + 1][i], z]), up, (x / self.tile, 0.31 + 0.02 * np.sin(i)), 0.62 if over else 1.24))
                    inn.append(mesh.add(np.array([p, level[k + 1][i], q]), up, (p / self.tile, 0.36 + 0.02 * np.sin(i)), 0.44 if over else 0.82))

                for i in range(n):
                    j = (i + 1) % n
                    mesh.face(out[i], out[j], inn[j])
                    mesh.face(out[i], inn[j], inn[i])

        points = np.array(mesh.points)
        points = np.clip(points, self.low, self.high)
        mesh.points = list(points)

        return mesh

    def flare(self, ring, tall):
        side = np.roll(ring, -1, 0) - ring
        facing = np.stack([side[:, 1], -side[:, 0]], 1) / np.maximum(np.linalg.norm(side, axis=1), 1e-6)[:, None]
        facing *= np.sign((facing * (ring - self.mid)).sum(1).mean())
        before = np.roll(facing, 1, 0)
        joint = facing + before

        return joint / np.maximum(np.linalg.norm(joint, axis=1, keepdims=True), 0.6) * 0.10 * tall[:, None]


SLABS = [
    (0.03, 0.10, 0.02, 0.76, 0.52, 0.24, 0.10, -0.12, 0.3),
    (-0.26, 0.36, 0.05, 0.46, 0.40, 0.17, -0.20, 0.10, 1.4),
    (0.44, 0.13, 0.34, 0.33, 0.24, 0.16, 0.16, 0.28, 2.2),
    (0.50, 0.24, -0.30, 0.30, 0.26, 0.12, -0.30, -0.16, 0.8),
    (-0.58, 0.05, 0.40, 0.25, 0.20, 0.15, 0.10, 0.22, 3.0),
    (-0.62, 0.05, -0.40, 0.22, 0.20, 0.12, -0.15, 0.1, 4.0),
    (0.10, 0.03, 0.54, 0.17, 0.11, 0.10, 0.2, 0.0, 5.1),
    (0.74, 0.02, 0.05, 0.12, 0.13, 0.09, 0.0, 0.2, 1.9),
    (-0.18, 0.02, -0.55, 0.20, 0.10, 0.08, 0.1, 0.1, 0.4),
]


def slabs(count, sides, bevel):
    mesh = Mesh()
    rng = np.random.default_rng(31)

    for n, (x, y, z, wide, deep, thick, tip, roll, turn) in enumerate(SLABS):
        spread = np.sort((np.arange(7) + rng.uniform(-0.34, 0.34, 7)) / 7 * 2 * np.pi)
        reach = rng.uniform(0.76, 1.0, 7)
        tone = 1 + rng.uniform(-0.12, 0.16)
        v = rng.uniform(0, 1)

        if n >= count:
            continue

        pick = np.round(np.linspace(0, 7, sides, endpoint=False)).astype(int)
        ring = np.stack([np.cos(spread[pick]) * reach[pick] * wide, np.sin(spread[pick]) * reach[pick] * deep], 1)
        c, s = np.cos(turn), np.sin(turn)
        ring = ring if n == 0 else ring @ np.array([[c, s], [-s, c]])
        lay = lambda p: np.array([p[0] + x, y + p[1] + p[0] * roll + p[2] * tip, p[2] + z])
        up = np.array([-roll, 1, -tip])
        tops = [mesh.add(lay((a * (0.90 if bevel else 1), thick / 2, b * (0.90 if bevel else 1))), up, (a / 2.1, v + b / 2.1 * 0.35), tone * 1.22) for a, b in ring]
        heart = mesh.add(lay((0, thick / 2 + 0.015, 0)), up, (0, v), tone * 1.12) if bevel else tops[0]

        for i in range(sides):
            j = (i + 1) % sides

            if bevel or 0 < i < sides - 1:
                mesh.face(heart, tops[i], tops[j])

            a, b = ring[i], ring[j]
            out = np.array([b[1] - a[1], 0, a[0] - b[0]])
            out = out * np.sign(out[0] * (a[0] + b[0]) + out[2] * (a[1] + b[1])) / max(np.linalg.norm(out), 1e-6)
            span = np.linalg.norm(b - a) / 2.1
            lip = thick / 2 - (0.05 if bevel else 0)
            hi = [mesh.add(lay((p[0], lip, p[1])), out + [0, 0.15, 0], (u, 0.52), tone * 0.98) for p, u in ((a, i * 0.31), (b, i * 0.31 + span))]
            lo = [mesh.add(lay((p[0] * 0.93, -thick / 2, p[1] * 0.93)), out - [0, 0.2, 0], (u, 0.52 + thick / 2.1), tone * 0.60) for p, u in ((a, i * 0.31), (b, i * 0.31 + span))]
            mesh.face(hi[0], hi[1], lo[1])
            mesh.face(hi[0], lo[1], lo[0])

            if bevel:
                edge = out + np.array([0, 1.0, 0])
                rim = [mesh.add(lay((p[0] * 0.90, thick / 2, p[1] * 0.90)), edge, (u, 0.50), tone * 1.34) for p, u in ((a, i * 0.31), (b, i * 0.31 + span))]
                low = [mesh.add(lay((p[0], lip, p[1])), edge, (u, 0.52), tone * 1.20) for p, u in ((a, i * 0.31), (b, i * 0.31 + span))]
                mesh.face(rim[0], rim[1], low[1])
                mesh.face(rim[0], low[1], low[0])

    points = np.array(mesh.points)
    mesh.points = list(np.clip(points, (-0.87, -0.38, -0.65), (0.87, 0.73, 0.65)))

    return mesh


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    cliff, shelf = Butte(CLIFF), Butte(SHELF)

    for name, butte, plan in (("bend_cliff", cliff, ((52, 12), (23, 7), (14, 4))), ("bend_shelf", shelf, ((34, 8), (13, 5), (8, 3)))):
        for tail, (around, count) in zip(("", ".lod1", ".lod2"), plan):
            butte.build(around, count).write(out / f"{name}{tail}.glb")

    for tail, count, sides, bevel in (("", 9, 7, True), (".lod1", 3, 4, False), (".lod2", 2, 5, False)):
        slabs(count, sides, bevel).write(out / f"bend_block{tail}.glb")


if __name__ == "__main__":
    main()
