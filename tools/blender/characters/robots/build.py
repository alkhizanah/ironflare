import importlib
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

argv = sys.argv[sys.argv.index("--") + 1 :]
NAME, OUT = argv[:2]
SIZE = int(os.environ.get("SIZE", "2048"))
SAMPLES = int(os.environ.get("SAMPLES", "48"))
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
model = importlib.import_module(NAME)
k = kit.Kit(NAME)
model.build(k)
index = {p["name"]: i for i, p in enumerate(k.parts)}
SPREAD = getattr(model, "SPREAD", (0, 0))
obs = [kit.finish(p) for p in k.parts]


def only(o, more=()):
    bpy.ops.object.select_all(action="DESELECT")

    for x in (o, *more):
        x.select_set(True)

    bpy.context.view_layer.objects.active = o


for i, ob in enumerate(obs):
    only(ob)

    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)

    a = ob.data.attributes.new("part", "INT", "FACE")
    a.data.foreach_set("value", [i] * len(ob.data.polygons))

only(obs[0], obs[1:])
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0.0, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
bpy.ops.object.mode_set(mode="OBJECT")

for i, ob in enumerate(obs):
    dense = k.parts[i]["dense"]
    uv = ob.data.uv_layers.active.data
    co = np.zeros(len(uv) * 2)
    uv.foreach_get("uv", co)
    P = np.array([q.co for q in ob.data.vertices])
    a3 = au = 0.0
    co = co.reshape(-1, 2)

    for p in ob.data.polygons:
        a3 += p.area
        L = co[list(p.loop_indices)]
        x, y = L[:, 0], L[:, 1]
        au += abs((x * np.roll(y, -1) - y * np.roll(x, -1)).sum()) / 2

    co *= math.sqrt(a3 / max(au, 1e-12)) * dense
    uv.foreach_set("uv", co.ravel())

only(obs[0], obs[1:])
bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
body.name = "low"
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.0022, shape_method="CONCAVE")
bpy.ops.mesh.quads_convert_to_tris(quad_method="BEAUTY", ngon_method="BEAUTY")
bpy.ops.object.mode_set(mode="OBJECT")
me = body.data
nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
P = np.zeros(nv * 3)
me.vertices.foreach_get("co", P)
P = P.reshape(-1, 3)[:, [0, 2, 1]] * (1, 1, -1)
corner = np.zeros(nl, np.int64)
me.loops.foreach_get("vertex_index", corner)
nrm = np.zeros(nl * 3)
me.corner_normals.foreach_get("vector", nrm)
nrm = nrm.reshape(-1, 3)[:, [0, 2, 1]] * (1, 1, -1)
uv = np.zeros(nl * 2)
me.uv_layers.active.data.foreach_get("uv", uv)
uv = uv.reshape(-1, 2)
part = np.zeros(nf, np.int64)
me.attributes["part"].data.foreach_get("value", part)
src = np.zeros(nv, np.int64)
me.attributes["src"].data.foreach_get("value", src)
tri = corner.reshape(-1, 3)
owner = np.zeros(nv, np.int64)
owner[tri.ravel()] = np.repeat(part, 3)
card = P.copy()

W = np.zeros((nv, 2))
B = np.zeros((nv, 2), np.int64)
names = list(kit.JOINT)

for i in range(nv):
    p = k.parts[owner[i]]

    if "card" in p:
        card[i] = p["card"][src[i]]

    if p["weights"]:
        a, b, t = p["weights"][src[i]]
        B[i] = names.index(a), names.index(b)
        W[i] = 1 - t, t
    else:
        B[i] = names.index(p["bone"]), 0
        W[i] = 1, 0

twice = np.array([p["mirror"] for p in k.parts])
print("TRIS", nf, "with mirror", nf + twice[part].sum(), "parts", len(k.parts))
tally = {}

for i, p in enumerate(k.parts):
    tally[p["name"]] = int((part == i).sum() * (2 if p["mirror"] else 1))

print("HEAVIEST", sorted(tally.items(), key=lambda x: -x[1])[:25])


def spin(points, at, angle):
    c, s = math.cos(angle), math.sin(angle)
    q = points - at

    return np.stack((q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c, q[:, 2]), 1) + at


arms = {i for i, n in enumerate(names) if n.startswith(("DEF-upper_arm", "DEF-forearm", "DEF-hand", "DEF-f_", "DEF-thumb"))}
legs = {i for i, n in enumerate(names) if n.startswith(("DEF-thigh", "DEF-shin", "DEF-foot", "DEF-toe"))}
Q = P.copy()
main = B[np.arange(nv), W.argmax(1)]
sel = np.isin(main, list(arms))
Q[sel] = spin(Q[sel], np.array(kit.JOINT[kit.UA]), math.radians(-62)) + (SPREAD[0], 0, 0)
sel = np.isin(main, list(legs))
Q[sel] = spin(Q[sel], np.array(kit.JOINT[kit.TH]), math.radians(5)) + (SPREAD[1], 0, 0)
co = np.stack((Q[:, 0], -Q[:, 2], Q[:, 1]), 1)
me.vertices.foreach_set("co", co.ravel())
me.update()
other = body.copy()
other.data = me.copy()
other.scale.x = -1
bm = bmesh.new()
bm.from_mesh(other.data)
bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[f for f in bm.faces if not twice[part[f.index]]], context="FACES")
bm.to_mesh(other.data)
bm.free()
bpy.context.scene.collection.objects.link(other)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = False
sc.render.threads_mode = "FIXED"
sc.render.threads = 6
sc.world = bpy.data.worlds.new("w")
sc.world.light_settings.distance = 0.22
floor = bpy.data.meshes.new("floor")
low = getattr(model, "FLOOR", -0.02)
floor.from_pydata([(-2, -2, low), (2, -2, low), (2, 2, low), (-2, 2, low)], [], [(0, 1, 2, 3)])
sc.collection.objects.link(bpy.data.objects.new("floor", floor))
img = bpy.data.images.new("ao", SIZE, SIZE, float_buffer=True)
mat = bpy.data.materials.new("m")
mat.use_nodes = True
node = mat.node_tree.nodes.new("ShaderNodeTexImage")
node.image = img
mat.node_tree.nodes.active = node
me.materials.clear()
me.materials.append(mat)

for p in me.polygons:
    p.material_index = 0

only(body)
bpy.ops.object.bake(type="AO", margin=0, use_clear=True)
ao = np.zeros(SIZE * SIZE * 4, np.float32)
img.pixels.foreach_get(ao)
ao = ao.reshape(SIZE, SIZE, 4)[::-1, :, 0]
edges = np.array([(i, *e) for i, p in enumerate(k.parts) for e in p["edges"]])
np.savez(os.path.join(OUT, NAME + ".npz"), P=P, card=card, tri=tri, nrm=nrm, uv=uv, part=part, B=B, W=W, ao=ao.astype(np.float16), twice=twice, names=np.array(names), edges=edges, mats=np.array([p["mat"] for p in k.parts]))
meta = dict(parts=[{q: p[q] for q in ("name", "bone", "mat", "wear", "line", "dirt", "glow", "mirror")} for p in k.parts], decals=[dict(d, part=index[d["part"]]) for d in k.decals], spread=SPREAD, look=getattr(model, "LOOK", {}))
json.dump(meta, open(os.path.join(OUT, NAME + ".json"), "w"))
print("BUILT", NAME)
