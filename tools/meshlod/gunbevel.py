import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

names = sys.argv[sys.argv.index("--") + 1 :]
sys.argv = sys.argv[:1]

import bmesh
import gunround as gr
import meshlod as ml
import numpy as np

BUDGET = gr.BUDGET
WIDTH = float(os.environ.get("BEVEL_WIDTH", "0.0011"))
SHARP = np.cos(np.radians(32))


class Affine:
    def __init__(self, points, rows):
        self.origin, self.base = points[0], rows[0]
        self.inverse = np.linalg.pinv(np.stack([points[1] - points[0], points[2] - points[0]], 1))
        self.slope = rows[1:] - rows[0]

    def __call__(self, point):
        return self.base + (self.inverse @ (point - self.origin)) @ self.slope


def group(doc):
    out, at = [], 0

    for mesh in doc["meshes"]:
        count = len(mesh["primitives"])
        out.append(list(range(at, at + count)))
        at += count

    return out


class Shell:
    def __init__(self, prims, parts, size):
        self.size, self.maps, self.part, self.loose = size, [], [], []
        self.bm = bmesh.new()
        self.tag = self.bm.faces.layers.int.new("tri")
        spots = {}

        for i in parts:
            _, rows, tri = prims[i]
            keys = np.round(rows[:, :3] / (size * 2e-6)).astype(np.int64)

            for t in tri:
                corners = rows[t]
                area = np.linalg.norm(np.cross(corners[1, :3] - corners[0, :3], corners[2, :3] - corners[0, :3]))
                verts = []

                for v in t:
                    key = tuple(keys[v])

                    if key not in spots:
                        spots[key] = self.bm.verts.new(rows[v, :3])

                    verts.append(spots[key])

                if area < size * size * 1e-11 or len(set(verts)) < 3 or self.bm.faces.get(verts):
                    self.loose.append((i, corners))

                    continue

                face = self.bm.faces.new(verts)
                face[self.tag] = len(self.maps)
                self.maps.append(Affine(corners[:, :3], corners[:, 3:]))
                self.part.append(i)

        self.bm.normal_update()
        self.join()

    def join(self):
        flat = []

        for edge in self.bm.edges:
            if len(edge.link_faces) != 2:
                continue

            a, b = edge.link_faces

            if self.part[a[self.tag]] != self.part[b[self.tag]] or a.normal.dot(b.normal) < 0.99999:
                continue

            one, two = self.maps[a[self.tag]], self.maps[b[self.tag]]
            points = [np.array(v.co) for f in (a, b) for v in f.verts]
            apart = max(np.abs(one(p) - two(p)).max() for p in points)

            if apart < 0.004:
                flat.append(edge)

        bmesh.ops.dissolve_edges(self.bm, edges=flat, use_verts=False, use_face_split=False)
        self.bm.normal_update()

    def edges(self, width):
        self.bm.verts.index_update()
        self.bm.edges.index_update()
        found = []

        for edge in self.bm.edges:
            if len(edge.link_faces) != 2 or not edge.is_convex:
                continue

            a, b = edge.link_faces

            if a.normal.dot(b.normal) > SHARP or edge.calc_length() < width * 3:
                continue

            if all(self.room(f, edge) > width * 2.6 for f in (a, b)):
                found.append((edge.calc_length(), edge.index))

        return [i for _, i in sorted(found, reverse=True)]

    def room(self, face, edge):
        a, b = (np.array(v.co) for v in edge.verts)
        way = (b - a) / np.linalg.norm(b - a)
        inward = np.cross(np.array(face.normal), way)
        others = [np.array(v.co) for v in face.verts if v not in edge.verts]
        reach = [abs((p - a) @ inward) for p in others]
        near = [r for r in reach if r > self.size * 1e-6]
        sides = [e.calc_length() for v in edge.verts for e in v.link_edges if e in face.edges]

        return min(near + sides) if near else 0

    def cut(self, picks, width):
        bm = self.bm.copy()
        bm.edges.ensure_lookup_table()
        tag = bm.faces.layers.int["tri"]
        fresh = set()

        if picks:
            made = bmesh.ops.bevel(bm, geom=[bm.edges[i] for i in picks], offset=width, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=False, loop_slide=True, material=-1)
            fresh = set(made["faces"])

        bm.normal_update()
        bad = {f[tag] for f in bm.faces if f not in fresh and (f.calc_area() < 1e-14 or np.dot(np.array(f.normal), self.up(f[tag])) < 0.98)}

        return bm, tag, fresh, bad

    def up(self, tri):
        if not hasattr(self, "ups"):
            self.ups = {f[self.tag]: np.array(f.normal) for f in self.bm.faces}

        return self.ups[tri]

    def bevel(self, width, left):
        order = self.edges(width)
        base = sum(len(f.verts) - 2 for f in self.bm.faces)
        refused = set()

        def attempt(count):
            picks = [i for i in order if i not in refused][:count]

            while True:
                bm, tag, fresh, bad = self.cut(picks, width)

                if not bad:
                    return bm, tag, fresh

                self.bm.edges.ensure_lookup_table()
                blamed = {i for i in picks if any(f[self.tag] in bad or any(g[self.tag] in bad for v in f.verts for g in v.link_faces) for f in self.bm.edges[i].link_faces)}

                if not blamed:
                    return bm, tag, fresh

                refused.update(blamed)
                picks = [i for i in picks if i not in blamed]
                bm.free()

        low, high, best = 0, len(order), None

        while low <= high:
            middle = (low + high) // 2
            result = attempt(middle)
            count = sum(len(f.verts) - 2 for f in result[0].faces)

            if count - base <= left:
                best, low = result, middle + 1
            else:
                high = middle - 1

        return best

    def rows(self, bm, tag, fresh):
        lean = {}

        for face in bm.faces:
            if face in fresh:
                continue

            for v in face.verts:
                lean.setdefault(v, []).append(self.maps[face[tag]](np.array(v.co))[:3])

        out = {}

        for face in bm.faces:
            home = self.maps[face[tag]]
            corners = {}

            for v in face.verts:
                point = np.array(v.co)
                row = home(point)

                if face in fresh and v in lean:
                    flank = np.array(lean[v])
                    pull = flank @ np.array(face.normal)
                    row[:3] = flank[int(np.argmax(pull))]
                elif face in fresh:
                    row[:3] = np.array(face.normal)

                corners[v] = np.concatenate([point, gr.unit(row[:3]), row[3:]])

            for loops in fan(face):
                out.setdefault(self.part[face[tag]], []).append([corners[v] for v in loops])

        for part, corners in self.loose:
            out.setdefault(part, []).append(list(corners))

        return out


