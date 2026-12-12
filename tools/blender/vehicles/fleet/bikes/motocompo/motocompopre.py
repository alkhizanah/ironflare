import math

import bpy
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
FRONT = (35.75, 11.0)
REAR = (-18.45, 10.85)
RADIUS = 10.9


def world(o):
    m = np.array(o.matrix_world)
    co = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    return co @ m[:3, :3].T + m[:3, 3]


def image_array(img):
    w, h = img.size
    px = np.empty(w * h * img.channels, np.float32)
    img.pixels.foreach_get(px)

    return px.reshape(h, w, img.channels)


def new_image(name, values):
    h, w = values.shape
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    flat = np.ones((h, w, 4), np.float32)
    flat[..., :3] = values[..., None]
    img.pixels.foreach_set(flat.ravel())
    img.pack()

    return img


def base_image(m):
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and "baseColor" in n.image.name:
            return n

    return None


def surface(m, rough, metal):
    nt = m.node_tree
    b = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    src = base_image(m).inputs["Vector"].links[0].from_socket if base_image(m).inputs["Vector"].links else None

    for socket, values, label in ((b.inputs["Roughness"], rough, "rough"), (b.inputs["Metallic"], metal, "metal")):
        for link in list(socket.links):
            nt.links.remove(link)

        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = new_image(f"{m.name}_{label}", values)
        tex.interpolation = "Closest"

        if src is not None:
            nt.links.new(src, tex.inputs["Vector"])

        nt.links.new(tex.outputs["Color"], socket)

    for name in ("Coat Weight", "Coat Roughness"):
        if name in b.inputs:
            for link in list(b.inputs[name].links):
                nt.links.remove(link)

    if "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = 0.0


def rect(h, w, x0, y0, x1, y1):
    sel = np.zeros((h, w), bool)
    sel[h - y1 : h - y0, x0:x1] = True

    return sel


paint = bpy.data.materials["standard"]
base = base_image(paint)
px = image_array(base.image)[..., :3]
h, w = px.shape[:2]
sx, sy = w / 512, h / 1024
lum = px @ np.array([0.2126, 0.7152, 0.0722], np.float32)
sat = (px.max(-1) - px.min(-1)) / np.maximum(px.max(-1), 1e-3)
r, g, b = px[..., 0], px[..., 1], px[..., 2]
yellow = (sat > 0.4) & (r > 0.45) & (g > 0.35) & (b < r * 0.45) & (g > r * 0.6)
warm = (sat > 0.4) & (r > g * 1.45)
grey = (sat < 0.12) & (lum > 0.5) & (lum < 0.85)
dark = lum < 0.18
strip = rect(h, w, int(60 * sx), int(240 * sy), int(385 * sx), int(300 * sy))
rough = np.full((h, w), 0.42, np.float32)
metal = np.zeros((h, w), np.float32)
rough[dark] = 0.3
rough[grey] = 0.3
metal[grey] = 0.45
rough[strip] = 0.4
metal[strip] = 0.0
rough[warm] = 0.08
rough[yellow] = 0.07
metal[yellow] = 0.0
surface(paint, rough, metal)
print("PAINT yellow", round(float(yellow.mean()), 3), "grey", round(float(grey.mean()), 3), "dark", round(float(dark.mean()), 3))

tyre = paint.copy()
tyre.name = "moto_tyre"
seat = paint.copy()
seat.name = "moto_seat"
lens = bpy.data.materials["standard111211"]
lens.name = "moto_lens"

for o in [o for o in scene.objects if o.type == "MESH"]:
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.mesh.separate(type="LOOSE")

parts = [o for o in scene.objects if o.type == "MESH"]
tubes = [o for o in parts if (lambda p: p[:, 2].max() - p[:, 2].min() > 40 and p[:, 0].min() > 13 and np.abs(p[:, 1]).max() < 7)(world(o))]
pts = np.concatenate([world(o) for o in tubes])[:, [0, 2]]
centre = pts.mean(0)
_, _, vt = np.linalg.svd(pts - centre)
d = vt[0] if vt[0][1] > 0 else -vt[0]
rake = math.atan2(-d[0], d[1])
print("AXIS tubes", len(tubes), "centre", np.round(centre, 2).tolist(), "dir", np.round(d, 4).tolist(), "rake", round(rake, 4))


def off_axis(p):
    q = p[:, [0, 2]] - centre

    return np.abs(q[:, 0] * d[1] - q[:, 1] * d[0])


top = 34.3
t = (top - centre[1]) / d[1]
pivot = Vector((centre[0] + d[0] * t, 0.0, top))
scene["mark_pivot"] = list(pivot)
scene["mark_pivot_up"] = list(pivot + Vector((d[0], 0.0, d[1])) * 10)
count = {0: 0, 1: 0, 2: 0, 3: 0}
axle_pts = {1: [], 2: []}

for o in parts:
    p = world(o)
    lo, hi = p.min(0), p.max(0)
    spin = 0

    for value, (cx, cz) in ((1, FRONT), (2, REAR)):
        dist = np.hypot(p[:, 0] - cx, p[:, 2] - cz)

        if dist.max() < RADIUS * 1.03 and np.abs(p[:, 1]).max() < 3.4:
            spin = value

            centres = np.array([tuple(f.center) for f in o.data.polygons], np.float32)
            m = np.array(o.matrix_world)
            centres = centres @ m[:3, :3].T + m[:3, 3]
            outer = np.hypot(centres[:, 0] - cx, centres[:, 2] - cz) > RADIUS * 0.74

            if outer.any():
                o.data.materials.append(tyre)

                for f, flag in zip(o.data.polygons, outer):
                    f.material_index = 1 if flag else 0

                axle_pts[value].append(p[dist > RADIUS * 0.74])

    if spin == 0 and o.data.materials[0] != lens:
        if off_axis(p).max() < 4.0 and lo[0] > 13:
            spin = 3
        elif lo[0] > 8 and hi[2] > 40:
            spin = 3
        elif lo[0] > 22 and hi[2] < 24 and np.abs(p[:, 1]).max() < 5.7 and hi[0] < 39:
            spin = 3
            print("FORK", o.name, len(o.data.polygons), np.round(lo, 1).tolist(), np.round(hi, 1).tolist())

    if spin == 0 and lo[0] > -22.5 and hi[0] < -1.5 and lo[2] > 33.5 and hi[2] < 39.6:
        o.data.materials[0] = seat

    o["spin"] = spin
    count[spin] += len(o.data.polygons)

for value in (1, 2):
    p = np.concatenate(axle_pts[value])
    cx, cz = (p[:, 0].max() + p[:, 0].min()) / 2, (p[:, 2].max() + p[:, 2].min()) / 2
    print("TYRE", value, "centre", round(float(cx), 3), round(float(cz), 3), "radius", round(float((p[:, 0].max() - p[:, 0].min()) / 2), 3), round(float(cz - p[:, 2].min()), 3))

print("PIVOT", tuple(round(v, 3) for v in pivot), "faces by part", count, "objects", len(parts))
