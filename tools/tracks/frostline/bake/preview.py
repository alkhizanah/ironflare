import bpy
import math
import sys
from pathlib import Path

ROOT = Path("/home/siduck/ssd/frostline")
args = sys.argv[sys.argv.index("--") + 1 :]
out = args[0]
names = args[1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x = 1600
sc.render.resolution_y = 900
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(str(ROOT / "pack/sky/frostline_sky.hdr"))
w.node_tree.links.new(env.outputs["Color"], w.node_tree.nodes["Background"].inputs["Color"])
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0
sun.data.color = (1.0, 0.9, 0.75)
sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(72), 0, math.radians(-150))
sc.collection.objects.link(sun)
bpy.ops.mesh.primitive_plane_add(size=200)
g = bpy.context.object
gm = bpy.data.materials.new("g")
gm.use_nodes = True
nt = gm.node_tree
b = nt.nodes["Principled BSDF"]
coord = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (40, 40, 40)
nt.links.new(coord.outputs["UV"], mp.inputs["Vector"])

for key, inp in (("albedo", "Base Color"), ("rough", "Roughness")):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(str(ROOT / f"pack/tex/snow_{key}.png"))

    if key != "albedo":
        t.image.colorspace_settings.name = "Non-Color"

    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    nt.links.new(t.outputs["Color"], b.inputs[inp])

g.data.materials.append(gm)
x = 0.0
objs = []

for n in names:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / f"pack/props/{n}.glb"))
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    width = max(max(o.dimensions.x, o.dimensions.y) for o in new)

    for o in new:
        o.location.x += x + width / 2

    x += width + 1.5
    objs += new

tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 35
sc.collection.objects.link(cam)
sc.camera = cam
cx = x / 2
dist = max(x * 0.75, 8)
cam.location = (cx - dist * 0.35, -dist, dist * 0.3)
cam.rotation_euler = (math.radians(78), 0, math.radians(-18))
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("PREVIEW", out, "tris", tris)
