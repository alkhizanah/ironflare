import math
import os
import sys

sys.path.insert(0, os.path.expanduser("~/.cache/battle/bpylib"))

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paint import painted

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
DIR = os.environ.get("DIR", os.path.expanduser("~/.cache/df-patches/characters"))
OUT = os.environ.get("OUT", os.path.join(DIR, "lineup.png"))
NAMES = os.environ.get("NAMES", "soldier,scout,arctic,swat,ranger,pilot,engineer").split(",")
POSES = [p for p in os.environ.get("POSES", "").split(",") if p]
VIEWS = [(v.split(":")[0], float(v.split(":")[1])) for v in os.environ.get("VIEWS", "front:0,quarter:-30").split(",")]
PREFIX = os.environ.get("PREFIX", "lineup")
PX = int(os.environ.get("PX", "480"))
SPACING = 1.2
FRAME = int(os.environ.get("FRAME", "212"))


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rigs = []

for i, name in enumerate(NAMES):
    path = os.path.join(ROOT, "src/client/assets/characters/soldier.glb") if name == "soldier" else os.path.join(DIR, name + ".glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == "ARMATURE"][0]

    body = [o for o in new if o.type == "MESH" and o.name.split(".")[0] == "Body"][0]

    for o in new:
        if o.type == "MESH" and o is not body:
            bpy.data.objects.remove(o)

    if not name.endswith("_baked"):
        attr = body.data.color_attributes[0].name
        body.data.materials.clear()
        body.data.materials.append(painted(attr))

    arm.location.x = (i - (len(NAMES) - 1) / 2) * SPACING
    rigs.append((name, arm, body))

for i, (name, arm, body) in enumerate(rigs):
    pose = POSES[i] if i < len(POSES) else "Idle_Loop@0.1"
    act_name, at = pose.split("@")
    act = [a for a in bpy.data.actions if a.name == act_name][0]
    lo, hi = act.frame_range
    f = lo + (hi - lo) * float(at)
    ad = arm.animation_data_create()
    ad.action = None
    track = ad.nla_tracks.new()
    strip = track.strips.new(act_name, int(FRAME - f), act)

    if hasattr(strip, "action_slot") and strip.action_slot is None and len(act.slots):
        strip.action_slot = act.slots[0]

    strip.frame_start_ui = FRAME - f

sc.frame_set(FRAME)
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = os.environ.get("ENGINE", "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in eng else "BLENDER_EEVEE")

if sc.render.engine == "CYCLES":
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.cycles.device = "CPU"

sc.render.resolution_x = PX * len(NAMES)
sc.render.resolution_y = int(os.environ.get("HEIGHT", "1000"))
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else "None"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.11, 0.115, 0.12, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy = 3.6
sun.data.color = (1.0, 0.95, 0.88)
sun.data.angle = math.radians(3)
sun.rotation_euler = (math.radians(48), 0, math.radians(-28))
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
floor = bpy.context.active_object
fm = bpy.data.materials.new("floor")
fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.16, 0.165, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
floor.data.materials.append(fm)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = float(os.environ.get("OSCALE", SPACING * len(NAMES)))
cam.location = (0, -12, float(os.environ.get("CAMZ", "1.02")))
cam.rotation_euler = (math.radians(90), 0, 0)

if os.environ.get("PERSP"):
    d = float(os.environ["PERSP"])
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(70)
    cam.location = (0, -d, 1.7)
    cam.rotation_euler = (math.radians(88.5), 0, 0)
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
paths = []

for view, deg in VIEWS:
    for name, arm, body in rigs:
        arm.rotation_mode = "XYZ"
        arm.rotation_euler = (0, 0, math.radians(deg))

    p = os.path.join(os.path.dirname(OUT), f"{PREFIX}_{view}.png")
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    paths.append(p)

print("LINEUP", *paths)
