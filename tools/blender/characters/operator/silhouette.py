import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
GLB, OUT = argv[0], argv[1]
CFG = json.load(open(argv[2]))
VIEWS = CFG["views"]
W, H, GROUND, AXIS = CFG["width"], CFG["height"], CFG["ground_row"], CFG["axis_col"]
SS = 2


def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]

    return arm, meshes


def pose(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")

    for name, rot in CFG["pose"].items():
        pb = arm.pose.bones.get(name)

        if pb is None:
            print("NO BONE", name)
            continue

        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def bounds(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)

    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()

        for v in me.vertices:
            p = ev.matrix_world @ v.co
            lo = Vector(map(min, lo, p))
            hi = Vector(map(max, hi, p))

        ev.to_mesh_clear()

    return lo, hi


def scene(height):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.single_color = (1, 1, 1)
    sc.display.shading.show_backface_culling = False
    sc.render.resolution_x = W * SS
    sc.render.resolution_y = H * SS
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    world.color = (0, 0, 0)
    sc.world = world
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    mpp = height / CFG["ref_height_px"]
    cam.data.ortho_scale = mpp * H
    cam.data.sensor_fit = "VERTICAL"
    cam.data.clip_end = 100

    return cam, mpp


def place(cam, az, mpp):
    a = math.radians(az)
    right = Vector((math.cos(a), math.sin(a), 0))
    toward = Vector((math.sin(a), -math.cos(a), 0))
    zc = (GROUND - H / 2) * mpp
    across = (W / 2 - AXIS) * mpp
    cam.location = right * across + toward * 10 + Vector((0, 0, zc))
    cam.rotation_euler = (math.radians(90), 0, a)


def main():
    os.makedirs(OUT, exist_ok=True)
    arm, meshes = load()
    pose(arm)
    lo, hi = bounds(meshes)
    height = hi.z - max(lo.z, 0.0) if CFG.get("ground_at_zero", True) else hi.z - lo.z
    height = hi.z
    cam, mpp = scene(height)
    info = {"height_m": height, "min_z": lo.z, "m_per_px": mpp}

    for name, az in VIEWS.items():
        place(cam, az, mpp)
        bpy.context.scene.render.filepath = os.path.join(OUT, f"sil_{name}.png")
        bpy.ops.render.render(write_still=True)

    json.dump(info, open(os.path.join(OUT, "render.json"), "w"), indent=1)
    print("SIL", json.dumps(info))


if __name__ == "__main__":
    main()
