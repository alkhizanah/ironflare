import bpy
import math
import random
import sys
from pathlib import Path

ROOT = Path("/home/siduck/ssd/frostline")
out = sys.argv[sys.argv.index("--") + 1]
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 64
sc.cycles.use_denoising = True
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
env = w.node_tree.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(str(ROOT / "pack/sky/frostline_sky.hdr"))
w.node_tree.links.new(env.outputs["Color"], w.node_tree.nodes["Background"].inputs["Color"])
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.5
sun.data.color = (1.0, 0.88, 0.72)
sun.rotation_euler = (math.radians(72), 0, math.radians(-140))
sc.collection.objects.link(sun)


def tiled(name, size, scale, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = (size[0], size[1], 1)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (size[0] / scale, size[1] / scale, 1)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    for key in ("albedo", "rough", "normal"):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(ROOT / f"pack/tex/{name}_{key}.png"))
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])

        if key == "albedo":
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        else:
            t.image.colorspace_settings.name = "Non-Color"

            if key == "rough":
                nt.links.new(t.outputs["Color"], b.inputs["Roughness"])
            else:
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nt.links.new(t.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])

    o.data.materials.append(m)


tiled("snow", (600, 600), 6)
tiled("slush", (14, 600), 7, (0, 0, 0.02))
cache = {}


def put(name, x, y, rot, s):
    if name not in cache:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(ROOT / f"pack/props/{name}.glb"))
        cache[name] = [o for o in bpy.data.objects if o not in before and o.type == "MESH"][0]
        src = cache[name]
        src.location = (x, y, 0)
        src.rotation_mode = "XYZ"
        src.rotation_euler = (math.radians(90) if False else src.rotation_euler[0], 0, rot)
        src.scale = (s, s, s)

        for m in src.data.materials:
            if m:
                m.surface_render_method = "DITHERED"

        return

    o = cache[name].copy()
    sc.collection.objects.link(o)
    o.location = (x, y, 0)
    o.rotation_euler = (cache[name].rotation_euler[0], 0, rot)
    o.scale = (s, s, s)


for i in range(320):
    side = random.choice((-1, 1))
    x = side * random.uniform(13, 70)
    y = random.uniform(-10, 300)
    if 70 < y < 160 and abs(x) < 40:
        continue
    put(random.choice(("fir_a", "fir_a", "sapling")), x, y, random.uniform(0, 6.28), random.uniform(0.75, 1.15))

for i in range(40):
    side = random.choice((-1, 1))
    x = side * random.uniform(9, 30)
    y = random.uniform(0, 250)
    put(random.choice(("rock_boulder", "rock_stone", "rock_crag", "stump", "log")), x, y, random.uniform(0, 6.28), random.uniform(0.8, 1.6))

put("rock_cliff", -40, 320, 0.3, 3.0)
put("chalet_big", 26, 90, 3.14, 1.0)
put("chalet_small", 24, 125, 3.0, 1.0)
put("cabin", -22, 150, 0.1, 1.0)
for k in range(12):
    put("snowbank", -9.6, 6 + k * 5.2, 1.5708, 1.0)
    put("snowbank", 9.6, 4 + k * 5.2, 1.5708, 1.0)
for k in range(5):
    put("avalanche", -16, 180 + k * 6.2, 1.5708, 1.0)
put("rock_slab", 36, 200, 2.0, 2.0)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 24
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (1.5, -12, 3.2)
cam.rotation_euler = (math.radians(86), 0, 0)
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("SCENE", out)
