import math
import os
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1 :]
SOLDIER, OUT, NAME, WORK = argv[:4]
os.makedirs(WORK, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SOLDIER)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]

    return next(o for o in new if o.type == "ARMATURE"), next(o for o in new if o.type == "MESH")


rig, body = load(os.path.join(OUT, NAME + ".glb"))
lods = [load(os.path.join(OUT, f"{NAME}.lod{k}.glb")) for k in (1, 2, 3)]
act = bpy.data.actions["Idle_Loop"]
ad = rig.animation_data_create()
ad.action = act

if hasattr(ad, "action_slot") and len(getattr(act, "slots", [])):
    ad.action_slot = act.slots[0]

sc = bpy.context.scene
lo, hi = act.frame_range
sc.frame_set(int(lo + (hi - lo) * 0.3))


def only(ob):
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o is not ob


only(body)
sc.render.engine = "BLENDER_WORKBENCH"
sh = sc.display.shading
sh.light = "FLAT"
sh.color_type = "TEXTURE"
sh.show_backface_culling = True
sc.display.render_aa = "16"
sc.view_settings.view_transform = "Standard"
sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y = 128, 256
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.0
card = os.path.join(WORK, "card")
os.makedirs(card, exist_ok=True)


def aim(az, el, target):
    a = math.radians(az)
    d = Vector((math.sin(a), -math.cos(a), el))
    cam.location = Vector(target) + d * 8
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()


# Use the same body, pose and cameras to project outfit dyes onto the impostor.
mask_only = os.environ.get("CARD_MASK_ONLY") == "1"
if mask_only:
    image = bpy.data.images.load(os.path.join(OUT, NAME + ".mask.png"))
    for material in body.data.materials:
        shader = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        tex = material.node_tree.nodes.new("ShaderNodeTexImage")
        material.node_tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        tex.image = image
        material.node_tree.nodes.active = tex

albedo_cards = os.environ.get("ALBEDO_CARDS") == "1" and not mask_only

if albedo_cards:
    sc.render.engine = "BLENDER_EEVEE"

    for material in body.data.materials:
        nt = material.node_tree
        shader = next((node for node in nt.nodes if node.type == "BSDF_PRINCIPLED"), None)
        out = next((node for node in nt.nodes if node.type == "OUTPUT_MATERIAL"), None)

        if shader is None or out is None:
            continue

        glow = nt.nodes.new("ShaderNodeEmission")
        source = shader.inputs["Base Color"]

        if source.links:
            nt.links.new(source.links[0].from_socket, glow.inputs["Color"])
        else:
            glow.inputs["Color"].default_value = source.default_value

        nt.links.new(glow.outputs["Emission"], out.inputs["Surface"])

for k in range(8):
    aim(360 * k / 8, 0.0, (0, 0, 1.0))
    sc.render.filepath = os.path.join(card, f"f{k}.png")
    bpy.ops.render.render(write_still=True)

if mask_only or os.environ.get("CARDS_ONLY") == "1":
    print("RENDERED", NAME)
    sys.exit(0)

sc.render.engine = "BLENDER_WORKBENCH"

if os.environ.get("POSES", "1") == "1":
    sh.light = "STUDIO"
    sc.render.film_transparent = False
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (0.16, 0.16, 0.17)
    sc.render.resolution_x, sc.render.resolution_y = 360, 480
    cam.data.ortho_scale = 2.1

    for clip, frac in (("Jog_Fwd_Loop", 0.25), ("Crouch_Idle_Loop", 0.3), ("Pistol_Aim_Neutral", 0.5), ("Pistol_Reload", 0.4)):
        a2 = bpy.data.actions[clip]
        ad.action = a2

        if hasattr(ad, "action_slot") and len(getattr(a2, "slots", [])):
            ad.action_slot = a2.slots[0]

        f0, f1 = a2.frame_range
        sc.frame_set(int(f0 + (f1 - f0) * frac))

        for side, az in (("f", -30), ("s", 95)):
            aim(az, 0.14, (0, 0, 0.9))
            sc.render.filepath = os.path.join(WORK, f"pose_{clip}_{side}.png")
            bpy.ops.render.render(write_still=True)

rig.animation_data.action = None

for pb in rig.pose.bones:
    pb.matrix_basis.identity()

sc.frame_set(1)
sh.light = "STUDIO"
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new("w")
sc.world.color = (0.16, 0.16, 0.17)
sc.render.resolution_x, sc.render.resolution_y = 450, 450
cam.data.ortho_scale = 2.1
aim(-30, 0.12, (0, 0, 0.92))

for k, ob in enumerate([body] + [m for _, m in lods]):
    only(ob)
    sh.color_type = "TEXTURE"
    tex = body.data.materials[0]
    ob.data.materials[0] = tex
    sc.render.filepath = os.path.join(WORK, f"tex{k}.png")
    bpy.ops.render.render(write_still=True)
    wire = ob.copy()
    wire.data = ob.data.copy()
    sc.collection.objects.link(wire)
    wm = wire.modifiers.new("w", "WIREFRAME")
    wm.thickness = 0.002
    wm.use_relative_offset = False
    wire.modifiers.move(len(wire.modifiers) - 1, 0)
    wire.hide_render = False
    sh.color_type = "OBJECT"
    ob.color = (0.62, 0.6, 0.57, 1)
    wire.color = (0.05, 0.05, 0.06, 1)
    sc.render.filepath = os.path.join(WORK, f"wire{k}.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(wire)

print("RENDERED", NAME)
