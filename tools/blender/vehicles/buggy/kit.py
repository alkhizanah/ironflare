import json
import math
import os
import struct
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

SIDES = 8


def G(p):
    return Vector((p[0], -p[2], p[1]))


def mir(p):
    return (-p[0], p[1], p[2])


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


MATS = {}


def mat(name):
    if name not in MATS:
        MATS[name] = bpy.data.materials.new(name)
        MATS[name].use_nodes = True

    return MATS[name]


class Kit:
    def __init__(self, name):
        self.name = name
        self.tubes = []
        self.solids = []

    def _object(self, bm, material, solid, smooth=True, limit=38, soft=()):
        bm.normal_update()

        for e in bm.edges:
            e.smooth = e in soft or len(e.link_faces) != 2 or e.calc_face_angle() < math.radians(limit)

        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)

        for m in material if isinstance(material, (list, tuple)) else [material]:
            me.materials.append(mat(m))

        for p in me.polygons:
            p.use_smooth = smooth

        (self.solids if solid else self.tubes).append(ob)

        return ob

    def tube(self, path, r=0.024, material="frame", bend=0.09, sides=None, steps=None, caps=True, closed=False, scale=None):
        sides = sides or (6 if r < 0.0155 else SIDES)
        steps = steps or (2 if r < 0.0225 else 3)
        pts = rounded([Vector(p) for p in path], bend, steps, closed)
        n = len(pts)
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        rings, runs = [], [0.0]
        ref = None

        for i, p in enumerate(pts):
            a = pts[i - 1] if i > 0 or closed else p
            b = pts[(i + 1) % n] if i < n - 1 or closed else p
            d = (b - a).normalized()

            if ref is None:
                ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))

            x = (ref - d * ref.dot(d)).normalized()
            ref = x
            y = d.cross(x)
            k = 1 / max(math.sqrt((1 + (p - a).normalized().dot((b - p).normalized())) / 2), 0.7) if 0 < i < n - 1 and (p - a).length > 1e-6 and (b - p).length > 1e-6 else 1
            rr = r * (scale(i / max(n - 1, 1)) if scale else 1)
            rings.append([bm.verts.new(G(p + (x * math.cos(t) + y * math.sin(t)) * rr * (k if abs(k) < 1.2 else 1))) for t in [math.tau * s / sides for s in range(sides)]])

            if i > 0:
                runs.append(runs[-1] + (p - pts[i - 1]).length)

        spans = range(n if closed else n - 1)

        if closed:
            runs.append(runs[-1] + (pts[0] - pts[-1]).length)

        for i in spans:
            j = (i + 1) % n

            for s in range(sides):
                q = (s + 1) % sides
                f = bm.faces.new((rings[i][s], rings[i][q], rings[j][q], rings[j][s]))
                around = math.tau * r / sides

                for loop, (u, v) in zip(f.loops, ((s, runs[i]), (s + 1, runs[i]), (s + 1, runs[i + 1]), (s, runs[i + 1]))):
                    loop[uv].uv = (u * around, v)

        if caps and not closed:
            for ring in (rings[0], rings[-1]):
                f = bm.faces.new(ring if ring is rings[-1] else ring[::-1])

                for loop, s in zip(f.loops, range(sides)):
                    loop[uv].uv = (math.cos(math.tau * s / sides) * r, math.sin(math.tau * s / sides) * r)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        return self._object(bm, material, False, limit=72)

    def both(self, path, **k):
        self.tube(path, **k)
        self.tube([mir(p) for p in path], **k)

    def box(self, size, at, material="steel", bevel=0.008, rot=None, seg=1, taper=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)

        for v in bm.verts:
            x, y, z = v.co.x * size[0], v.co.z * size[1], -v.co.y * size[2]

            if taper and y > 0:
                x *= taper[0]
                z *= taper[1]

            v.co = G((x, y, z))

        if bevel > 0:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.45), segments=seg, affect="EDGES", profile=0.6)

        self._place(bm, at, rot)

        return self._object(bm, material, True)

    def _place(self, bm, at, rot):
        m = Matrix.Translation(G(at))

        if rot is not None:
            m = m @ gmat(rot)

        bm.transform(m)

    def cyl(self, a, b, r, material="steel", r2=None, sides=14, bevel=0.0, caps=True):
        a, b = Vector(a), Vector(b)
        r2 = r if r2 is None else r2
        d = b - a
        prof = [(0, r), (d.length, r2)]

        if bevel > 0:
            prof = [(0, r - bevel), (bevel, r), (d.length - bevel, r2), (d.length, r2 - bevel)]

        return self.lathe(prof, a, d.normalized(), material, sides, caps)

    def lathe(self, profile, at, axis, material="steel", sides=16, caps=True, closed=False, solid=True):
        axis = Vector(axis).normalized()
        ref = Vector((0, 1, 0)) if abs(axis.y) < 0.9 else Vector((1, 0, 0))
        x = (ref - axis * ref.dot(axis)).normalized()
        y = axis.cross(x)
        at = Vector(at)
        bm = bmesh.new()
        rings = []

        for h, r in profile:
            if r < 1e-5:
                rings.append([bm.verts.new(G(at + axis * h))])
            else:
                rings.append([bm.verts.new(G(at + axis * h + (x * math.cos(t) + y * math.sin(t)) * r)) for t in [math.tau * (s + 0.5) / sides for s in range(sides)]])

        pairs = list(zip(rings, rings[1:]))

        if closed:
            pairs.append((rings[-1], rings[0]))

        for lo, hi in pairs:
            for s in range(sides):
                q = (s + 1) % sides

                if len(lo) == 1 and len(hi) == 1:
                    continue

                if len(lo) == 1:
                    bm.faces.new((lo[0], hi[q], hi[s]))
                elif len(hi) == 1:
                    bm.faces.new((lo[s], lo[q], hi[0]))
                else:
                    bm.faces.new((lo[s], lo[q], hi[q], hi[s]))

        if caps and not closed:
            for ring, flip in ((rings[0], True), (rings[-1], False)):
                if len(ring) > 1:
                    bm.faces.new(ring[::-1] if flip else ring)

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ring = {v: i for i, r in enumerate(rings) for v in r}
        soft = {e for e in bm.edges if ring[e.verts[0]] != ring[e.verts[1]]} if sides > 7 else ()

        return self._object(bm, material, solid, soft=soft)

    def panel(self, quad, t=0.006, material="paint", bevel=0.004, bulge=0.0, cuts=0):
        pts = [Vector(p) for p in quad]
        n = Vector((0, 0, 0))

        for i in range(len(pts)):
            n += (pts[i] - pts[0]).cross(pts[(i + 1) % len(pts)] - pts[0])

        n.normalize()
        bm = bmesh.new()

        if cuts and len(pts) == 4:
            c = cuts + 1
            grid = [[None] * (c + 1) for _ in range(c + 1)]

            for i in range(c + 1):
                for j in range(c + 1):
                    u, w = i / c, j / c
                    p = pts[0].lerp(pts[1], u).lerp(pts[3].lerp(pts[2], u), w) + n * (bulge * 16 * u * (1 - u) * w * (1 - w))
                    grid[i][j] = bm.verts.new(G(p))

            faces = [bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])) for i in range(c) for j in range(c)]
        else:
            faces = [bm.faces.new([bm.verts.new(G(p)) for p in pts])]

        ext = bmesh.ops.extrude_face_region(bm, geom=faces)
        moved = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        bmesh.ops.translate(bm, vec=G(n * -t), verts=moved)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        if bevel > 0:
            sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle() > 1.0]
            bmesh.ops.bevel(bm, geom=sharp, offset=min(bevel, t * 0.45), segments=1, affect="EDGES", profile=0.6)

        return self._object(bm, material, True)

    def pair(self, quad, **k):
        self.panel(quad, **k)
        self.panel([mir(p) for p in quad][::-1], **k)

    def loft(self, sections, material="paint", t=0.008, segs=14, arc=(0.0, 1.0), bevel=0.003, stripe=None):
        bm = bmesh.new()
        rows = []

        for z, w, y0, y1, e, *more in sections:
            cx = more[0] if more else 0
            row = []

            for i in range(segs + 1):
                a = math.pi * (arc[0] + (arc[1] - arc[0]) * i / segs)
                c, s = math.cos(a), math.sin(a)
                x = cx + w * math.copysign(abs(c) ** (2 / e), c)
                y = y0 + (y1 - y0) * abs(s) ** (2 / e)
                row.append(bm.verts.new(G((x, y, z))))

            rows.append(row)

        faces = []
        kind = [material] + sorted(set((stripe or {}).values()))

        for r in range(len(rows) - 1):
            for i in range(segs):
                f = bm.faces.new((rows[r][i], rows[r][i + 1], rows[r + 1][i + 1], rows[r + 1][i]))
                faces.append(f)

                if stripe and i in stripe:
                    f.material_index = kind.index(stripe[i])

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mid = faces[len(faces) // 2]

        if mid.normal.dot(mid.calc_center_median() - G((sections[0][5] if len(sections[0]) > 5 else 0, sections[0][2], sections[len(sections) // 2][0]))) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

        bm.normal_update()
        rim = {v: v.normal.copy() for v in bm.verts}
        edge = [e for e in bm.edges if len(e.link_faces) == 1]
        ext = bmesh.ops.extrude_edge_only(bm, edges=edge)
        new = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]

        for v in new:
            near = min(rim, key=lambda q: (q.co - v.co).length_squared)
            v.co -= rim[near] * t * 2

        return self._object(bm, kind, True)

    def skin(self, rows, out, material="paint", t=0.008, stripe=None):
        bm = bmesh.new()
        kind = [material] + sorted(set((stripe or {}).values()))
        grid = [[bm.verts.new(G(p)) for p in row] for row in rows]
        faces = []

        for r in range(len(grid) - 1):
            for i in range(len(grid[0]) - 1):
                f = bm.faces.new((grid[r][i], grid[r][i + 1], grid[r + 1][i + 1], grid[r + 1][i]))
                faces.append(f)

                if stripe and i in stripe:
                    f.material_index = kind.index(stripe[i])

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

        if sum((f.normal * f.calc_area() for f in faces), Vector()).dot(G(out)) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

        bm.normal_update()
        rim = {v: v.normal.copy() for v in bm.verts}
        edge = [e for e in bm.edges if len(e.link_faces) == 1]
        ext = bmesh.ops.extrude_edge_only(bm, edges=edge)

        for v in [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]:
            near = min(rim, key=lambda q: (q.co - v.co).length_squared)
            v.co -= rim[near] * t * 2

        return self._object(bm, kind, True)

    def skins(self, rows, out, **k):
        self.skin(rows, out, **k)
        self.skin([[mir(p) for p in row] for row in rows], mir(out), **k)

    def coil(self, a, b, r, wire, turns, material="spring", sides=5, per=12, flat=0.6):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        x = (ref - d * ref.dot(d)).normalized()
        y = d.cross(x)
        n = int(turns * per)
        h = (b - a).length
        pts = []

        for i in range(n + 1):
            t = i / n
            e = min(t, 1 - t) * turns / flat
            lift = t if e >= 1 else (e * e * 0.5 * flat / turns + (0 if t < 0.5 else 0)) if t < 0.5 else 1 - e * e * 0.5 * flat / turns
            ang = math.tau * turns * t
            pts.append(a + d * (h * lift) + (x * math.cos(ang) + y * math.sin(ang)) * r)

        return self.tube(pts, r=wire, material=material, bend=0, sides=sides)

    def bolt(self, at, axis, r=0.009, h=0.007, material="zinc"):
        a = Vector(at)
        self.lathe([(0, r), (h, r), (h, 0)], a, axis, material, 6, caps=False)

    def finish(self, unwrap=True, origin=None):
        for obs in (self.tubes, self.solids):
            for ob in obs:
                ob.data.uv_layers.new(name="UVMap") if not ob.data.uv_layers else None

        if self.solids:
            solid = join(self.solids)

            if unwrap:
                select([solid])
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.select_all(action="SELECT")
                bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0, scale_to_bounds=False, correct_aspect=False)
                bpy.ops.object.mode_set(mode="OBJECT")

            metres(solid)
            parts = [solid] + ([join(self.tubes)] if self.tubes else [])
        else:
            parts = [join(self.tubes)]

        ob = join(parts)
        ob.name = self.name

        if origin is not None:
            shift = G(origin)
            ob.data.transform(Matrix.Translation(-shift))
            ob.location = shift

        return ob


def metres(ob):
    me = ob.data
    me.calc_loop_triangles()
    uv = me.uv_layers.active.data
    area3 = area2 = 0.0

    for t in me.loop_triangles:
        a, b, c = (uv[i].uv for i in t.loops)
        area2 += abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)) / 2
        area3 += t.area

    k = math.sqrt(area3 / max(area2, 1e-9))

    for l in uv:
        l.uv = (l.uv.x * k, l.uv.y * k)


def gmat(rot):
    x, y, z = rot
    r = Matrix.Rotation(y, 4, G((0, 1, 0))) @ Matrix.Rotation(x, 4, G((1, 0, 0))) @ Matrix.Rotation(z, 4, G((0, 0, 1)))

    return r


def rounded(pts, bend, steps, closed):
    if bend <= 0 or len(pts) < 3:
        return pts

    out = []
    n = len(pts)

    for i, p in enumerate(pts):
        if not closed and i in (0, n - 1):
            out.append(p)
            continue

        a, b = pts[i - 1], pts[(i + 1) % n]
        da, db = a - p, b - p
        cut = min(bend, da.length * 0.45, db.length * 0.45)
        s, e = p + da.normalized() * cut, p + db.normalized() * cut

        if da.normalized().dot(db.normalized()) < -0.995:
            out.append(p)
            continue

        for k in range(steps + 1):
            t = k / steps
            out.append(s.lerp(p, t).lerp(p.lerp(e, t), t))

    return out


def select(obs):
    bpy.ops.object.select_all(action="DESELECT")

    for o in obs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = obs[0]


def join(obs):
    if len(obs) == 1:
        return obs[0]

    select(obs)
    bpy.ops.object.join()

    return bpy.context.view_layer.objects.active


def pack(obs, margin=0.0015, scale=None):
    for ob in obs:
        k = (scale or {}).get(ob.name, 1)

        if k != 1:
            for l in ob.data.uv_layers.active.data:
                l.uv = (l.uv.x * k, l.uv.y * k)

    select(obs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", margin=margin, margin_method="FRACTION", shape_method="AABB", scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def arrays(ob, transform=None):
    me = ob.data
    me.calc_loop_triangles()
    normals = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get("vector", normals)
    normals = normals.reshape(-1, 3)
    pos = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", pos)
    pos = pos.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    tris = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("loops", tris)
    vi = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get("vertex_index", vi)
    p, n, t = pos[vi[tris]], normals[tris], uv[tris]

    if transform is not None:
        m = np.array(transform, np.float32)
        p = p @ m[:3, :3].T + m[:3, 3]
        n = n @ m[:3, :3].T

    p = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)
    n = np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1)
    t = np.stack([t[:, 0], 1 - t[:, 1]], 1)

    return p, n, t


