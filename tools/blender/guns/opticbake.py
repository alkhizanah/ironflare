import glob
import os
import sys

import bpy
import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
args = sys.argv[sys.argv.index("--") + 1 :]
sys.argv = sys.argv[: sys.argv.index("--") + 1] + [args[0], args[1]]

import gunbake as gb

gb.SIZE = 256


def unwrap(tris):
    pos = tris["pos"]
    face = gb.unit(np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0]))
    axis = np.abs(face).argmax(1)
    side = (face[np.arange(len(face)), axis] > 0).astype(int)
    centre = pos.mean(1)
    key = np.round(np.hstack([face * 6, (face * centre).sum(1, keepdims=True) * 400, np.floor(centre[:, 1:2] * 25)])).astype(np.int64)
    key = np.hstack([key, axis[:, None], side[:, None]])
    _, chart = np.unique(key, axis=0, return_inverse=True)
    chart = chart.reshape(-1)
    flat = np.zeros((len(pos), 3, 2))
    boxes = []

    for c in range(chart.max() + 1):
        sel = np.nonzero(chart == c)[0]
        keep = [i for i in range(3) if i != axis[sel[0]]]
        pts = pos[sel][:, :, keep]
        lo = pts.reshape(-1, 2).min(0)
        flat[sel] = pts - lo
        boxes.append((sel, flat[sel].reshape(-1, 2).max(0)))

    pad = 3.0 / 256
    scale = 40.0

    while True:
        x = y = row = 0.0
        places = []
        fits = True

        for sel, size in sorted(boxes, key=lambda b: -b[1][1]):
            w, h = size * scale + pad

            if x + w > 1:
                x, y, row = 0.0, y + row, 0.0

            if y + h > 1 or w > 1:
                fits = False
                break

            places.append((sel, x, y))
            x += w
            row = max(row, h)

        if fits:
            break

        scale *= 0.93

    for sel, x, y in places:
        flat[sel] = flat[sel] * scale + np.array([x + pad / 2, y + pad / 2])

    tris["uv"] = flat


gb.unwrap = unwrap
src, out = args[0], args[1]
LOOKS = {
    "body": ([0.034, 0.038, 0.045], 0.9, 0.24),
    "dark": ([0.015, 0.017, 0.020], 0.75, 0.34),
    "rail": ([0.085, 0.090, 0.098], 0.95, 0.20),
    "accent": ([0.42, 0.27, 0.09], 0.9, 0.28),
    "rim": ([0.45, 0.07, 0.035], 0.2, 0.35),
    "glow": ([0.7, 0.07, 0.04], 0.0, 0.4),
    "lens": ([0.75, 0.75, 0.75], 0.0, 0.1),
}
TINT = (0.33, 0.61, 0.69, 1.0)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    chunks = []

    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue

        me = o.data
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        world = np.array(o.matrix_world, np.float64)
        tl = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", tl)
        tp = np.empty(nt, np.int32)
        me.loop_triangles.foreach_get("polygon_index", tp)
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lv)
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64) @ world[:3, :3].T + world[:3, 3]
        cn = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", cn)
        cn = gb.unit(cn.reshape(-1, 3).astype(np.float64) @ np.linalg.inv(world[:3, :3]))
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        mats = [m.name.split(".")[0] for m in me.materials]

        for slot in np.unique(mi[tp]):
            every = co[lv[tl]].reshape(nt, 3, 3)
            sel = (mi[tp] == slot) & (gb.area(every) > 1e-10)
            pos = every[sel]
            chunks.append({"name": o.name, "mat": mats[slot], "pos": pos, "nrm": cn[tl].reshape(nt, 3, 3)[sel], "uv": np.zeros((len(pos), 3, 2)), "matof": [mats[slot]] * len(pos), "uvless": True, "part": "magazine" if mats[slot] == "lens" else "body"})

    return chunks


def material(name, image, factor):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Metallic"].default_value = 0.1
    bsdf.inputs["Roughness"].default_value = 0.55
    node = nt.nodes.new("ShaderNodeTexImage")
    node.image = image

    if factor is None:
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        nt.links.new(node.outputs["Color"], mix.inputs[6])
        mix.inputs[7].default_value = factor
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])

    return mat


def glass(img, uv, pos, sel):
    size = img.shape[0]
    lo = pos[sel].reshape(-1, 3).min(0)
    span = np.maximum(pos[sel].reshape(-1, 3).max(0) - lo, 1e-5)

    for t in np.nonzero(sel)[0]:
        px = uv[t] * size - 0.5
        a, b, c = px
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])

        if abs(d) < 1e-9:
            continue

        x0, y0 = np.floor(px.min(0) - 2).astype(int).clip(0, size - 1)
        x1, y1 = np.ceil(px.max(0) + 2).astype(int).clip(0, size - 1)
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        wb = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / d
        wc = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / d
        wa = 1 - wb - wc
        inside = (wa >= -0.12) & (wb >= -0.12) & (wc >= -0.12)
        p = wa[inside][:, None] * pos[t, 0] + wb[inside][:, None] * pos[t, 1] + wc[inside][:, None] * pos[t, 2]
        f = (p - lo) / span
        value = 0.45 + 0.5 * np.clip(f[:, 2], 0, 1) ** 1.6 + 0.45 * np.exp(-(((f[:, 0] * 0.7 + f[:, 2] - 1.05) / 0.09) ** 2))
        img[gy[inside], gx[inside]] = np.clip(value, 0, 1)[:, None]


def build(path):
    name = os.path.basename(path)[:-4]
    chunks = load(path)
    names = sorted({c["mat"] for c in chunks})
    doc = {"materials": [{"name": n, "pbrMetallicRoughness": {"baseColorFactor": LOOKS[n][0] + [1], "metallicFactor": LOOKS[n][1], "roughnessFactor": LOOKS[n][2]}} for n in names]}
    pos, nrm, uv, parts, img = gb.bake({}, path, doc, chunks)
    lens = parts == 1

    if lens.any():
        glass(img, uv, pos, lens)

    image = bpy.data.images.new("optic", gb.SIZE, gb.SIZE, alpha=False)
    rgba = np.ones((gb.SIZE, gb.SIZE, 4), np.float32)
    rgba[:, :, :3] = img
    image.pixels.foreach_set(rgba.ravel())
    image.filepath_raw = os.path.join(out, name + ".png")
    image.file_format = "PNG"
    image.save()
    made = []

    for label, sel, factor in (("body", ~lens, None), ("lens", lens, TINT)):
        if sel.any():
            made.append(gb.part_object(label, pos[sel], nrm[sel], uv[sel], material("gun" if label == "body" else "lens", image, factor)))

    bpy.ops.object.select_all(action="DESELECT")

    for ob in made:
        ob.select_set(True)

    bpy.context.view_layer.objects.active = made[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(out, name + ".glb"), export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO", export_normals=True, export_texcoords=True, export_yup=True)
    print("OPTIC", name, len(pos), len(made), flush=True)


for f in sorted(glob.glob(os.path.join(src, "*.glb"))):
    build(f)
