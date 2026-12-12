import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy

import realkit as rk

name = sys.argv[sys.argv.index("--") + 1]
root = os.path.expanduser(os.environ.get("CHARROOT", "/home/siduck/ssd/battle/chars/build"))
blend = os.environ.get("BLEND", os.path.join(root, name, "work", "final.blend"))
texture = os.environ.get("TEXTURE", os.path.join(root, name, "new", name + "_base.png"))
out = os.environ.get("SHOTS", os.path.join(root, name, "shots"))
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=blend)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
body = bpy.data.objects["Body_LOD0"]

for o in bpy.data.objects:
    if o.type == "MESH":
        o.hide_render = o is not body

image = bpy.data.images.load(texture)
node = [n for n in body.data.materials[0].node_tree.nodes if n.type == "TEX_IMAGE"][0]
node.image = image
body.data.materials[0].node_tree.nodes.active = node
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
shading = sc.display.shading
shading.light = "STUDIO"
shading.color_type = "TEXTURE"
shading.show_cavity = False
shading.show_specular_highlight = False
shading.show_object_outline = False
shading.show_backface_culling = False
sc.display.render_aa = "8"
sc.view_settings.view_transform = "Standard"
world = sc.world or bpy.data.worlds.new("w")
sc.world = world
world.color = (0.07, 0.095, 0.15)


def shot(file, az, el=0.0, target=(0, 0, 0.93), scale=2.05, res=(600, 1000)):
    sc.render.resolution_x, sc.render.resolution_y = res
    rk.camera(az, el, target, scale)
    sc.render.filepath = os.path.join(out, file + ".png")
    bpy.ops.render.render(write_still=True)


arm.data.pose_position = "POSE"
rk.pose(arm, "Pistol_Idle_Loop", 0.2)

for file, az in (("front", 0), ("ref", -34), ("side", 90), ("back", 180), ("rear", 144)):
    shot(file, az, 4)

shot("bust", -30, 6, (0, -0.05, 1.45), 0.8, (800, 800))

if os.environ.get("POSES", "1") == "1":
    for action, frac, tag in (("Pistol_Aim_Neutral", 0.5, "aim"), ("Pistol_Reload", 0.35, "reload"), ("Pistol_Reload", 0.65, "reload2"), ("Jog_Fwd_Loop", 0.2, "run"), ("Jog_Fwd_Loop", 0.65, "run2"), ("Death01", 0.55, "death"), ("Driving_Loop", 0.5, "drive")):
        rk.pose(arm, action, frac)
        low = tag.startswith("death")

        for side, az in (("f", -30), ("s", 95)):
            if low:
                shot(tag + "_" + side, az * 0.6 if side == "f" else az, 38, (0, 0.55, 0.2), 2.7, (600, 800))
            else:
                shot(tag + "_" + side, az, 8, (0, 0, 0.9), 2.1, (600, 800))
