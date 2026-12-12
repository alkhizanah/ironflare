import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kit"))

import dfkit as k
import numpy as np

SRC = os.environ["SRC"]
IMG = os.environ["IMG"]
OUT = os.environ["OUT"]
LENGTH = float(os.environ.get("LENGTH", "4.29"))
TRIS = int(os.environ.get("TRIS", "14000"))
SIDE = float(os.environ.get("SIDE", "1"))

PALETTE = {
    "paint": (0.86, 0.85, 0.83),
    "panel": (0.16, 0.16, 0.17),
    "glass": (0.24, 0.27, 0.31),
    "red": (0.66, 0.2, 0.17),
    "amber": (0.82, 0.46, 0.16),
    "grey": (0.45, 0.46, 0.48),
    "tyre": (0.12, 0.12, 0.13),
    "lamp": (0.78, 0.8, 0.82),
}

AXLES = (-1.2, 1.55)
WHEEL_R = 0.34


def rule(c, n, top):
    x, y, z = abs(c.x), c.y, c.z

    for ay in AXLES:
        d = math.hypot(y - ay, z - WHEEL_R)

        if d < WHEEL_R * 1.02 and x > 0.68:
            if d < WHEEL_R * 0.62 and abs(n.x) > 0.5:
                return "grey"

            return "tyre"

    if n.z < -0.5:
        return "panel"

    if x > 0.88 and -0.75 < y < -0.35 and 0.75 < z < 1.0:
        return "panel"

    if y < -1.82 and 0.3 < z < 0.4 and 0.5 < x < 0.85:
        return "amber"

    if y < -1.7 and z < 0.3:
        return "panel"

    if -2.0 < y < -1.4 and x > 0.42 and z > 0.42 and (n.z > 0.15 or n.y < -0.3):
        cx = 0.62 + (y + 1.7) * 0.15
        for lx in (cx - 0.11, cx + 0.11):
            if math.hypot(x - lx, y + 1.72 + (lx - cx) * 0.35) < 0.075:
                return "lamp"

        return "panel"

    if n.z > 0.45 and -1.88 < y < -1.0:
        t = (y + 1.88) / 0.88

        if x < 0.19 + 0.3 * t:
            return "panel"

    if -1.0 < y < -0.25 and z > 0.74 and n.y < -0.25 and n.z < 0.92 and x < 0.8:
        return "glass"

    if -0.75 < y < 0.95 and abs(n.x) > 0.4 and 0.8 < z < top - 0.06:
        return "glass"

    if -0.4 < y < -0.12 and x < 0.16 and z > top - 0.03:
        return "panel"

    if abs(n.x) > 0.45 and -0.3 < y < 1.5:
        u = (y + 0.3) / 1.8
        lo = 0.24 + 0.3 * u
        hi = 0.56 + 0.3 * u

        if lo - 0.035 < z < lo:
            return "red"

        if lo <= z < hi and (y > -0.3 + (hi - z) * 0.9):
            return "panel"

    if n.y > 0.5 and 0.3 < z < 0.78:
        return "panel"

    return "paint"


def paint_rules(ob):
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices])
    bins = np.round((co[:, 1] + 2.2) / 0.1).astype(int)
    tops = {b: co[bins == b, 2].max() for b in np.unique(bins)}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    nrm = np.array([f.normal[:] for f in bm.faces])
    area = np.array([f.calc_area() for f in bm.faces])
    nb = [[g.index for v in f.verts for g in v.link_faces] for f in bm.faces]

    for _ in range(int(os.environ.get("NSMOOTH", "3"))):
        nrm = np.array([(nrm[n] * area[n, None]).sum(0) for n in nb])
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9

    labels = {}

    for f in bm.faces:
        c = f.calc_center_median()
        b = int(round((c.y + 2.2) / 0.1))
        labels[f.index] = rule(c, Vector(nrm[f.index]), tops.get(b, 1.1))

    for _ in range(int(os.environ.get("MAJ", "2"))):
        new = {}

        for f in bm.faces:
            near = [labels[i] for i in nb[f.index]]
            top = max(set(near), key=near.count)
            new[f.index] = top if near.count(top) > len(near) * 0.6 else labels[f.index]

        labels = new

    bm.free()

    return labels


