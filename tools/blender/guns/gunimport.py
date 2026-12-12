import os
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1 :]
src_root, out_dir, gids = args[0], args[1], args[2:]
sys.argv = [sys.argv[0], "--", src_root, out_dir]

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import gunbake
import gunspec
import msimp

BUDGET = int(os.environ.get("GUN_TRIS", "30000"))


def part_object(name, chunks):
    pos = np.concatenate([c["pos"] for c in chunks])
    nrm = np.concatenate([c["nrm"] for c in chunks])
    uv = np.concatenate([c["uv"] for c in chunks])
    names = [m for c in chunks for m in c["matof"]]
    order = list(dict.fromkeys(names))
    slot = np.array([order.index(m) for m in names], np.int32)
    n = len(pos)
    verts, weld = np.unique(np.round(pos.reshape(-1, 3), 6), axis=0, return_inverse=True)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.reshape(-1).astype(np.float32))
    me.loops.add(n * 3)
    me.loops.foreach_set("vertex_index", weld.reshape(-1).astype(np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("material_index", slot)
    layer = me.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", uv.reshape(-1).astype(np.float32))
    me.update(calc_edges=True)

    for m in order:
        me.materials.append(bpy.data.materials.get(m))

    me.normals_split_custom_set(nrm.reshape(-1, 3).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    return ob, n


def build(gid):
    cfg = gunspec.GUNS[gid]
    path, doc, chunks = gunbake.load(gid, cfg)
    source = sum(len(c["pos"]) for c in chunks)
    chunks = gunbake.sort_parts(cfg, chunks)
    total = sum(len(c["pos"]) for c in chunks)
    made = []
    report = []

    for part in gunbake.PARTS:
        mine = [c for c in chunks if c["part"] == part]

        if not mine:
            continue

        ob, count = part_object(part, mine)
        target = max(int(count * BUDGET / total), 60)

        if total > BUDGET:
            msimp.reduce(ob, [{"name": part, "tris": target, "error": 1.0, "options": msimp.PERMISSIVE}])

            if len(ob.data.polygons) > target * 1.06:
                bpy.data.objects.remove(ob, do_unlink=True)
                ob, _ = part_object(part, mine)
                msimp.reduce(ob, [{"name": part, "tris": target, "error": 1.0, "options": msimp.PERMISSIVE, "protect": False}])

        ob.data.name = part
        made.append(ob)
        report.append(f"{part} {count}>{len(ob.data.polygons)}")

    for o in list(bpy.context.scene.objects):
        if o not in made:
            bpy.data.objects.remove(o, do_unlink=True)

    for ob in made:
        ob.select_set(True)

    bpy.context.view_layer.objects.active = made[0]
    glb = os.path.join(out_dir, f"{cfg['file']}.glb")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO", export_normals=True, export_texcoords=True, export_yup=True)
    print("IMPORT", gid, cfg["file"], "source", source, "kept", total, " ".join(report), "total", sum(len(o.data.polygons) for o in made), flush=True)


for gid in gids:
    build(gid)