def write_glb(path, groups, images, materials):
    blob = bytearray()
    views, accs, prims = [], [], []

    def view(data, target=None):
        while len(blob) % 4:
            blob.append(0)

        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)} | ({"target": target} if target else {}))
        blob.extend(data)

        return len(views) - 1

    for m, (p, n, t) in groups:
        key = np.concatenate([np.round(p, 5), np.round(n, 3), np.round(t, 5)], 1)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        idx = inv.reshape(-1).astype(np.uint32)
        p, n, t = p[first].astype(np.float32), n[first].astype(np.float32), t[first].astype(np.float32)
        assert len(p) < 65535, path
        a = {}

        for name, data, kind in (("POSITION", p, "VEC3"), ("NORMAL", n, "VEC3"), ("TEXCOORD_0", t, "VEC2")):
            acc = {"bufferView": view(data.tobytes(), 34962), "componentType": 5126, "count": len(data), "type": kind}

            if name == "POSITION":
                acc |= {"min": p.min(0).tolist(), "max": p.max(0).tolist()}

            accs.append(acc)
            a[name] = len(accs) - 1

        accs.append({"bufferView": view(idx.astype(np.uint16).tobytes(), 34963), "componentType": 5123, "count": len(idx), "type": "SCALAR"})
        prims.append({"attributes": a, "indices": len(accs) - 1, "material": m})

    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}], "meshes": [{"primitives": prims}], "materials": [], "accessors": accs}

    if images:
        doc["images"], doc["textures"] = [], []

        for data in images:
            doc["images"].append({"bufferView": view(data), "mimeType": "image/png"})
            doc["textures"].append({"source": len(doc["images"]) - 1})

    for i, name in enumerate(materials):
        pbr = {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0, "roughnessFactor": 0.6}

        if images:
            pbr["baseColorTexture"] = {"index": i}

        doc["materials"].append({"name": name, "pbrMetallicRoughness": pbr})

    doc["bufferViews"] = views
    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))

    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def tris(ob):
    ob.data.calc_loop_triangles()

    return len(ob.data.loop_triangles)
