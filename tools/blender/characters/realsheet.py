import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
from mathutils import Vector

import realkit as rk
from paint import painted

NAME = os.environ.get("NAME", "swat")
OLD = os.environ.get("OLD", os.path.expanduser(f"~/.cache/df-patches/characters/{NAME}.glb"))
SHOTS = os.path.join(rk.WORK, "shots")
os.makedirs(SHOTS, exist_ok=True)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == "ARMATURE"][0]
    meshes = [o for o in new if o.type == "MESH"]

    return arm, meshes


def setup():
    sc = bpy.context.scene
    eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in eng else "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    looks = [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items]
    sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in looks else "None"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.2, 0.21, 0.23, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 3.4
    sun.data.color = (1.0, 0.96, 0.9)
    sun.data.angle = math.radians(4)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-32))
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
    floor = bpy.context.active_object
    fm = bpy.data.materials.new("floor")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.13, 0.13, 0.135, 1)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    floor.data.materials.append(fm)

    return sc


def only(objs):
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.name != "Plane":
            o.hide_render = o not in objs


def render(path, az, el, target, scale, res, lens=None, dist=8.0):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    rk.camera(az, el, target, scale, dist, lens)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

    return path


def pose(arm, action, frac):
    rk.pose(arm, action, frac)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup()
    a0, m0 = load(os.path.join(rk.OUTDIR, f"{NAME}.glb"))
    a1, m1 = load(os.path.join(rk.OUTDIR, f"{NAME}_lod1.glb"))
    a2, m2 = load(os.path.join(rk.OUTDIR, f"{NAME}_lod2.glb"))
    ao, mo = load(OLD)

    for o in mo:
        attr = o.data.color_attributes[0].name if o.data.color_attributes else None

        if attr and not os.environ.get("KEEP_OLD_MATS"):
            o.data.materials.clear()
            o.data.materials.append(painted(attr))

    for arm in (a0, a1, a2, ao):
        pose(arm, "Idle_Loop", 0.1)

    shots = {}
    only(m0)
    views = (("front", 0), ("quarter", -35), ("side", 90), ("back", 180))

    for nm, az in views:
        shots[nm] = render(os.path.join(SHOTS, f"{nm}.png"), az, 4, (0, 0, 0.93), 2.05, (760, 1280))

    shots["head"] = render(os.path.join(SHOTS, "head.png"), -28, 6, (0, -0.02, 1.42), 0.78, (1000, 1000))
    shots["back_head"] = render(os.path.join(SHOTS, "head_back.png"), 150, 12, (0, 0.02, 1.42), 0.78, (1000, 1000))
    pose(a0, "Crouch_Idle_Loop", 0.2)
    shots["crouch"] = render(os.path.join(SHOTS, "crouch.png"), -50, 8, (0, 0, 0.62), 1.55, (900, 1000))
    pose(a0, "Sprint_Loop", 0.3)
    shots["run"] = render(os.path.join(SHOTS, "run.png"), 75, 4, (0, -0.1, 0.92), 2.05, (900, 1000))
    pose(a0, "Idle_Loop", 0.1)
    spacing = 0.95
    row = [(mo, ao), (m0, a0), (m1, a1), (m2, a2)]

    for i, (ms, arm) in enumerate(row):
        arm.location.x = (i - 1.5) * spacing

    only(mo + m0 + m1 + m2)
    shots["lods"] = render(os.path.join(SHOTS, "lods.png"), -20, 4, (0, 0, 0.93), 4.0, (1800, 1000))
    shots["lods_far"] = render(os.path.join(SHOTS, "lods_far.png"), -20, 4, (0, 0, 0.93), 4.0, (240, 133))
    print("SHOTS", shots)


main()