def apply(ob, labels):
    me = ob.data

    for a in list(me.color_attributes):
        me.color_attributes.remove(a)

    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")

    for poly in me.polygons:
        rgb = PALETTE[labels[poly.index]]

        for li in poly.loop_indices:
            col.data[li].color = (rgb[0] ** 2.2, rgb[1] ** 2.2, rgb[2] ** 2.2, 1)

        poly.use_smooth = False

    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0


def load_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.context.view_layer.objects.active = obs[0]

    for o in obs:
        o.select_set(True)

    if len(obs) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    return ob


def strip_floor(ob):
    me = ob.data
    co = np.array([v.co[:] for v in me.vertices])
    edge = np.abs(co[:, 0]) > np.abs(co[:, 0]).max() * 0.97
    top = co[edge, 2].max()
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = [v for v in bm.verts if v.co.z <= top + 0.003]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()


def keep_largest(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen = set()
    parts = []

    for f in bm.faces:
        if f.index in seen:
            continue

        stack = [f]
        part = []
        seen.add(f.index)

        while stack:
            g = stack.pop()
            part.append(g)

            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)

        parts.append(part)

    parts.sort(key=len, reverse=True)
    small = [f for p in parts[1:] if len(p) < 200 for f in p]
    bmesh.ops.delete(bm, geom=small, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def normalize(ob):
    co = np.array([v.co[:] for v in ob.data.vertices])
    lo, hi = co.min(0), co.max(0)
    s = LENGTH / (hi[1] - lo[1])
    shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))

    for v in ob.data.vertices:
        v.co = (v.co + shift) * s

    ob.data.update()


def decimate(ob):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    m = ob.modifiers.new("dec", "DECIMATE")
    m.ratio = min(1.0, TRIS / max(tris, 1))
    m.use_symmetry = True
    m.symmetry_axis = "X"
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.object.mode_set(mode="OBJECT")


def image():
    img = bpy.data.images.load(IMG)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)

    return px.reshape(h, w, 4)[::-1, :, :3].copy(), w, h


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, 1), 1 / 2.4) - 0.055)


def profile(pix):
    lum = pix.mean(2)
    sat = pix.max(2) - pix.min(2)
    bright = (lum > 0.62) & (sat < 0.12)
    h, w = bright.shape
    cols = np.where(bright.any(0))[0]
    x0, x1 = cols.min(), cols.max()
    top = np.full(w, np.nan)

    for x in range(x0, x1 + 1):
        r = np.where(bright[:, x])[0]

        if len(r):
            top[x] = r.min()

    return x0, x1, top


def camera(az, el, dist, centre):
    d = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    eye = centre + d * dist
    fwd = (centre - eye).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    up = right.cross(fwd)

    return eye, fwd, right, up


def project(pts, cam, lens):
    eye, fwd, right, up = cam
    rel = pts - np.array(eye)
    z = rel @ np.array(fwd)
    x = (rel @ np.array(right)) / z * lens
    y = -(rel @ np.array(up)) / z * lens

    return x, y, z


def fit(verts, pix):
    x0, x1, top = profile(pix)
    centre = Vector((0, 0, 0.45))
    best = None
    xs = np.arange(x0, x1 + 1)
    img_top = top[x0:x1 + 1]
    ok = ~np.isnan(img_top)

    for lens in (1.4, 2.0, 2.8):
        for az in np.radians(np.arange(5, 85, 2.5)):
            for el in np.radians(np.arange(4, 40, 2)):
                cam = camera(SIDE * az, el, 9.0, centre)
                px, py, _ = project(verts, cam, lens)
                s = (x1 - x0) / (px.max() - px.min())
                u = (px - px.min()) * s + x0
                bins = np.clip(np.round(u).astype(int) - x0, 0, len(xs) - 1)
                pt = np.full(len(xs), np.inf)
                np.minimum.at(pt, bins, py * s)
                good = ok & np.isfinite(pt)

                if good.sum() < len(xs) * 0.5:
                    continue

                ty = np.median(img_top[good] - pt[good])
                err = np.mean(np.abs(img_top[good] - pt[good] - ty))

                if best is None or err < best[0]:
                    best = (err, lens, az, el, s, x0 - px.min() * s, ty)

    return best, centre


