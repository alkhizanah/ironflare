import os
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1 :]
src, out_dir = args[0], args[1]
NAME = "Mid_Boomer"
SCRUB = [(388, 306, 428, 331), (398, 330, 417, 352)]


def tris(obs):
    total = 0

    for o in obs:
        o.data.calc_loop_triangles()
        total += len(o.data.loop_triangles)

    return total


def scrub(px):
    size = px.shape[0]

    for x0, y0, x1, y1 in SCRUB:
        r0, r1 = size - y1, size - y0
        pad = 6
        crop = px[r0 - pad : r1 + pad, x0 - pad : x1 + pad, :3]
        win = np.lib.stride_tricks.sliding_window_view(crop, (11, 11), axis=(0, 1))
        med = np.median(win.reshape(win.shape[0], win.shape[1], 3, -1), axis=3)
        inner = med[pad - 5 : pad - 5 + (r1 - r0), pad - 5 : pad - 5 + (x1 - x0)]
        old = px[r0:r1, x0:x1, :3]
        grain = old - np.median(old, axis=(0, 1))
        yy, xx = np.mgrid[0 : r1 - r0, 0 : x1 - x0]
        edge = np.minimum.reduce([yy, xx, r1 - r0 - 1 - yy, x1 - x0 - 1 - xx]).astype(np.float32)
        w = np.clip(edge / 3.0, 0, 1)[..., None]
        px[r0:r1, x0:x1, :3] = old * (1 - w) + (inner + np.clip(grain, -0.01, 0.01) * 0.3) * w

    return px


def uv_mask(ob, size):
    me = ob.data
    me.calc_loop_triangles()
    loops = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", loops)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    tri = uv.reshape(-1, 2)[loops].reshape(-1, 3, 2) * size
    mask = np.zeros((size, size), bool)

    for a, b, c in tri:
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c)).astype(int)
        x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c)).astype(int)
        x0, y0, x1, y1 = max(x0 - 1, 0), max(y0 - 1, 0), min(x1 + 1, size), min(y1 + 1, size)

        if x1 <= x0 or y1 <= y0:
            continue

        yy, xx = np.mgrid[y0:y1, x0:x1] + 0.5
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])

        if abs(d) < 1e-12:
            continue

        l1 = ((b[1] - c[1]) * (xx - c[0]) + (c[0] - b[0]) * (yy - c[1])) / d
        l2 = ((c[1] - a[1]) * (xx - c[0]) + (a[0] - c[0]) * (yy - c[1])) / d
        inside = (l1 >= -0.08) & (l2 >= -0.08) & (1 - l1 - l2 >= -0.08)
        mask[y0:y1, x0:x1] |= inside

    return mask


def blued(px):
    c = px[..., :3]
    spread = c.max(-1) - c.min(-1)
    steel = np.clip((0.09 - spread) / 0.04, 0, 1)[..., None]
    dark = np.power(np.clip(c, 0, 1), 1.45) * np.array([0.92, 0.95, 1.02], np.float32)
    px[..., :3] = c * (1 - steel) + dark * steel

    return px


def green(px, mask):
    c = px[..., :3]
    paint = mask & (c[..., 0] - c[..., 2] > 0.05) & (c[..., 1] > c[..., 2] * 1.05)
    shift = np.array([0.8, 0.98, 0.78], np.float32)
    px[..., :3] = np.where(paint[..., None], c * shift, c)

    return px


def export(obs, path, texcoords=True, colors=False, images="AUTO"):
    bpy.ops.object.select_all(action="DESELECT")

    for o in obs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = obs[0]
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format=images, export_normals=True, export_texcoords=texcoords, export_yup=True)

    if colors:
        kw["export_vertex_color"] = "ACTIVE"

    bpy.ops.export_scene.gltf(**kw)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=src)
    obs = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
    body, mag = obs["body"], obs["magazine"]
    image = next(i for i in bpy.data.images if i.size[0] > 0)
    w, h = image.size
    px = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(px)
    px = scrub(px.reshape(h, w, 4))
    px = green(px, uv_mask(mag, w))
    px = blued(px)
    fresh = bpy.data.images.new(NAME, w, h, alpha=False)
    fresh.pixels.foreach_set(px.ravel())
    fresh.filepath_raw = os.path.join(out_dir, f"{NAME}.png")
    fresh.file_format = "PNG"
    fresh.save()
    fresh = bpy.data.images.load(fresh.filepath_raw)

    for m in bpy.data.materials:
        for node in (m.node_tree.nodes if m.node_tree else []):
            if node.type == "TEX_IMAGE" and node.image == image:
                node.image = fresh

    export([body, mag], os.path.join(out_dir, f"{NAME}.glb"))
    print("STATS", NAME, "full", tris([body, mag]), "body", tris([body]), "magazine", tris([mag]), "texture", w, flush=True)


main()
