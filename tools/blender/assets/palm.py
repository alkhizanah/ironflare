import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "kit"))

import bmesh
import bpy
import dfkit as k
from mathutils import Vector, noise

OUT = os.environ.get("OUT", "/tmp/dfkit")
LEFT, MID, RIGHT = 94.5 / 512, 124 / 512, 153.5 / 512
TIP, FOOT = 1 - 356 / 512, 1 - 497 / 512
HIGH = 7.4
UP = Vector((0, 0, 1))


def spine(t):
    return Vector((0.85 * t * t, 0.16 * math.sin(t * 2.4), HIGH * t))


def build(name, sides, rings, fronds, segs):
    k.reset()
    random.seed(12)
    bm = bmesh.new()
    col = bm.verts.layers.float_color.new("Col")
    uv = bm.loops.layers.uv.new("UVMap")
    last = None

    for i in range(rings + 1):
        t = i / rings
        thick = 0.21 * (1 - 0.42 * t) + 0.16 * max(0, 1 - t * 9) ** 2 + 0.1 * max(0, t * 10 - 9)
        thick *= 1.09 if i % 2 else 0.95
        row = []

        for s in range(sides):
            a = 2 * math.pi * s / sides
            out = Vector((math.cos(a), math.sin(a), 0))
            p = spine(t) + out * thick
            v = bm.verts.new(p)
            tone = (0.74 if i % 2 else 0.4) * (0.84 + 0.3 * noise.noise(p * 3.1)) * (0.55 + 0.45 * min(1, t * 8)) * (1 - 0.5 * max(0, t * 5 - 4))
            v[col] = (0.62 * tone, 0.49 * tone, 0.36 * tone, 1)
            row.append(v)

        if last:
            for s in range(sides):
                n = (s + 1) % sides
                face = bm.faces.new((last[s], last[n], row[n], row[s]))
                face.smooth = True
                face.material_index = 0

        last = row

    crown = spine(1) + Vector((0, 0, 0.02))

    for i in range(fronds):
        ring = i % 3
        a = 2.39996 * i + random.uniform(-0.16, 0.16)
        rise = (0.95, 0.5, 0.02)[ring] + random.uniform(-0.1, 0.1)
        length = (2.7, 3.2, 3.0)[ring] * random.uniform(0.92, 1.08)
        sag = (1.05, 1.35, 1.25)[ring]
        ahead = Vector((math.cos(a), math.sin(a), 0))
        across = Vector((-ahead.y, ahead.x, 0))
        p = crown + ahead * 0.1
        rows = []

        for j in range(segs + 1):
            t = j / segs
            pitch = rise - sag * t * 1.25
            wide = 0.62 * (0.35 + 0.65 * math.sin(math.pi * min(1, 0.18 + t * 0.8)))
            fold = 0.16 + 0.24 * t
            lit = (0.52 + 0.48 * min(1, t * 2.2)) * (1, 0.9, 0.72)[ring]
            points = []

            for side in (-1, 0, 1):
                q = p + across * side * wide - UP * abs(side) * wide * fold
                v = bm.verts.new(q)
                v[col] = (lit, lit * 0.99, lit * 0.82, 1)
                points.append(v)

            rows.append((points, FOOT + (TIP - FOOT) * t))
            p = p + (ahead * math.cos(pitch) + UP * math.sin(pitch)) * (length / segs)

        for (low, v0), (high, v1) in zip(rows, rows[1:]):
            for s, (u0, u1) in enumerate(((LEFT, MID), (MID, RIGHT))):
                face = bm.faces.new((low[s], low[s + 1], high[s + 1], high[s]))
                face.smooth = True
                face.material_index = 1

                for loop, at in zip(face.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[uv].uv = at

    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.color_attributes.active_color = me.color_attributes["Col"]
    me.color_attributes.render_color_index = 0

    for m in ("bark", "plants"):
        mat = bpy.data.materials.new(m)
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1, 1, 1, 1)
        me.materials.append(mat)

    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    print("STATS", k.stats(ob))
    k.export(ob, os.path.join(OUT, name + ".glb"))


build("palm", 7, 11, 17, 4)
build("palm.lod1", 4, 4, 13, 2)

with open(os.path.join(OUT, "palm.lods"), "w") as f:
    f.write("foliage 0.07000\n")
