import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

names = sys.argv[1:]

import meshlod as ml
import numpy as np

BUDGET = int(os.environ.get("ROUND_BUDGET", "12990"))
FOLD = np.cos(np.radians(38))
TURN = np.cos(np.radians(47))
UNEVEN = 2.6
ALIKE = 1.6
KINDS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}


def unit(v):
    length = np.linalg.norm(v, axis=-1, keepdims=True)

    return v / np.where(length > 1e-20, length, 1)


def load(doc, blob):
    out = []

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            at = prim["attributes"]
            view = doc["accessors"][prim["indices"]]
            start = doc["bufferViews"][view["bufferView"]].get("byteOffset", 0) + view.get("byteOffset", 0)
            idx = np.frombuffer(blob, KINDS[view["componentType"]], view["count"], start).astype(np.int64).reshape(-1, 3)
            rows = [ml.accessor(doc, blob, at[k])[:, :w].astype(np.float64) for k, w in (("POSITION", 3), ("NORMAL", 3), ("TEXCOORD_0", 2))]
            out.append([prim, np.hstack(rows), idx])

    return out


class Mesh:
    def __init__(self, prims):
        self.rows = [p[1] for p in prims]
        points = np.vstack([r[:, :3] for r in self.rows])
        self.size = float(np.ptp(points, axis=0).max())
        _, place = np.unique(np.round(points / (self.size * 2e-6)).astype(np.int64), axis=0, return_inverse=True)
        place = place.reshape(-1)
        base = np.cumsum([0] + [len(r) for r in self.rows])
        self.at = np.zeros((place.max() + 1, 3))
        self.at[place] = points
        self.tri = np.vstack([p[2] + base[i] for i, p in enumerate(prims)])
        self.part = np.concatenate([np.full(len(p[2]), i) for i, p in enumerate(prims)])
        self.row = np.vstack(self.rows)
        self.place = place

    def bends(self):
        p = self.at[self.place[self.tri]]
        cross = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        face = unit(cross)
        area = np.linalg.norm(cross, axis=1)
        edges, around, sharing = {}, {}, {}

        for f, corners in enumerate(self.place[self.tri]):
            for k in range(3):
                a, b = int(corners[k]), int(corners[(k + 1) % 3])
                sharing.setdefault(a, []).append(f)

                if a != b:
                    edges.setdefault((min(a, b), max(a, b)), []).append(f)

        crease = {}

        for (a, b), faces in edges.items():
            around.setdefault(a, set()).add(b)
            around.setdefault(b, set()).add(a)
            sharp = len(faces) != 2 or face[faces[0]] @ face[faces[1]] < FOLD

            if sharp:
                crease.setdefault(a, []).append(b)
                crease.setdefault(b, []).append(a)

        out = {}

        for (a, b), faces in edges.items():
            pa, pb = self.at[a], self.at[b]
            along = pb - pa
            length = np.linalg.norm(along)

            if length < self.size * 1e-4:
                continue

            sharp = len(faces) != 2 or face[faces[0]] @ face[faces[1]] < FOLD
            shift = self.rim(a, b, along, length, crease) if sharp else self.skin(a, b, along, length, faces, face, area, sharing, around)

            if shift is None:
                continue

            depth = np.linalg.norm(shift)

            if depth > 0.14 * length:
                shift = shift * (0.14 * length / depth)
                depth = 0.14 * length

            if depth > self.size * 1.5e-6:
                out[(a, b)] = (depth, shift)

        return edges, self.settle(edges, out, face)

    def settle(self, edges, out, face):
        rings = [[(min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3])) for k in range(3)] for t in self.place[self.tri].tolist()]

        while True:
            bent = [sum(e in out for e in ring) for ring in rings]
            loose = []

            for key in out:
                faces = edges[key]
                sharp = len(faces) != 2 or face[faces[0]] @ face[faces[1]] < FOLD
                enough = (max if sharp else min)(bent[f] for f in faces)

                if enough < 2:
                    loose.append(key)

            if not loose:
                return out

            for key in loose:
                del out[key]

    def rim(self, a, b, along, length, crease):
        slopes, turns = [], []

        for end, other, way in ((a, b, along / length), (b, a, -along / length)):
            best, pick = TURN, None

            for c in crease.get(end, ()):
                if c == other:
                    continue

                back = self.at[end] - self.at[c]
                span = np.linalg.norm(back)
                cos = back @ way / max(span, 1e-20)

                if cos > best and span * ALIKE > length and length * ALIKE > span:
                    best, pick = cos, back

            if pick is None:
                return None

            span = np.linalg.norm(pick)
            slopes.append(unit(pick / span * length + way * span))
            turns.append(np.arccos(min(best, 1.0)) / (length + span))

        if max(turns) > ALIKE * min(turns):
            return None

        return length * (slopes[0] + slopes[1]) / 8

    def skin(self, a, b, along, length, faces, face, area, sharing, around):
        lean = []

        for end, way in ((a, along), (b, -along)):
            n = np.zeros(3)

            for f in sharing[end]:
                if max(face[f] @ face[faces[0]], face[f] @ face[faces[1]]) > FOLD:
                    n += face[f] * area[f]

            n = unit(n)
            tilt = way @ n
            curve = -2 * tilt / length**2
            steepest = 0.0

            for c in around[end]:
                back = self.at[c] - self.at[end]
                span = np.linalg.norm(back)

                if span > 1e-20 and -(back @ way) > 0.8 * span * length:
                    steepest = max(steepest, abs(2 * (back @ n) / span**2))

            if abs(curve) * UNEVEN < steepest or steepest * UNEVEN < abs(curve):
                return None

            lean.append((tilt, n))

        (ta, na), (tb, nb) = lean

        if ta * tb <= 0 or na @ nb < 0.4 or max(abs(ta), abs(tb)) > ALIKE * min(abs(ta), abs(tb)):
            return None

        least = min(abs(ta), abs(tb))

        return -np.sign(ta) * least * unit(na + nb) / 4

    def split(self, chosen, shifts):
        mid, made = {}, {}
        row, place, at = list(self.row), list(self.place), list(self.at)

        for a, b in chosen:
            made[(a, b)] = len(at)
            at.append((self.at[a] + self.at[b]) / 2 + shifts[(a, b)][1])

        def middle(u, v):
            key = (min(u, v), max(u, v))

            if key not in mid:
                a, b = self.place[u], self.place[v]
                spot = made[(min(a, b), max(a, b))]
                r = (self.row[u] + self.row[v]) / 2
                r[:3] = at[spot]
                r[3:6] = unit(r[3:6])
                mid[key] = len(row)
                row.append(r)
                place.append(spot)

            return mid[key]

        tri, part = [], []

        for t, owner in zip(self.tri, self.part):
            t = [int(v) for v in t]
            cut = [(min(self.place[t[k]], self.place[t[(k + 1) % 3]]), max(self.place[t[k]], self.place[t[(k + 1) % 3]])) in made for k in range(3)]
            count = sum(cut)

            if count == 0:
                new = [t]
            elif count == 1:
                k = cut.index(True)
                a, b, c = t[k], t[(k + 1) % 3], t[(k + 2) % 3]
                m = middle(a, b)
                new = [[a, m, c], [m, b, c]]
            elif count == 2:
                k = cut.index(False)
                a, b, c = t[k], t[(k + 1) % 3], t[(k + 2) % 3]
                m, n = middle(b, c), middle(c, a)
                first = np.linalg.norm(at[place[a]] - at[place[m]]) < np.linalg.norm(at[place[b]] - at[place[n]])
                new = [[m, c, n]] + ([[a, b, m], [a, m, n]] if first else [[a, b, n], [b, m, n]])
            else:
                m = [middle(t[k], t[(k + 1) % 3]) for k in range(3)]
                new = [[t[0], m[0], m[2]], [m[0], t[1], m[1]], [m[2], m[1], t[2]], m]

            tri += new
            part += [owner] * len(new)

        self.row, self.place, self.at = np.array(row), np.array(place), np.array(at)
        self.tri, self.part = np.array(tri), np.array(part)

    def grow(self, budget):
        for _ in range(7):
            left = budget - len(self.tri)

            if left < 24:
                return

            edges, shifts = self.bends()
            chosen, spent = [], 0

            for key in sorted(shifts, key=lambda k: -shifts[k][0]):
                cost = len(edges[key])

                if spent + cost > left:
                    break

                chosen.append(key)
                spent += cost

            if not chosen:
                return

            self.split(chosen, shifts)