def classify(c):
    r, g, b = c
    mx, mn = max(c), min(c)
    lum = (r + g + b) / 3
    sat = (mx - mn) / max(mx, 1e-3)

    if sat > 0.45 and r > 0.35 and g < r * 0.55:
        return "red"

    if sat > 0.45 and r > 0.45 and g >= r * 0.55 and b < g * 0.7:
        return "amber"

    if lum > 0.5:
        return "paint"

    if lum > 0.2 and b > r + 0.02:
        return "glass"

    if lum > 0.36:
        return "paint"

    return "panel"


def paint(ob, pix, w, h, best, centre):
    err, lens, az, el, s, tx, ty = best
    cam = camera(SIDE * az, el, 9.0, centre)
    eye = cam[0]
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    labels = {}
    names = list(PALETTE)
    pal = np.array([PALETTE[n] for n in names])
    img = srgb(pix)

    for f in bm.faces:
        c = f.calc_center_median()
        votes = []

        for p in (c, Vector((-c.x, c.y, c.z))):
            ray = p - eye
            dist = ray.length
            hit = tree.ray_cast(eye, ray.normalized(), dist + 0.01)

            if hit[0] is None or (hit[0] - p).length > 0.03:
                continue

            px, py, _ = project(np.array([p[:]]), cam, lens)
            u = int(px[0] * s + tx)
            v = int(py[0] * s + ty)

            if 1 <= u < w - 1 and 1 <= v < h - 1:
                votes.append(img[v - 1:v + 2, u - 1:u + 2].reshape(-1, 3).mean(0))

        if votes:
            col = np.mean(votes, 0)
            labels[f.index] = classify(col)

    for _ in range(40):
        todo = [f for f in bm.faces if f.index not in labels]

        if not todo:
            break

        for f in todo:
            near = [labels[g.index] for e in f.edges for g in e.link_faces if g.index in labels]

            if near:
                labels[f.index] = max(set(near), key=near.count)

    for f in bm.faces:
        labels.setdefault(f.index, "paint")

    bm.free()
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")

    for poly in me.polygons:
        rgb = PALETTE[labels[poly.index]]

        for li in poly.loop_indices:
            col.data[li].color = (rgb[0] ** 2.2, rgb[1] ** 2.2, rgb[2] ** 2.2, 1)

        poly.use_smooth = False

    me.color_attributes.active_color = col
    me.color_attributes.render_color_index = 0
    counts = {n: sum(1 for v in labels.values() if v == n) for n in names}

    return counts


def main():
    mode = os.environ.get("MODE", "prep")

    if mode == "prep":
        ob = load_mesh()
        strip_floor(ob)
        keep_largest(ob)
        normalize(ob)
        decimate(ob)
        os.makedirs(OUT, exist_ok=True)
        verts = np.array([v.co[:] for v in ob.data.vertices], dtype=np.float32)
        faces = np.array([p.vertices[:] for p in ob.data.polygons], dtype=np.int32)
        np.save(os.path.join(OUT, "verts.npy"), verts)
        np.save(os.path.join(OUT, "faces.npy"), faces)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "prep.blend"))
        print("PREP", len(verts), len(faces))

        return

    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "prep.blend"))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    labels = paint_rules(ob)
    apply(ob, labels)
    counts = {n: sum(1 for v in labels.values() if v == n) for n in PALETTE}
    best = (0, 0, math.radians(40), math.radians(18))
    ob.name = "body"
    me = ob.data
    me.materials.clear()
    me.materials.append(bpy.data.materials.new("kit"))
    k.export(ob, os.path.join(OUT, "body.glb"))
    k.VIEWS["hero"] = (SIDE * math.sin(best[2]), -math.cos(best[2]), math.tan(best[3]))
    k.VIEWS["side"] = (1, 0, 0.05)
    k.VIEWS["rear"] = (-0.7, 1, 0.35)
    k.preview([ob], os.path.join(OUT, "painted.png"), views=("hero", "side", "rear", "front"), res=720)
    print("STATS", json.dumps({"tris": k.stats(ob)["tris"], "dims": k.stats(ob)["dims_m"], "labels": counts}))


main()
