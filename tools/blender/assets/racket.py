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
HEAD = Vector((0, 0.415, 0))
LONG = 0.141
WIDE = 0.108
SQUARE = 0.84
X = Vector((1, 0, 0))

GRAPHITE = (0.105, 0.115, 0.13)
AMBER = (0.86, 0.47, 0.09)
CREAM = (0.8, 0.76, 0.66)
WRAP = (0.17, 0.12, 0.085)
CORD = (0.83, 0.81, 0.7)

k.reset()
bm = bmesh.new()
col = bm.verts.layers.float_color.new("Col")
random.seed(4)


def shade(rgb, p, n, wear=0.18):
    lift = 1 + 0.3 * max(0, abs(n.x)) - 0.22 * max(0, -n.y)
    grain = 1 + wear * noise.noise(p * 38) + wear * 0.6 * noise.noise(p * 140)

    return (*(min(1, max(0, c * lift * grain)) for c in rgb), 1)


def ring(centre, along, sides, half, thick, rgb, wear=0.18, turn=0):
    out = along.cross(X).normalized()
    verts = []

    for i in range(sides):
        a = 2 * math.pi * (i + turn) / sides
        n = X * math.cos(a) + out * math.sin(a)
        p = centre + X * math.cos(a) * thick + out * math.sin(a) * half
        v = bm.verts.new(p)
        v[col] = shade(rgb, p, n, wear)
        verts.append(v)

    return verts


def bridge(a, b):
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))


def tube(points, sides, half, thick, rgb, closed=False, cap=False, wear=0.18, turn=0):
    rings = []

    for i, p in enumerate(points):
        before = points[i - 1] if i or closed else p
        after = points[(i + 1) % len(points)] if i + 1 < len(points) or closed else p
        h = half(i) if callable(half) else half
        t = thick(i) if callable(thick) else thick
        rings.append(ring(p, (after - before).normalized(), sides, h, t, rgb(i) if callable(rgb) else rgb, wear, turn))

    for a, b in zip(rings, rings[1:] + rings[:1] if closed else rings[1:]):
        bridge(a, b)

    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])


def oval(t, grow=0):
    c, s = math.cos(t), math.sin(t)

    return HEAD + Vector((0, -(LONG + grow) * math.copysign(abs(c) ** SQUARE, c), (WIDE + grow) * math.copysign(abs(s) ** SQUARE, s)))


def span(at):
    return max(0, 1 - abs(at) ** (2 / SQUARE)) ** (SQUARE / 2)


def band(i, n):
    t = i / n

    return AMBER if 0.17 < t < 0.27 or 0.73 < t < 0.83 else CREAM if 0.27 < t < 0.295 or 0.705 < t < 0.73 else GRAPHITE


SEG = 56
EDGES = (0.17, 0.27, 0.295, 0.705, 0.73, 0.83)
steps = sorted([i / SEG for i in range(SEG) if min(abs(i / SEG - e) for e in EDGES) > 0.006] + [e + d for e in EDGES for d in (-0.0012, 0.0012)])
tube([oval(2 * math.pi * t) for t in steps], 8, 0.0052, 0.0066, lambda i: band(steps[i], 1), closed=True)

neck = [Vector((0, y, 0)) for y in (0.262, 0.268, 0.274, 0.2795)]
tube(neck, 8, lambda i: (0.0042, 0.0068, 0.0105, 0.0125)[i], lambda i: (0.0042, 0.0052, 0.006, 0.0062)[i], GRAPHITE)

shaft = [Vector((0, 0.128 + 0.138 * i / 8, 0)) for i in range(9)]
tube(shaft, 8, 0.0041, 0.0041, lambda i: AMBER if i in (6, 7) else GRAPHITE)
tube([Vector((0, y, 0)) for y in (0.092, 0.1, 0.116, 0.13, 0.133)], 8, lambda i: (0.0142, 0.0148, 0.0098, 0.0062, 0.0042)[i], lambda i: (0.0128, 0.0134, 0.0092, 0.006, 0.0042)[i], CREAM, cap=True)

turns = 34
grip = [Vector((0, -0.098 + 0.192 * i / turns, 0)) for i in range(turns + 1)]
tube(grip, 8, lambda i: 0.0142 + (0.0013 if i % 3 else -0.0004), lambda i: 0.0125 + (0.0013 if i % 3 else -0.0004), lambda i: tuple(c * (1 if i % 3 else 0.45) for c in WRAP), wear=0.3, turn=0.5)

tube([Vector((0, y, 0)) for y in (-0.118, -0.115, -0.1, -0.094)], 8, lambda i: (0.0145, 0.0178, 0.0178, 0.0152)[i], lambda i: (0.0128, 0.0158, 0.0158, 0.0134)[i], GRAPHITE, cap=True, turn=0.5)
tube([Vector((0, y, 0)) for y in (0.086, 0.088, 0.093, 0.095)], 8, lambda i: (0.0148, 0.0166, 0.0166, 0.0148)[i], lambda i: (0.0132, 0.0149, 0.0149, 0.0132)[i], AMBER, cap=True, turn=0.5)


def cord(a, b, n, lead):
    pts = []

    for i in range(n + 1):
        p = a.lerp(b, i / n)
        p.x = 0.0005 * (1 if (i + lead) % 2 else -1)
        pts.append(p)

    tube(pts, 4, 0.00062, 0.00062, lambda i: tuple(c * (0.7 if i in (0, n) else 1) for c in CORD), wear=0.12)


MAIN = 20
CROSS = 21

for i in range(MAIN):
    z = WIDE * 0.93 * (2 * (i + 0.5) / MAIN - 1)
    h = LONG * span(z / WIDE)
    cord(HEAD + Vector((0, -h, z)), HEAD + Vector((0, h, z)), 2, i)

for i in range(CROSS):
    y = LONG * 0.94 * (2 * (i + 0.5) / CROSS - 1)
    w = WIDE * span(y / LONG)
    cord(HEAD + Vector((0, y, -w)), HEAD + Vector((0, y, w)), 2, i + 1)

me = bpy.data.meshes.new("Racket")
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me)
bm.free()

for p in me.polygons:
    p.use_smooth = True

me.set_sharp_from_angle(angle=math.radians(50))
me.color_attributes.active_color = me.color_attributes["Col"]
me.color_attributes.render_color_index = 0
mat = bpy.data.materials.new("kit")
mat.use_nodes = True

for n in mat.node_tree.nodes:
    if n.type == "BSDF_PRINCIPLED":
        n.inputs["Base Color"].default_value = (1, 1, 1, 1)
        n.inputs["Roughness"].default_value = 0.5

me.materials.append(mat)
ob = bpy.data.objects.new("Racket", me)
bpy.context.scene.collection.objects.link(ob)
print("STATS", k.stats(ob))
k.export(ob, os.path.join(OUT, "Racket.glb"))
ob.rotation_euler = (math.radians(90), 0, 0)
bpy.context.view_layer.update()
k.preview([ob], os.path.join(OUT, "racket_sheet.png"), views=("right", "three_quarter"), res=900)
