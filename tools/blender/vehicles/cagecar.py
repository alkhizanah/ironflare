import importlib.util
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import vkit as v

k = v.k
lpm = v.lpm
c = v.c
bpy = v.bpy
OUT = os.environ.get("OUT", "/tmp/cagecar")
STAGE = os.environ.get("STAGE", "full")
spec = importlib.util.spec_from_file_location("design", os.environ["DESIGN"])
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)
L = d.LENGTH
k.VIEWS["ref"] = (0.55, -1.0, 0.3)
k.VIEWS["side"] = (1.0, 0.0, 0.05)
k.VIEWS["top"] = (0.0, -0.02, 1.0)


def Y(u):
    return u - L / 2


def shell(name, stations, color, creases, ring_creases, levels):
    placed = [(Y(u), pts) for u, pts in stations]

    return v.cage_body(name, placed, color, creases, levels=levels, ring_creases=ring_creases)


def studio(obs, out):
    from mathutils import Vector

    mat = bpy.data.materials.new("vc")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    gam = nt.nodes.new("ShaderNodeGamma")
    gam.inputs[1].default_value = 2.2
    nt.links.new(attr.outputs[0], gam.inputs[0])
    nt.links.new(gam.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9

    for o in obs:
        o.data.materials.clear()
        o.data.materials.append(mat)

    sc = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.055, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.4
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 4.0
    sun.data.angle = 0.1
    sun.rotation_euler = (math.radians(50), 0, math.radians(-150))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 40
    ctr = Vector((0, 0, 0.5))
    d = Vector(k.VIEWS["ref"]).normalized()
    cam.location = ctr + d * 6.2
    cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    levels = int(os.environ.get("LEVELS", "2"))
    body = shell("body", d.body_stations(), c(d.PAINT), d.BODY_CREASES, d.BODY_RING_CREASES, levels)
    width = max(x for _, pts in d.body_stations() for x, _ in pts)
    v.arches(body, [(Y(a), d.WHEEL_R) for a in d.AXLES], d.WHEEL_R * 1.1, width + 0.02, depth=0.3)
    cabin = shell("cabin", d.cabin_stations(), c(d.PAINT), d.CABIN_CREASES, d.CABIN_RING_CREASES, levels)
    parts = [body, cabin]

    if STAGE == "full" and hasattr(d, "dress"):
        parts = d.dress(v, Y, body, cabin)

    car = k.finish("body", parts, ground=False, center=False)
    os.makedirs(OUT, exist_ok=True)
    k.export(car, os.path.join(OUT, "body_dense.glb"))
    wheel = v.wheel("wheel", d.WHEEL_R, d.TYRE_W, spokes=5, rim=d.RIM, rim_dark="rim_dark", style=getattr(d, "WHEEL_STYLE", "single"))
    k.export(wheel, os.path.join(OUT, "wheel.glb"))
    cal = v.caliper("caliper", d.WHEEL_R, d.TYRE_W, d.CALIPER)
    k.export(cal, os.path.join(OUT, "caliper.glb"))
    track = width - d.TYRE_W / 2 - 0.04
    show = []

    for a in d.AXLES:
        for sx in (-1, 1):
            for src in (wheel, cal):
                w = src.copy()
                w.data = src.data.copy()
                bpy.context.collection.objects.link(w)
                w.location = (sx * track, Y(a), d.WHEEL_R)

                if sx > 0:
                    w.rotation_euler = (0, 0, math.pi)

                show.append(w)

    bpy.data.objects.remove(wheel)
    bpy.data.objects.remove(cal)
    k.preview([car] + show, os.path.join(OUT, "sheet.png"), views=("ref", "side", "top", "back"), res=720)
    if os.environ.get("TRIS"):
        import numpy as np

        dg = bpy.context.evaluated_depsgraph_get()
        out = []

        for o in [car] + show:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            mw = o.matrix_world
            co = [mw @ vv.co for vv in me.vertices]

            for t in me.loop_triangles:
                out.append([tuple(co[i]) for i in t.vertices])

            ev.to_mesh_clear()

        np.savez(os.environ["TRIS"], tris=np.array(out, dtype=np.float32))

    if os.environ.get("STUDIO"):
        studio([car] + show, os.path.join(OUT, "studio.png"))

    print("STATS", json.dumps({"tris": k.stats(car)["tris"], "dims": k.stats(car)["dims_m"]}))


main()
