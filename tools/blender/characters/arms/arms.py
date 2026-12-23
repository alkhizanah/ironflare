import json
import math
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import armrig as ar

R = os.path.expanduser("~/projects/ironflare/src/client/assets/")
WORK = os.path.expanduser(os.environ.get("WORK", "~/ssd/tmp/crew/hands"))
DEST = os.path.expanduser(os.environ.get("DEST", WORK + "/run/share/ironflare/characters"))
ONLY = [p for p in os.environ.get("POSES", "").split(",") if p]
rig = ar.Rig(WORK + "/rigw/rig.npz")
RAKE = math.radians(16)
GUNS = {
    "Relic": ("Mid_Sturm", 1.04, 1, (0, .042, -.265), .5, (.002, .083, -.550), True),
    "Hornet": ("Mid_Hornet", .68, 1, (0, .038, -.128), .02, (-.002, .042, -.290), True),
    "Tapper": ("Mid_Tapper", 1.12, 1, (-.004, -.008, -.140), .52, (-.004, 0, -.500), False),
    "Liner": ("Mid_Liner", 1.04, 1, (-.004, .028, -.283), .34, (.002, .021, -.603 + .062), False),
    "Nine": ("Mid_Nine", .24, 1, (0, .022, -.024), .33, (0, .022, -.024), False),
    "Buzz": ("Mid_Buzz", .68, -1, (0, .012, -.245), .5, (.002, .040, -.440), False),
    "Scatter": ("Mid_Scatter", 1.1, 1, (.015, .012, -.27), .45, (-.001, .018, -.620), True),
    "Longshot": ("Mid_Longshot", 1.3, 1, (0, 0, -.300), .25, (-.008, .028, -.620), False),
    "Bazooka": ("Mid_Boomer", 1.15, 1, (0, -.0065, -.5318), -.05, (0, -.0065, -.8118 + .14), True),
}


def rx(a):
    return ar.about((1, 0, 0), a)


def rz(a):
    return ar.about((0, 0, 1), a)


def gun_mesh(name):
    file, length, sign, *_ = GUNS[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{R}guns/{file}.glb")
    V, F = [], []
    n = 0

    for o in [o for o in set(bpy.data.objects) - before if o.type == "MESH"]:
        m = o.matrix_world
        o.data.calc_loop_triangles()
        V += [(m @ v.co)[:] for v in o.data.vertices]
        F += [[i + n for i in t.vertices] for t in o.data.loop_triangles]
        n = len(V)

    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)

    V = np.array(V)
    G = np.stack((V[:, 0], V[:, 2], -V[:, 1]), 1)
    c = (G.min(0) + G.max(0)) / 2
    s = length * .85 / (G[:, 0].max() - G[:, 0].min())
    G = G - c
    out = np.stack((G[:, 2] * sign * s, G[:, 0] * sign * s + length * .42, G[:, 1] * s), 1)

    return out, np.array(F)


CORE = np.array((0, 0, .024))


def rolled(V, roll):
    return ((V - CORE) @ ar.about((0, -1, 0), roll) + CORE) @ rz(-.095)


def in_hand(name, kind, left, roll=0.0):
    V, F = gun_mesh(name)
    _, _, _, grip, rake, fore, slim = GUNS[name]
    o = grip if kind == "grip" else fore
    o = np.array((o[0], -o[2], o[1]))
    V = (V - o) @ rx(RAKE - rake) if kind == "grip" else rolled(V - o, roll)

    if left:
        V = V * np.array((-1, 1, 1))
        F = F[:, ::-1]

    return V, F


class Gun:
    def __init__(self, V, F):
        self.V, self.F = V, F
        self.tree = BVHTree.FromPolygons([Vector(p) for p in V], F.tolist())

    def near(self, p):
        q = Vector(p)
        d = self.tree.find_nearest(q)[3]

        if d > .03:
            return d

        walls = sum(self.tree.ray_cast(q, Vector(w), .055)[0] is not None for w in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)))

        return -d if walls > 2 else d

    def capsule(self, a, b, r0, r1):
        return min(self.near(a + (b - a) * t) - (r0 + (r1 - r0) * t) for t in (.15, .4, .65, .9))


