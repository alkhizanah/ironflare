import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "kit"))

import bmesh
import bpy
import dfkit as k
from mathutils import Vector, noise

OUT = os.environ.get("OUT") or os.path.join(os.environ["TMPDIR"], "dfkit")
LEFT, MID, RIGHT = 94.5 / 512, 124 / 512, 153.5 / 512
TIP, FOOT = 1 - 356 / 512, 1 - 497 / 512
HIGH = 7.4
UP = Vector((0, 0, 1))


def spine(t):
    return Vector((0.85 * t + 0.44 * math.sin(math.pi * t), 0.142 * t - 0.32 * math.sin(math.pi * t), HIGH * t))


def build(name, sides, rings, fronds, segs):
    k.reset()
    random.seed(12)
    noise.seed_set(506)
    bm = bmesh.new()
    col = {}
    colour = bm.loops.layers.float_color.new("Col")
    uv = bm.loops.layers.uv.new("UVMap")
    last = None

    for i in range(rings + 1):
        t = 1 - (1 - i / rings) ** 1.28
        thick = 0.21 * (1 - 0.42 * t) + 0.16 * max(0, 1 - t * 9) ** 2 + 0.1 * max(0, t * 10 - 9)
        thick *= 1.045 if i % 2 else 0.965
        row = []

        for s in range(sides):
            a = 2 * math.pi * s / sides
            out = Vector((math.cos(a), math.sin(a), 0))
            p = spine(t) + out * thick
            p.z += 0.025 * math.sin(a * 2 + i * 0.69) * math.sin(math.pi * t)
            v = bm.verts.new(p)
            tone = (0.76 + 0.18 * noise.noise(p * 3.1)) * (0.55 + 0.45 * min(1, t * 8)) * (1 - 0.5 * max(0, t * 5 - 4))
            col[v] = (0.58 * tone, 0.47 * tone, 0.36 * tone, 1)
            row.append(v)

        if last:
            for s in range(sides):
                n = (s + 1) % sides
                face = bm.faces.new((last[s], last[n], row[n], row[s]))
                face.smooth = True
                face.material_index = 0
                # Each leaf scar casts a short dark line below its cut lip.
                for loop in face.loops:
                    shade = 0.54 if loop.vert in last else 1.0
                    loop[colour] = (*[c * shade for c in col[loop.vert][:3]], 1)

        last = row

    crown = spine(1) + Vector((0, 0, 0.02))

    # The leaf bases on a mature crownshaft hang below the young fronds.
    # Recover their triangles from one stem loop on the near model.
    if segs > 2:
        for i in range(7):
            a = 2.4 * i
            along = Vector((math.cos(a), math.sin(a), 0))
            across = Vector((-along.y, along.x, 0))
            start = crown + along * 0.12
            heel = crown + along * 0.39 - UP * (0.33 + 0.22 * math.sin(a))
            tip = crown + along * 0.42 - UP * (0.82 + 0.31 * math.cos(a))
            points = (start - across * 0.13, start + across * 0.13, heel + across * 0.16, tip)
            verts = [bm.verts.new(p) for p in points]
            for v, t in zip(verts, (0.35, 0.45, 0.92, 0.72)):
                col[v] = (0.52 * t, 0.37 * t, 0.17 * t, 1)
            face = bm.faces.new(verts[::-1])
            for loop in face.loops:
                loop[colour] = col[loop.vert]

    for i in range(fronds):
        ring = i % 3
        a = 2.39996 * i + random.uniform(-0.16, 0.16)
        rise = (1.31, 0.93, 0.54)[ring] + random.uniform(-0.1, 0.1)
        length = (2.55, 3.56, 3.38)[ring] * random.uniform(0.92, 1.08)
        sag = (1.06, 1.85, 2.20)[ring]
        twist = math.cos(i * 9.15) * 0.42
        sidewind = 0.14 * math.sin(i * 4.3)
        ahead = Vector((math.cos(a), math.sin(a), 0))
        across = Vector((-ahead.y, ahead.x, 0))
        p = crown + ahead * 0.1
        rows = []

        for j in range(segs + 1):
            t = j / segs
            pitch = rise - sag * (t + 0.5 / segs)
            wide = (0.52, 0.66, 0.61)[ring] * (0.31 + 0.69 * math.sin(math.pi * (0.075 + t * 0.90)))
            fold = 0.15 + 0.36 * t
            lit = (0.52 + 0.48 * min(1, t * 2.2)) * (1, 0.9, 0.72)[ring]
            points = []

            for side in (-1, 0, 1):
                q = p + across * (side * wide + sidewind * t * t) - UP * wide * (abs(side) * fold + twist * side * t)
                q += ahead * (0.17 * abs(side) * math.sin(math.pi * t))
                v = bm.verts.new(q)
                senescent = ring == 2 and i % 2 == 0
                tip = max(0, (t - 0.6) * 2.5)
                light = lit * (1 - 0.24 * abs(side)) * (0.89 + 0.1 * math.sin(i))
                col[v] = (light * (1.08 + 0.31 * tip), light * (0.72 if senescent else 0.96), light * (0.48 if senescent else 0.78), 1)
                points.append(v)

            rows.append((points, FOOT + (TIP - FOOT) * t))
            p = p + (ahead * math.cos(pitch) + UP * math.sin(pitch)) * (length / segs)

        for (low, v0), (high, v1) in zip(rows, rows[1:]):
            for s, (u0, u1) in enumerate(((LEFT, MID), (MID, RIGHT))):
                face = bm.faces.new((low[s], low[s + 1], high[s + 1], high[s]))
                face.smooth = True
                face.material_index = 1

                for loop, at in zip(face.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    loop[colour] = col[loop.vert]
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


build("palm", 6, 13, 16, 4)
build("palm.lod1", 4, 5, 12, 2)

with open(os.path.join(OUT, "palm.lods"), "w") as f:
    f.write("foliage 0.07000\n")