def write(path, doc, blob, prims, mesh):
    used = {i["bufferView"] for i in doc.get("images", []) if "bufferView" in i}
    data, views, moved = bytearray(), [], {}

    def put(raw, target=None):
        while len(data) % 4:
            data.append(0)

        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": len(raw)} | ({"target": target} if target else {}))
        data.extend(raw)

        return len(views) - 1

    accessors = []

    def table(values, kind, component, target, bounds=False):
        entry = {"bufferView": put(values.tobytes(), target), "componentType": component, "count": values.size if kind == "SCALAR" else len(values), "type": kind}

        if bounds:
            entry |= {"min": values.min(0).tolist(), "max": values.max(0).tolist()}

        accessors.append(entry)

        return len(accessors) - 1

    for i, (prim, _, _) in enumerate(prims):
        tri = mesh.tri[mesh.part == i]
        keep, idx = np.unique(tri, return_inverse=True)
        idx = idx.reshape(-1).astype(np.uint32)
        idx = ml.optimize(idx, len(keep)) if hasattr(ml, "optimize") else idx
        rows = mesh.row[keep].astype(np.float32)
        wide = len(keep) > 65535
        prim["attributes"] = {
            "POSITION": table(rows[:, :3].copy(), "VEC3", 5126, 34962, True),
            "NORMAL": table(rows[:, 3:6].copy(), "VEC3", 5126, 34962),
            "TEXCOORD_0": table(rows[:, 6:].copy(), "VEC2", 5126, 34962),
        }
        prim["indices"] = table(idx.astype(np.uint32 if wide else np.uint16), "SCALAR", 5125 if wide else 5123, 34963)

    for view in sorted(used):
        old = doc["bufferViews"][view]
        moved[view] = put(blob[old.get("byteOffset", 0) : old.get("byteOffset", 0) + old["byteLength"]])

    for image in doc.get("images", []):
        if "bufferView" in image:
            image["bufferView"] = moved[image["bufferView"]]

    while len(data) % 4:
        data.append(0)

    doc |= {"accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(data)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)

    with open(path, "wb") as file:
        file.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(data)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(data), 0x004E4942) + data)


for name in names if __name__ == "__main__" else ():
    source, target = name.split("=") if "=" in name else (name, name)
    doc, blob = ml.read_glb(source)
    prims = load(doc, blob)
    mesh = Mesh(prims)
    before = len(mesh.tri)
    mesh.grow(BUDGET)
    write(target, doc, blob, prims, mesh)
    print(os.path.basename(target), before, "->", len(mesh.tri))
