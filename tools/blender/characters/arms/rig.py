import os
import sys

import bpy
import numpy as np

SRC, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
SCALE = .0092
WRIST = np.array((20.4, -23.2, -.4))
JOINTS = {
    "index": ((18.2, -34.9, .7), (16.7, -39.2, .03), (15.2, -41.6, -.94), (13.9, -43.5, -1.8)),
    "middle": ((18.6, -34.5, -1.9), (16.5, -38.9, -3.2), (14.8, -41.2, -4.4), (13.1, -42.9, -5.4)),
    "ring": ((18.8, -33.9, -4.3), (16.4, -37.5, -6.0), (14.7, -39.4, -7.1), (12.8, -40.6, -7.9)),
    "pinky": ((18.8, -32.6, -6.2), (16.5, -34.9, -8.1), (14.8, -36.2, -8.8), (13.4, -37.2, -9.3)),
    "thumb": ((17.6, -26.8, 1.6), (14.7, -30.9, 2.7), (12.1, -32.8, 3.64), (10.75, -35.0, 3.8)),
}
ELBOW = (21.0, 4.0, 5.5)
SHOULDER = (20.3, 25.0, 11.0)


def canon(p):
    q = (np.asarray(p, float) - WRIST) * SCALE

    return np.stack((-q[..., 2], -q[..., 1], q[..., 0]), -1)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
ob.data.transform(ob.matrix_world)
ob.parent = None
ob.matrix_world.identity()
me = ob.data
me.calc_loop_triangles()
raw = np.array([v.co[:] for v in me.vertices])
uv = np.array([d.uv[:] for d in me.uv_layers[0].data])
nrm = np.array([n.vector[:] for n in me.corner_normals])
keys, corners, tris = {}, [], []

for t in me.loop_triangles:
    if raw[t.vertices[0], 0] < 0:
        continue

    tri = []

    for v, l in zip(t.vertices, t.loops):
        k = (v, *np.round(uv[l], 6), *np.round(nrm[l], 3))

        if k not in keys:
            keys[k] = len(corners)
            corners.append((v, l))

        tri.append(keys[k])

    tris.append(tri[::-1])

vi = np.array([c[0] for c in corners])
li = np.array([c[1] for c in corners])
P = canon(raw[vi])
N = np.stack((-nrm[li][:, 2], -nrm[li][:, 1], nrm[li][:, 0]), -1)
UV = uv[li]
tris = np.array(tris)
_, first, weld = np.unique(np.round(P / 1e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
weld = weld.ravel()

body = bpy.data.meshes.new("body")
faces = [f for f in weld[tris].tolist() if len(set(f)) == 3]
body.from_pydata((P[first] * 10).tolist(), [], faces)
body.update()
skin = bpy.data.objects.new("body", body)
bpy.context.collection.objects.link(skin)
arm = bpy.data.armatures.new("rig")
rig = bpy.data.objects.new("rig", arm)
bpy.context.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
wrist = np.zeros(3)
names = []


def bone(name, a, b, parent=None):
    e = arm.edit_bones.new(name)
    e.head = np.asarray(a) * 10
    e.tail = np.asarray(b) * 10
    e.parent = parent
    names.append(name)

    return e


fore = bone("forearm", canon(ELBOW), wrist)
bone("upper", canon(ELBOW), canon(SHOULDER), fore)
points = {}

for f, js in JOINTS.items():
    c = canon(np.array(js))
    points[f] = c
    prev = bone("palm_" + f, wrist, c[0], fore)

    for k in range(3):
        prev = bone(f"{f}_{k}", c[k], c[k + 1], prev)

bpy.ops.object.mode_set(mode="OBJECT")
skin.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
W = np.zeros((len(first), len(names)))

for v in body.vertices:
    for g in v.groups:
        W[v.index, names.index(skin.vertex_groups[g.group].name)] = g.weight

print("UNWEIGHTED", int((W.sum(1) < .01).sum()), "of", len(W))
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
nbr = [set() for _ in first]

for f in faces:
    for a, b in ((0, 1), (1, 2), (2, 0)):
        nbr[f[a]].add(f[b])
        nbr[f[b]].add(f[a])

for _ in range(2):
    W = np.array([.6 * W[i] + .4 * W[list(nbr[i])].mean(0) if nbr[i] else W[i] for i in range(len(W))])

np.savez(OUT, P=P, N=N, UV=UV, T=tris, weld=weld, W=W, names=np.array(names), elbow=canon(ELBOW), shoulder=canon(SHOULDER), **{"j_" + k: v for k, v in points.items()})
print("RIG verts", len(P), "welded", len(first), "tris", len(tris))
