import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit"))

import bmesh
import bpy
import dfkit as k
import numpy as np
from mathutils import Vector

SRC = os.environ["SRC"]
OUT = os.environ["OUT"]
TRIS = int(os.environ.get("TRIS", "12000"))
LENGTH = float(os.environ.get("LENGTH", "4.29"))
PALETTE = {
    "paint": (0.86, 0.85, 0.83),
    "panel": (0.17, 0.17, 0.18),
    "glass": (0.24, 0.27, 0.31),
    "red": (0.7, 0.21, 0.17),
    "amber": (0.82, 0.46, 0.16),
    "rim": (0.45, 0.46, 0.48),
    "tyre": (0.11, 0.11, 0.12),
}


def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    return ob


def texture(ob):
    for mat in ob.data.materials:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                img = n.image
                w, h = img.size
                px = np.empty(w * h * 4, dtype=np.float32)
                img.pixels.foreach_get(px)

                im = px.reshape(h, w, 4)[:, :, :3]
                r = int(os.environ.get("BLUR", "0"))

                if r > 0:
                    pad = np.pad(im, ((r + 1, r), (r + 1, r), (0, 0)), mode="edge")
                    c = pad.cumsum(0).cumsum(1)
                    k2 = 2 * r + 1
                    im = (c[k2:, k2:] - c[:-k2, k2:] - c[k2:, :-k2] + c[:-k2, :-k2]) / (k2 * k2)

                return im, w, h

    raise SystemExit("no texture")


def orient(ob):
    co = np.array([v.co[:] for v in ob.data.vertices])
    span = co.max(0) - co.min(0)
    axis = int(np.argmax(span[:2]))

    if axis == 0:
        for v in ob.data.vertices:
            v.co = Vector((v.co.y, -v.co.x, v.co.z))

    co = np.array([v.co[:] for v in ob.data.vertices])
    lo, hi = co.min(0), co.max(0)
    s = LENGTH / (hi[1] - lo[1])
    shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))

    for v in ob.data.vertices:
        v.co = (v.co + shift) * s

    ob.data.update()


def sample_faces(ob, tex):
    pix, w, h = tex
    me = ob.data
    uv = me.uv_layers.active.data
    cols = []

    for poly in me.polygons:
        acc = np.zeros(3)

        for li in poly.loop_indices:
            u, v = uv[li].uv
            acc += pix[min(h - 1, max(0, int(v * h))), min(w - 1, max(0, int(u * w)))]

        c = acc / len(poly.loop_indices)
        cols.append(c)

    return np.array(cols)


def to_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, 1), 1 / 2.4) - 0.055)


def classify(c, n, z):
    r, g, b = c
    mx, mn = max(c), min(c)
    lum = (r + g + b) / 3
    sat = (mx - mn) / max(mx, 1e-3)

    if sat > 0.4 and r > 0.35 and g < r * 0.55:
        return "red"

    if sat > 0.4 and r > 0.45 and g >= r * 0.55 and b < g * 0.75:
        return "amber"

    if lum > 0.55:
        return "paint"

    if lum > 0.3 and b > r + 0.03:
        return "glass" if z > 0.6 else "rim"

    if lum > 0.3:
        return "rim" if z < 0.75 else "paint"

    return "panel"


def absorb(names, nb, minimum):
    for _ in range(3):
        seen = [False] * len(names)
        changed = 0

        for i in range(len(names)):
            if seen[i]:
                continue

            comp = [i]
            seen[i] = True
            stack = [i]

            while stack:
                f = stack.pop()

                for j in nb[f]:
                    if not seen[j] and names[j] == names[i]:
                        seen[j] = True
                        comp.append(j)
                        stack.append(j)

            if len(comp) < minimum and names[i] not in ("red", "amber"):
                inside = set(comp)
                border = [names[j] for f in comp for j in nb[f] if j not in inside]

                if border:
                    top = max(set(border), key=border.count)

                    for f in comp:
                        names[f] = top

                    changed += 1

        if not changed:
            break

    return names


def main():
    ob = load()
    tex = texture(ob)
    orient(ob)
    width = float(os.environ.get("WIDTH", "0"))

    if width > 0:
        co = np.array([v.co[:] for v in ob.data.vertices])
        sx = width / (co[:, 0].max() - co[:, 0].min())

        for v in ob.data.vertices:
            v.co.x *= sx

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")
    raw = to_srgb(sample_faces(ob, tex))
    me = ob.data
    names = []

    for poly, c in zip(me.polygons, raw):
        names.append(classify(c, poly.normal, poly.center.z))

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    nb = [list({g.index for v in f.verts for g in v.link_faces if g.index != f.index}) for f in bm.faces]
    bm.free()

    for _ in range(int(os.environ.get("MAJ", "1"))):
        new = list(names)

        for i, ns in enumerate(nb):
            if len(ns) >= 2:
                votes = [names[j] for j in ns]
                top = max(set(votes), key=votes.count)

                if votes.count(top) >= len(votes) * float(os.environ.get("MAJT", "0.6")) and top != names[i]:
                    new[i] = top

        names = new

    for minimum in (int(v) for v in os.environ.get("MINREG", "15 40 100 200").split()):
        names = absorb(names, nb, minimum)

    for a in list(me.color_attributes):
        me.color_attributes.remove(a)

    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")

    for poly, nm in zip(me.polygons, names):
        rgb = PALETTE[nm]

        for li in poly.loop_indices:
            col.data[li].color = (rgb[0] ** 2.2, rgb[1] ** 2.2, rgb[2] ** 2.2, 1)

        poly.use_smooth = False

    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0

    for uvl in list(me.uv_layers):
        me.uv_layers.remove(uvl)

    me.materials.clear()
    me.materials.append(bpy.data.materials.new("kit"))
    ob.name = "body"
    os.makedirs(OUT, exist_ok=True)
    k.export(ob, os.path.join(OUT, os.environ.get("NAME", "dense") + ".glb"))
    k.VIEWS["hero"] = (-0.75, -1.0, 0.45)
    k.VIEWS["side"] = (-1, 0, 0.08)
    k.VIEWS["rear"] = (0.8, 1, 0.4)
    k.VIEWS["fr"] = (0, -1, 0.2)
    k.preview([ob], os.path.join(OUT, "facet.png"), views=("hero", "side", "rear", "fr"), res=720)
    print("STATS", json.dumps({"tris": k.stats(ob)["tris"], "dims": k.stats(ob)["dims_m"], "labels": {n: names.count(n) for n in PALETTE}}))


main()
