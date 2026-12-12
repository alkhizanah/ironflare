import math
import os
import random
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit"))

import bmesh
import bpy
import dfkit as k
from mathutils import Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
RIG = os.path.join(ROOT, "src/client/assets/characters/soldier.glb")

DETAIL, METAL, FABRIC, PAINT, CANVAS, GLASS = 0, 3, 7, 15, 23, None
TILE = {DETAIL: 1.2, METAL: 1.0, FABRIC: 0.6, PAINT: 1.0, CANVAS: 1.5}
GAP = 0.035
NECK_TOP = 1.5
HEAD_BOTTOM = 1.595


def rgb(hexs):
    h = hexs.lstrip("#")

    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


class Char:
    def __init__(self, name, seed=1, base=None, high=False):
        self.name = name
        self.parts = []
        self.weights = {}
        self.nogap = set()
        self.high = high
        self.rng = random.Random(seed)

        if base is not None:
            self.arm, self.B = base.arm, base.B

            return

        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=RIG)
        self.arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]

        for o in [o for o in bpy.data.objects if o.type != "ARMATURE"]:
            bpy.data.objects.remove(o)

        for m in list(bpy.data.meshes):
            bpy.data.meshes.remove(m)

        a = self.arm
        self.B = {b.name: (a.matrix_world @ b.head_local, a.matrix_world @ b.tail_local) for b in a.data.bones}

    def on(self, bone, ob, color, layer, jitter=0.035):
        f = 1 + (self.rng.random() - 0.5) * 2 * jitter
        self.parts.append((bone, ob, color if callable(color) else tuple(min(1.0, v * f) for v in rgb(color)), layer))

        return ob

    def box(self, bone, size, at, color, layer=FABRIC, bevel=0.015, taper=(1.0, 1.0)):
        ob = k.box(bone, size, at, 0, taper)

        if min(size) > 0.035 and bevel > 0:
            k.chamfer(ob, bevel, 30, 1)

        return self.on(bone, ob, color, layer)

    def tilt(self, ob, deg, axis, about):
        k.lpm.rotate(ob, deg, axis, about)

        return ob

    def along(self, bone, ob, pad0=0.0):
        a, b = self.B[bone]
        d = b - a
        q = d.normalized().to_track_quat("Z", "Y")
        ob.data.transform(q.to_matrix().to_4x4())
        start = a - d.normalized() * pad0
        k.move(ob, start.x, start.y, start.z)

        return ob

    def limb(self, bone, r0, r1, color, layer=FABRIC, sides=8, pad0=0.0, pad1=0.0, bevel=0.012):
        a, b = self.B[bone]
        length = (b - a).length + pad0 + pad1
        ob = k.prism(bone, sides, r0, length, (0, 0, 0), 0, radius_top=r1, rotate=180 / sides)

        if bevel > 0:
            k.chamfer(ob, bevel, 30, 1)

        return self.on(bone, self.along(bone, ob, pad0), color, layer)

    def band(self, bone, t, r0, h, color, layer=FABRIC, r1=None, sides=8, bevel=0.006):
        a, b = self.B[bone]
        d = b - a
        ob = k.prism(bone, sides, r0, h, (0, 0, 0), 0, radius_top=r1 if r1 else r0, rotate=180 / sides)

        if bevel > 0:
            k.chamfer(ob, bevel, 30, 1)

        q = d.normalized().to_track_quat("Z", "Y")
        ob.data.transform(q.to_matrix().to_4x4())
        p = a + d * t - d.normalized() * (h / 2)
        k.move(ob, p.x, p.y, p.z)

        return self.on(bone, ob, color, layer)

    def lathe(self, bone, profile, at, color, layer=FABRIC, seg=12, scale=(1.0, 1.0)):
        ob = k.lathe(bone, profile, seg, (0, 0, 0), 0)

        if scale != (1.0, 1.0):
            k.lpm.scale(ob, scale[0], scale[1], 1.0)

        k.move(ob, *at)

        return self.on(bone, ob, color, layer)

    def bar(self, bone, p0, p1, r, color, layer=METAL, sides=6):
        return self.on(bone, k._bar(bone, Vector(p0), Vector(p1), r, 0, sides=sides), color, layer)

    def strap(self, bone, p0, p1, w, t, color, layer=CANVAS):
        a, b = Vector(p0), Vector(p1)
        d = b - a
        ob = k.box(bone, (w, t, d.length), (0, 0, 0), 0)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        ob.data.transform(Matrix.Translation(a) @ q)

        return self.on(bone, ob, color, layer)

    def shell(self, bone, r, z0, z1, a0, a1, color, layer=DETAIL, t=0.012, seg=10, centre=(0.0, 0.0), sy=1.0):
        verts = []

        for i in range(seg + 1):
            ang = math.radians(a0 + (a1 - a0) * i / seg)
            dx, dy = math.sin(ang), -math.cos(ang)

            for rr in (r, r + t):
                for z in (z0, z1):
                    verts.append((centre[0] + dx * rr, centre[1] + dy * rr * sy, z))

        def v(i, l, zl):
            return i * 4 + l * 2 + zl

        faces = []

        for i in range(seg):
            faces.append((v(i, 1, 0), v(i + 1, 1, 0), v(i + 1, 1, 1), v(i, 1, 1)))
            faces.append((v(i, 0, 1), v(i + 1, 0, 1), v(i + 1, 0, 0), v(i, 0, 0)))
            faces.append((v(i, 0, 0), v(i + 1, 0, 0), v(i + 1, 1, 0), v(i, 1, 0)))
            faces.append((v(i, 1, 1), v(i + 1, 1, 1), v(i + 1, 0, 1), v(i, 0, 1)))

        for i in (0, seg):
            faces.append((v(i, 0, 0), v(i, 1, 0), v(i, 1, 1), v(i, 0, 1)))

        ob = k.lpm._object(bone, k.lpm._bm_from(verts, faces), 0)

        return self.on(bone, ob, color, layer)

    def grid(self, bone, rb, rt, z0, z1, a0, a1, na, nz, color, layer=FABRIC, t=0.01, centre=(0.0, 0.0), sy=1.0, bulge=0.0, ripple=(0.0, 0, 0.0)):
        verts = []

        for j in range(nz + 1):
            f = j / nz
            z = z0 + (z1 - z0) * f
            base_r = rb + (rt - rb) * f + bulge * math.sin(math.pi * f)

            for i in range(na + 1):
                ang = math.radians(a0 + (a1 - a0) * i / na)
                dx, dy = math.sin(ang), -math.cos(ang)
                r = base_r + ripple[0] * (1 - f * ripple[2]) * math.cos(ang * ripple[1] + f * 0.7)

                for rr in (r, r + t):
                    verts.append((centre[0] + dx * rr, centre[1] + dy * rr * sy, z))

        def v(i, j, l):
            return (j * (na + 1) + i) * 2 + l

        faces = []

        for j in range(nz):
            for i in range(na):
                faces.append((v(i, j, 1), v(i + 1, j, 1), v(i + 1, j + 1, 1), v(i, j + 1, 1)))
                faces.append((v(i, j + 1, 0), v(i + 1, j + 1, 0), v(i + 1, j, 0), v(i, j, 0)))

        for i in range(na):
            faces.append((v(i, 0, 0), v(i + 1, 0, 0), v(i + 1, 0, 1), v(i, 0, 1)))
            faces.append((v(i, nz, 1), v(i + 1, nz, 1), v(i + 1, nz, 0), v(i, nz, 0)))

        if (a1 - a0) < 359.9:
            for j in range(nz):
                for i in (0, na):
                    faces.append((v(i, j, 0), v(i, j, 1), v(i, j + 1, 1), v(i, j + 1, 0)))

        ob = k.lpm._object(bone, k.lpm._bm_from(verts, faces), 0)

        return self.on(bone, ob, color, layer)

    def surf(self, bone, rows, color, layer=FABRIC, t=0.0, closed=False, cap_top=False, cap_bottom=False):
        nz, na = len(rows), len(rows[0])
        verts = [p for row in rows for p in row]
        inner = []

        if t > 0:
            for x, y, z in verts:
                d = max(math.hypot(x, y), 1e-4)
                inner.append((x - x / d * t, y - y / d * t, z))

        n = len(verts)
        verts = verts + inner
        faces = []
        wrap = na if closed else na - 1

        def v(i, j):
            return j * na + i % na

        for j in range(nz - 1):
            for i in range(wrap):
                faces.append((v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j + 1)))

                if t > 0:
                    faces.append((n + v(i, j + 1), n + v(i + 1, j + 1), n + v(i + 1, j), n + v(i, j)))

        if t > 0:
            for i in range(wrap):
                faces.append((v(i, 0), n + v(i, 0), n + v(i + 1, 0), v(i + 1, 0)))
                faces.append((v(i + 1, nz - 1), n + v(i + 1, nz - 1), n + v(i, nz - 1), v(i, nz - 1)))

            if not closed:
                for j in range(nz - 1):
                    for i in (0, na - 1):
                        faces.append((v(i, j), v(i, j + 1), n + v(i, j + 1), n + v(i, j)))

        for cap, j in ((cap_bottom, 0), (cap_top, nz - 1)):
            if cap:
                row = rows[j]
                c = tuple(sum(p[k] for p in row) / na for k in range(3))
                verts.append(c)
                pole = len(verts) - 1

                for i in range(wrap):
                    faces.append((v(i, j), v(i + 1, j), pole))

        ob = k.lpm._object(bone, k.lpm._bm_from(verts, faces), 0)

        return self.on(bone, ob, color, layer)

    def ring_rows(self, profile, na, a0=-180.0, a1=180.0, closed=True):
        rows = []
        count = na if closed else na + 1

        for z, rx, ry, cy, peak in profile:
            cx = 0.0
            row = []

            for i in range(count):
                ang = math.radians(a0 + (a1 - a0) * i / na)
                bump = 1 + peak * max(0.0, math.cos(ang)) ** 6
                row.append((cx + math.sin(ang) * rx * bump, cy - math.cos(ang) * ry * bump, z))

            rows.append(row)

        return rows

    def torus(self, bone, R, r, z, color, layer=DETAIL, seg=24, sides=6, sy=1.0, centre=(0.0, 0.0), tilt=0.0, cfun=None):
        verts = []

        for i in range(seg):
            a = 2 * math.pi * i / seg

            for j in range(sides):
                b = 2 * math.pi * j / sides
                rr = R + r * math.cos(b)
                verts.append((centre[0] + math.sin(a) * rr, centre[1] - math.cos(a) * rr * sy, z + r * math.sin(b)))

        faces = [(i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % seg) * sides + (j + 1) % sides, ((i + 1) % seg) * sides + j) for i in range(seg) for j in range(sides)]
        ob = k.lpm._object(bone, k.lpm._bm_from(verts, faces), 0)

        if tilt:
            k.lpm.rotate(ob, tilt, "X", (centre[0], centre[1], z))

        return self.on(bone, ob, color, layer)

    def weigh(self, ob, fn):
        self.weights[id(ob)] = fn

        return ob

    def gap(self):
        low = min((ob.matrix_world @ v.co).z for bone, ob, _, _ in self.parts if bone == "DEF-head" and id(ob) not in self.nogap for v in ob.data.vertices if abs(v.co.x) < 0.13 and abs(v.co.y) < 0.17)
        high = 0.0

        for bone, ob, _, _ in self.parts:
            if bone == "DEF-head":
                continue

            for v in ob.data.vertices:
                p = ob.matrix_world @ v.co

                if abs(p.x) < 0.17 and abs(p.y) < 0.17:
                    high = max(high, p.z)

        return high, low

    def finish(self, out, smooth=True, skin=True, drop=None):
        high, low = self.gap()

        if drop is None:
            drop = max(0.0, low - high - GAP)

        self.drop = drop

        for bone, ob, _, _ in self.parts:
            if bone == "DEF-head":
                k.move(ob, 0, 0, -drop)

        low -= drop
        objs = []
        tris = 0

        for bone, ob, color, layer in self.parts:
            me = ob.data

            if "lpm_color" in me.attributes:
                me.attributes.remove(me.attributes["lpm_color"])

            for u in list(me.uv_layers):
                me.uv_layers.remove(u)

            col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            uv = me.uv_layers.new(name="UV")
            tile = TILE.get(layer, 1.0)
            alpha = 1.0 if layer is None else layer / 32.0

            for poly in me.polygons:
                nx, ny, nz = (abs(v) for v in poly.normal)
                shade = 1 + (self.rng.random() - 0.5) * 0.03
                fc = rgb(color(poly.center)) if callable(color) else color

                for li in poly.loop_indices:
                    p = me.vertices[me.loops[li].vertex_index].co

                    if nz >= nx and nz >= ny:
                        u, v = p.x, p.y
                    elif nx >= ny:
                        u, v = p.y, p.z
                    else:
                        u, v = p.x, p.z

                    uv.data[li].uv = (u / tile, v / tile)
                    col.data[li].color = (min(fc[0] * shade, 1), min(fc[1] * shade, 1), min(fc[2] * shade, 1), alpha)

                poly.use_smooth = smooth

            fn = self.weights.get(id(ob))

            if fn is None:
                vg = ob.vertex_groups.new(name=bone)
                vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
            else:
                for vert in me.vertices:
                    for name, wt in fn(vert.co).items():
                        if wt <= 1e-4:
                            continue

                        g = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
                        g.add([vert.index], wt, "REPLACE")
            tris += sum(len(p.vertices) - 2 for p in me.polygons)
            objs.append(ob)

        for o in bpy.context.scene.objects:
            o.select_set(o in objs)

        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
        body = bpy.context.view_layer.objects.active
        body.name = "Body" if skin else "High"
        body.data.name = body.name
        self.body = body

        if smooth:
            body.data.set_sharp_from_angle(angle=math.radians(48))

        mat = bpy.data.materials.new("kit")
        mat.use_nodes = True

        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Base Color"].default_value = (1, 1, 1, 1)
                n.inputs["Roughness"].default_value = 1.0

        body.data.materials.append(mat)
        body.data.color_attributes.active_color = body.data.color_attributes["Col"]
        tris = sum(len(p.vertices) - 2 for p in body.data.polygons)

        if not skin or out is None:
            print(f"CHAR {self.name} tris {tris} body_top {high:.3f} head_bottom {low:.3f} gap {low - high:.3f}")

            if not skin:
                return tris

        body.parent = self.arm
        mod = body.modifiers.new("Armature", "ARMATURE")
        mod.object = self.arm

        for o in bpy.context.scene.objects:
            o.select_set(o in (self.arm, body))

        bpy.context.view_layer.objects.active = self.arm

        if out is None:
            return tris

        os.makedirs(os.path.dirname(out), exist_ok=True)
        kw = dict(filepath=out, use_selection=True, export_format="GLB", export_texcoords=True, export_normals=True, export_materials="EXPORT", export_yup=True, export_apply=False, export_skins=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True)

        try:
            bpy.ops.export_scene.gltf(export_vertex_color="ACTIVE", **kw)
        except TypeError:
            bpy.ops.export_scene.gltf(export_colors=True, **kw)

        tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
        print(f"CHAR {self.name} tris {tris} body_top {high:.3f} head_bottom {low:.3f} gap {low - high:.3f} {out}")

        return tris
