import json
import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
import bpy
import mathutils

jobs = json.load(open(sys.argv[sys.argv.index("--") + 1]))
RES = (640, 480)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path, rot):
    bpy.ops.import_scene.gltf(filepath=path)
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    euler = mathutils.Euler([math.radians(a) for a in rot])

    for o in obs:
        o.matrix_world = euler.to_matrix().to_4x4() @ o.matrix_world

    bpy.context.view_layer.update()
    pts = [o.matrix_world @ mathutils.Vector(c) for o in obs for c in o.bound_box]
    lo = mathutils.Vector([min(p[i] for p in pts) for i in range(3)])
    hi = mathutils.Vector([max(p[i] for p in pts) for i in range(3)])
    return obs, (lo + hi) / 2, (hi - lo)


def scene(mode):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.film_transparent = False
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.studio_light = "outdoor.sl" if mode == "tex" else "rim.sl"
    sh.color_type = "TEXTURE" if mode == "tex" else "SINGLE"
    sh.single_color = (0.62, 0.62, 0.6)
    sh.show_cavity = mode != "tex"
    sh.cavity_type = "WORLD"
    sh.cavity_ridge_factor = 1.0
    sh.cavity_valley_factor = 1.0
    sh.show_specular_highlight = True
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.05, 0.05, 0.055)
    sc.view_settings.view_transform = "Standard"
    return sc


def wire(obs, size):
    mat = bpy.data.materials.new("wire")
    mat.diffuse_color = (0.02, 0.02, 0.02, 1)
    for o in obs:
        dup = o.copy()
        dup.data = o.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        m = dup.modifiers.new("w", "WIREFRAME")
        m.thickness = size * 0.0016
        m.use_relative_offset = False
        m.use_even_offset = False
        dup.data.materials.clear()
        dup.data.materials.append(mat)
        dup.color = (0.02, 0.02, 0.02, 1)
    bpy.context.scene.display.shading.color_type = "OBJECT"
    for o in obs:
        o.color = (0.62, 0.62, 0.6, 1)


def shade(obs, flat):
    for o in obs:
        for p in o.data.polygons:
            p.use_smooth = not flat
        if not flat:
            o.data.set_sharp_from_angle(angle=math.radians(35))


def render(job):
    clear()
    obs, ctr, dims = load(job["glb"], job.get("rot", (0, 0, 0)))
    sc = scene(job["mode"])
    sc.render.resolution_x, sc.render.resolution_y = job.get("res", RES)
    shade(obs, job["mode"] == "wire")
    if job["mode"] == "wire":
        wire(obs, dims.length)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 50
    size = dims.length
    cam.data.clip_start = size * 0.01
    cam.data.clip_end = size * 20
    for name, (az, el) in job["views"].items():
        a, e = math.radians(az), math.radians(el)
        d = mathutils.Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        cam.location = ctr + d * size * job.get("dist", 1.5)
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{job['out']}_{name}.png"
        bpy.ops.render.render(write_still=True)
    print("DONE", job["glb"], [round(v, 3) for v in dims], sum(len(o.data.polygons) for o in obs), flush=True)


for j in jobs:
    try:
        render(j)
    except Exception as e:
        print("FAIL", j["glb"], e, flush=True)
