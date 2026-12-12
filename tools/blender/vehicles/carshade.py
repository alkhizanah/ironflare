import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bpy
import mathutils
import mathutils.noise
import numpy as np

SRC = os.environ["SRC"]
DST = os.environ["DST"]
AO = float(os.environ.get("AO", "0.75"))
TOP = float(os.environ.get("TOP", "1.08"))
LOW = float(os.environ.get("LOW", "0.62"))
SAMPLES = int(os.environ.get("SAMPLES", "32"))
DIST = float(os.environ.get("DIST", "0.6"))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=SRC)
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in obs:
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT')
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = SAMPLES
    sc.cycles.device = "CPU"
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.light_settings.distance = DIST
    if os.environ.get("MODE", "ao") == "light":
        w = sc.world
        w.use_nodes = True
        bg = w.node_tree.nodes.get("Background")
        bg.inputs[0].default_value = (0.55, 0.58, 0.62, 1)
        bg.inputs[1].default_value = 0.55
        for name, loc, size, energy in (("top", (0, 0, 4.5), 5.0, 900), ("key", (-3.5, -3.0, 3.0), 3.0, 350)):
            ld = bpy.data.lights.new(name, "AREA"); ld.size = size; ld.energy = energy
            lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo); lo.location = loc
            lo.rotation_euler = (mathutils.Vector((0, 0, 0.5)) - mathutils.Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        floor = bpy.data.meshes.new("floor"); floor.from_pydata([(-6,-6,0),(6,-6,0),(6,6,0),(-6,6,0)], [], [(0,1,2,3)])
        fo = bpy.data.objects.new("floor", floor); sc.collection.objects.link(fo)

    zs = np.concatenate([[(o.matrix_world @ v.co).z for v in o.data.vertices] for o in obs])
    z0, z1 = float(zs.min()), float(zs.max())

    for ob in obs:
        me = ob.data

        for a in list(me.color_attributes):
            me.color_attributes.remove(a)

        ao = me.color_attributes.new("AO", "BYTE_COLOR", "CORNER")
        me.color_attributes.active_color = ao

        for o in sc.objects:
            o.select_set(o == ob)

        bpy.context.view_layer.objects.active = ob
        sc.render.bake.target = "VERTEX_COLORS"
        sc.render.bake.margin = 0
        if os.environ.get("MODE", "ao") == "light":
            bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"}, target="VERTEX_COLORS")
        else:
            bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
        ao = me.color_attributes["AO"]
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        mw = ob.matrix_world
        ao = me.color_attributes["AO"]
        col = me.color_attributes["Col"]

        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.loops[li].vertex_index
                z = (mw @ me.vertices[v].co).z
                t = (z - z0) / max(z1 - z0, 1e-4)
                grad = LOW + (TOP - LOW) * min(1.0, t * 1.4)
                a = ao.data[li].color_srgb[0]
                k = (1.0 - AO * (1.0 - a)) * grad if os.environ.get("MODE", "ao") != "light" else max(0.4, min(1.15, a * float(os.environ.get("GAIN", "1.6"))))
                k = max(0.0, min(1.0, k))
                rgb = [k, k, k]
                dust = float(os.environ.get("DUST", "0"))

                if dust > 0:
                    wp = mw @ me.vertices[v].co
                    nz = (mw.to_3x3() @ poly.normal).normalized().z
                    blot = mathutils.noise.noise(wp * 2.3) * 0.5 + mathutils.noise.noise(wp * 7.0) * 0.25 + 0.5
                    low = max(0.0, 1.0 - t * 1.8)
                    up = max(0.0, nz) * 0.35
                    m = max(0.0, min(1.0, (low * 0.9 + up) * dust * (0.55 + blot)))
                    tint = (0.86, 0.74, 0.56)
                    streak = 1.0 - 0.22 * max(0.0, mathutils.noise.noise(mathutils.Vector((wp.x * 9.0, wp.y * 9.0, wp.z * 1.5))))
                    rgb = [rgb[i] * (1.0 - m + m * tint[i]) * streak for i in range(3)]

                col.data[li].color = (rgb[0], rgb[1], rgb[2], 1.0)

        vals = [ao.data[i].color_srgb[0] for i in range(len(ao.data))]
        print("BAKE", ob.name, round(float(np.mean(vals)), 3), round(float(np.percentile(vals, 10)), 3), round(float(np.percentile(vals, 90)), 3))
        me.color_attributes.remove(me.color_attributes["AO"])
        me.color_attributes.active_color = col
        me.color_attributes.render_color_index = 0

    for o in sc.objects:
        o.select_set(o.type == "MESH" and o.name != "floor")

    bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", use_selection=True, export_yup=True, export_vertex_color="ACTIVE")
    print("SHADED", os.path.basename(os.path.dirname(DST)), len(obs))


main()