def fan(face):
    verts = list(face.verts)

    if len(verts) == 3:
        return [verts]

    from mathutils.geometry import tessellate_polygon

    picks = tessellate_polygon([[v.co for v in verts]])
    out = []

    for a, b, c in picks:
        tri = [verts[a], verts[b], verts[c]]
        turn = (tri[1].co - tri[0].co).cross(tri[2].co - tri[0].co)
        out.append(tri if turn.dot(face.normal) >= 0 else tri[::-1])

    return out


class Result:
    def __init__(self, corners):
        rows, tri, part, at = [], [], [], 0

        for i in sorted(corners):
            flat = np.array(corners[i], np.float32).reshape(-1, 8)
            keep, idx = np.unique(np.round(flat, 6), axis=0, return_inverse=True)
            rows.append(keep)
            tri.append(idx.reshape(-1, 3) + at)
            part.append(np.full(len(idx.reshape(-1, 3)), i))
            at += len(keep)

        self.row, self.tri, self.part = np.vstack(rows), np.vstack(tri), np.concatenate(part)


for name in names:
    source, target = name.split("=") if "=" in name else (name, name)
    doc, blob = ml.read_glb(source)
    prims = gr.load(doc, blob)
    size = float(np.ptp(np.vstack([p[1][:, :3] for p in prims]), axis=0).max())
    count = sum(len(p[2]) for p in prims)
    corners = {}

    for parts in group(doc):
        shell = Shell(prims, parts, size)
        bm, tag, fresh = shell.bevel(size * WIDTH, BUDGET - count)
        made = shell.rows(bm, tag, fresh)
        count += sum(len(v) for v in made.values()) - sum(len(prims[i][2]) for i in parts)
        corners |= made

    mesh = Result(corners)
    gr.write(target, doc, blob, prims, mesh)
    print("BEVEL", os.path.basename(target), sum(len(p[2]) for p in prims), "->", len(mesh.tri))