def oriented(f, dorsal, bend, side=0.0):
    f = ar.unit(f)
    d = ar.unit(np.asarray(dorsal, float) - f * (np.asarray(dorsal) @ f))
    y = -f * math.cos(bend) + d * math.sin(bend)
    z = d * math.cos(bend) + f * math.sin(bend)
    r = ar.frame(y, z)

    return ar.about(r[:, 2], side) @ r


def close(pose, gun, f, splay, start, limit, press=.0015, order=(0, 1, 2), step=.02, couple=.55):
    a = [splay, *start]
    rad = ar.RADIUS[f]

    def free(k0):
        c = rig.chain(pose, f, a)

        return all(gun.capsule(c[k], c[k + 1], rad[k], rad[min(k + 1, 2)]) >= -press for k in range(k0, 3))

    for k in order:
        while a[k + 1] < limit[k]:
            keep = list(a)
            a[k + 1] += step

            if k == 1:
                a[3] = min(limit[2], max(a[3], start[2] + (a[2] - start[1]) * couple))

            if not free(k):
                a[:] = keep
                break

    pose.a[f] = a


def export(pose, path, occluders=()):
    P, N = rig.skin(pose)
    turn = np.where(rig.lining < 1, .8, 0)[:, None]
    N = N * (1 - turn) - pose.rot[:, 1] * turn
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    T = shown()

    if pose.left:
        P, N, T = ar.mirror(P), ar.mirror(N), T[:, ::-1]

    used = np.unique(T)
    remap = np.full(len(P), -1)
    remap[used] = np.arange(len(used))
    T = remap[T]
    P, N, UV, soft = P[used], N[used], rig.UV[used], sleeve()[used]
    ao = shade(P, N, T, [(ar.mirror(v), f[:, ::-1]) if pose.left else (v, f) for v, f in occluders])
    ao = np.minimum(ao, rig.lining[used])
    g = lambda v: np.stack((v[:, 0], v[:, 2], -v[:, 1]), 1).astype("<f4")
    c = np.zeros((len(P), 4), np.uint8)
    c[:, :3] = np.round(np.clip(ao, 0, 1) * 255).astype(np.uint8)[:, None]
    soft = np.where(rig.lining[used] < 1, 1, soft)
    c[:, 3] = np.round((GLOVE_ROUGH + (CLOTH_ROUGH - GLOVE_ROUGH) * soft) * 255)
    blocks = [g(P).tobytes(), g(N).tobytes(), np.stack((UV[:, 0], 1 - UV[:, 1]), 1).astype("<f4").tobytes(), c.tobytes(), T.astype("<u2").tobytes()]
    views, blob = [], b""

    for i, b in enumerate(blocks):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(b), "target": 34963 if i == 4 else 34962})
        blob += b + b"\0" * (-len(b) % 4)

    n = len(P)
    q = g(P)
    doc = {
        "asset": {"version": "2.0", "generator": "Ironflare arms", "extras": {"source": "Fps arms by DJMaesen, CC BY 4.0"}},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "vmhand_" + pose.name}],
        "materials": [{"name": "vmhand", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": .8}}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3}, "indices": 4, "material": 0}]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": q.min(0).tolist(), "max": q.max(0).tolist()},
            {"bufferView": 1, "componentType": 5126, "count": n, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": n, "type": "VEC2"},
            {"bufferView": 3, "componentType": 5121, "normalized": True, "count": n, "type": "VEC4"},
            {"bufferView": 4, "componentType": 5123, "count": T.size, "type": "SCALAR"},
        ],
        "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    j = json.dumps(doc, separators=(",", ":")).encode()
    j += b" " * (-len(j) % 4)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(blob), 0x004E4942) + blob)
    w = pose.wrist * (np.array((-1, 1, 1)) if pose.left else 1)
    f = ar.unit(pose.forearm) * (np.array((-1, 1, 1)) if pose.left else 1)
    s = -pose.rot[:, 0] * (np.array((-1, 1, 1)) if pose.left else 1)
    y = pose.rot[:, 1] * (np.array((-1, 1, 1)) if pose.left else 1)
    v = lambda p: ".{ .x = %.4f, .y = %.4f, .z = %.4f }" % (p[0], p[2], -p[1])
    print("BIND", pose.name, ".{ .joint = %s, .axis = %s, .seam = %s }," % (v(w), v(f), v(s)), "FINGERS", v(y))
    q = lambda p: "%.5f %.5f %.5f" % (p[0], p[2], -p[1])
    book = os.path.dirname(path) + "/vmbinds.txt"
    lines = [x for x in (open(book).read().split("\n") if os.path.exists(book) else []) if x and not x.startswith(pose.name + " ")]
    open(book, "w").write("\n".join([*lines, f"{pose.name} {q(w)} {q(f)} {q(s)}"]) + "\n")
    print("EXPORTED", pose.name, "tris", len(T), "verts", n, "bytes", os.path.getsize(path))


GLOVE_ROUGH = .52
CLOTH_ROUGH = .92
_kind = {}


def texture():
    from PIL import Image

    return np.asarray(Image.open(os.path.expanduser("~/ssd/ironflare/arms/bumstrum_arms/gltf/textures/material_baseColor.png")).convert("RGB"), np.float32)


def classes():
    if "t" not in _kind:
        z = np.load(WORK + "/rigw/kind.npz")
        _kind["t"], _kind["v"] = z["tri"], z["vert"]

    return _kind


def shown():
    return np.load(WORK + "/rigw/slim.npz")["T"]


def sleeve():
    return (classes()["v"] == 1).astype(np.float32)


def shade(P, N, T, occluders, rays=96, reach=.055):
    V, F = [Vector(p) for p in P], T.tolist()

    for v, f in occluders:
        b = len(V)
        V += [Vector(p) for p in v]
        F += (f + b).tolist()

    tree = BVHTree.FromPolygons(V, F)
    rng = np.random.default_rng(3)
    d = rng.normal(size=(rays, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    _, first, weld = np.unique(np.round(P / 1e-5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    weld = weld.ravel()
    M = np.zeros((len(first), 3))
    np.add.at(M, weld, N)
    out = np.zeros(len(first))

    for i, k in enumerate(first):
        n = ar.unit(M[i]) if np.linalg.norm(M[i]) > 1e-6 else N[k]
        o = Vector(P[k] + n * .0012)
        s = 0.0

        for q in d:
            e = ar.unit(q * .999 + n)
            hit = tree.ray_cast(o, Vector(e), reach)
            s += 1.0 if hit[0] is None else (hit[3] / reach) ** .7 * .8

        out[i] = s / rays

    return (.34 + .66 * out ** .9)[weld]


def preview(pose, gun, tag, views=None):
    s = bpy.context.scene

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)

    s.render.engine = "BLENDER_WORKBENCH"
    s.render.resolution_x, s.render.resolution_y = 620, 520
    s.display.shading.light = "STUDIO"
    s.display.shading.color_type = "MATERIAL"
    s.display.shading.show_cavity = True
    P, N = rig.skin(pose)
    flip = np.array((-1, 1, 1)) if pose.left else np.ones(3)

    for n, v, f, col in (("hand", P, shown(), (.62, .42, .30, 1)), ("gun", gun.V, gun.F, (.45, .47, .5, 1))):
        me = bpy.data.meshes.new(n)
        me.from_pydata((v * flip).tolist(), [], (f[:, ::-1] if pose.left else f).tolist())
        me.update()
        mat = bpy.data.materials.new(n)
        mat.diffuse_color = col
        me.materials.append(mat)
        o = bpy.data.objects.new(n, me)
        bpy.context.collection.objects.link(o)

        if n == "hand":
            for p in me.polygons:
                p.use_smooth = True

    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.clip_start = .005
    cam.data.lens = 45
    bpy.context.collection.objects.link(cam)
    s.camera = cam
    c = Vector((0, .03, .0))

    for n, d in (views or {"rear": (-.18, -.55, .28), "left": (-.6, .02, .02), "right": (.6, .05, .02), "under": (-.12, .15, -.6)}).items():
        d = Vector(d)
        cam.location = c + d
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = f"{WORK}/out/p_{tag}_{n}.png"
        bpy.ops.render.render(write_still=True)


def report(pose, gun):
    P, _ = rig.skin(pose)
    dom = np.array(rig.names)[rig.W.argmax(1)]
    row = {}

    for f in ar.DIGITS:
        p = P[[d.startswith(f + "_") for d in dom]]
        depth = [gun.near(q) for q in p]
        row[f] = round(min(depth) * 1000, 1)

    print("POSE", pose.name, {f: [np.round(np.ravel(np.hstack(x)), 2).tolist() for x in [pose.a[f]]][0] for f in ar.DIGITS}, "nearest mm", row)
