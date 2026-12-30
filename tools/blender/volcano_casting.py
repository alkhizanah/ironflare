"""Make Ironflare's offline foundry master. Blender -b -t 4 -P this_file -- OUTPUT_DIR.

The square height field covers 1.04 m. +Y is at the top of the image.
The Z-up Blender model maps to Ironflare's (X, Z, -Y) coordinate system.
Only the baked surface maps are used by the realtime client.
"""

import json
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 12
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.render.resolution_x = 1400
sc.render.resolution_y = 1400
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.world = bpy.data.worlds.new("Workshop")
sc.world.color = (0.22, 0.22, 0.24)
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.film_transparent = False
sc.render.threads_mode = "FIXED"
sc.render.threads = 4


def material(name, color, metal, rough, corrosion=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    tree = m.node_tree
    bs = tree.nodes.get("Principled BSDF")

    def node(kind, x, y):
        q = tree.nodes.new("ShaderNode" + kind)
        q.location = (x, y)
        return q

    link = tree.links.new
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    co = node("TexCoord", -1050, 0)
    grain = node("TexNoise", -800, -300)
    grain.inputs["Scale"].default_value = 330
    grain.inputs["Detail"].default_value = 4
    link(co.outputs["Object"], grain.inputs["Vector"])
    bump = node("Bump", -200, -320)
    bump.inputs["Strength"].default_value = 0.49 if corrosion else 0.24
    bump.inputs["Distance"].default_value = 0.0013
    link(grain.outputs[0], bump.inputs["Height"])
    link(bump.outputs[0], bs.inputs["Normal"])
    wear = node("TexNoise", -785, 200)
    wear.inputs["Scale"].default_value = 7.6
    wear.inputs["Detail"].default_value = 9
    wear.inputs["Roughness"].default_value = 0.77
    link(co.outputs["Object"], wear.inputs["Vector"])
    dirt = node("Math", -525, 180)
    dirt.operation = "MULTIPLY_ADD"
    link(grain.outputs[0], dirt.inputs[0])
    dirt.inputs[1].default_value = 0.18
    link(wear.outputs[0], dirt.inputs[2])
    tint = node("ValToRGB", -260, 260)
    cr = tint.color_ramp
    cr.elements[0].position = 0.33
    cr.elements[0].color = (*(k * 0.28 for k in color), 1)
    cr.elements[1].position = 0.65
    cr.elements[1].color = (*(k * 1.3 for k in color), 1)
    if corrosion:
        for pos, c in [
            (0.676, (0.038, 0.023, 0.016, 1)),
            (0.697, (0.146, 0.047, 0.013, 1)),
            (0.738, (0.245, 0.075, 0.019, 1)),
            (0.81, (0.076, 0.020, 0.006, 1)),
        ]:
            cr.elements.new(pos).color = c
        cr2 = node("ValToRGB", -285, 600)
        cr2.color_ramp.elements[0].position = 0.64
        cr2.color_ramp.elements[0].color = (rough, rough, rough, 1)
        cr2.color_ramp.elements[1].position = 0.70
        cr2.color_ramp.elements[1].color = (0.78, 0.78, 0.78, 1)
        link(dirt.outputs[0], cr2.inputs[0])
        link(cr2.outputs[0], bs.inputs["Roughness"])
        chipped = node("Bump", -485, -510)
        chipped.inputs["Distance"].default_value = 0.0045
        chipped.inputs["Strength"].default_value = 0.65
        link(cr2.outputs[0], chipped.inputs["Height"])
        link(chipped.outputs[0], bump.inputs["Normal"])
    link(dirt.outputs[0], tint.inputs["Fac"])
    link(tint.outputs[0], bs.inputs["Base Color"])
    return m


iron = material("Weathered cast iron", (0.103, 0.088, 0.082), 0.81, 0.405, 1)
steel = material("Burnished rim", (0.19, 0.176, 0.166), 0.85, 0.335, 1)
oxide = material("Deposited oxide", (0.145, 0.049, 0.018), 0.32, 0.65, 1)
dark = material("Stud ends", (0.075, 0.069, 0.063), 0.72, 0.45, 1)
zinc = material("Worn hardware", (0.138, 0.116, 0.098), 0.82, 0.38, 1)


def mesh(name, v, f, m, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(v, [], f)
    data.update()
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    data.materials.append(m)
    data.polygons.foreach_set("use_smooth", [smooth] * len(f))
    return ob


def bevel(ob, w, n=4):
    mod = ob.modifiers.new("Forged edge", "BEVEL")
    mod.width = w
    mod.segments = n
    mod.harden_normals = True
    mod = ob.modifiers.new("Planar faces", "WEIGHTED_NORMAL")
    mod.keep_sharp = True


def box(name, pos, size, m, w):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(m)
    bevel(ob, w, 6)
    return ob


def turn(name, profile, m, n=160, x=0, y=0, close=False, ripple=0):
    v = []
    for r, z in profile:
        for i in range(n):
            a = tau * i / n
            d = r + ripple * (
                sin(3 * a + z * 5)
                + 0.56 * sin(a * 11 - z * 3)
                + 0.21 * sin(a * 31 + z * 7)
            )
            v.append((x + d * cos(a), y + d * sin(a), z))
    faces = []
    for j in range(len(profile) - 1 + int(close)):
        a = j * n
        b = (j + 1) % len(profile) * n
        for i in range(n):
            k = (i + 1) % n
            faces.append((a + i, a + k, b + k, b + i))
    if not close:
        faces.extend([tuple(reversed(range(n))), tuple(range(len(v) - n, len(v)))])
    obj = mesh(name, v, faces, m)
    if not close:
        for j in (-1, -2):
            obj.data.polygons[j].use_smooth = False
    return obj


def bead(name, r, z, w, m, x=0, y=0, n=160):
    return turn(
        name,
        [(r + w * cos(i * tau / 12), z + w * sin(i * tau / 12)) for i in range(12)],
        m,
        n,
        x,
        y,
        True,
    )


def stroke(name, points, width, z, m, loop=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = width
    data.bevel_resolution = 4
    data.use_fill_caps = True
    path = data.splines.new("POLY")
    path.points.add(len(points) - 1)
    for p, (x, y) in zip(path.points, points):
        p.co = (x, y, z, 1)
    path.use_cyclic_u = loop
    ob = bpy.data.objects.new(name, data)
    sc.collection.objects.link(ob)
    data.materials.append(m)
    return ob


box("Anchor plate", (0, 0, 0.035), (1.04, 1.04, 0.07), iron, 0.015)
box("Bed gasket", (0, 0, 0.004), (1.021, 1.021, 0.008), dark, 0.003)
profile = [
    (0.395, 0.066),
    (0.405, 0.073),
    (0.406, 0.081),
    (0.402, 0.09),
    (0.39, 0.097),
    (0.362, 0.101),
    (0.353, 0.104),
    (0.339, 0.112),
    (0.322, 0.125),
    (0.308, 0.146),
    (0.298, 0.163),
    (0.289, 0.184),
    (0.28, 0.211),
    (0.274, 0.245),
    (0.269, 0.289),
    (0.266, 0.336),
    (0.265, 0.381),
    (0.266, 0.4),
    (0.269, 0.418),
    (0.275, 0.436),
    (0.284, 0.449),
    (0.296, 0.459),
    (0.312, 0.469),
    (0.351, 0.482),
    (0.404, 0.499),
    (0.428, 0.511),
    (0.446, 0.523),
    (0.46, 0.54),
    (0.472, 0.56),
    (0.477, 0.58),
    (0.479, 0.599),
    (0.479, 0.632),
    (0.478, 0.648),
    (0.475, 0.661),
    (0.469, 0.676),
    (0.46, 0.69),
    (0.446, 0.701),
    (0.427, 0.711),
    (0.401, 0.719),
    (0.38, 0.723),
    (0.355, 0.726),
    (0.349, 0.725),
    (0.345, 0.722),
    (0.343, 0.720),
    (0.34, 0.721),
    (0.337, 0.727),
    (0.33, 0.731),
    (0.319, 0.732),
    (0.311, 0.731),
    (0.304, 0.726),
    (0.299, 0.724),
    (0.292, 0.724),
    (0.279, 0.726),
    (0.26, 0.727),
    (0.22, 0.728),
    (0.19, 0.729),
    (0.12, 0.730),
    (0.06, 0.731),
    (0.014, 0.731),
]
turn("Ductile iron casting", profile, iron, 192, ripple=0.0008)
bead("Foot weld", 0.405, 0.074, 0.006, oxide)
bead("Foot detail", 0.389, 0.097, 0.002, steel)
bead("Worn crown", 0.321, 0.731, 0.0020, iron)
bead("Outer crease", 0.343, 0.722, 0.0014, oxide)
bead("Cap edge", 0.4785, 0.629, 0.0021, steel)
bead("Lower shoulder", 0.477, 0.586, 0.0022, iron)
# Shallow rope scores follow the real taper of the casting.
for j in range(19):
    z = 0.204 + j * 0.010
    r = float(
        np.interp(
            z,
            [0.184, 0.211, 0.245, 0.289, 0.336, 0.381, 0.4],
            [0.289, 0.28, 0.274, 0.269, 0.266, 0.265, 0.266],
        )
    )
    bead("Abrasion", r - 0.00018, z, 0.00052, iron if j % 3 else steel, n=160)
# Raised cast anchor, with the bottom of each fluke merging into the crown.
z = 0.730
stroke(
    "Anchor eye",
    [
        (0.037 * cos(a), 0.197 + 0.037 * sin(a))
        for a in np.linspace(0, tau, 80, endpoint=False)
    ],
    0.009,
    z,
    iron,
    True,
)
stroke("Shank", [(0, 0.161), (0, -0.188)], 0.014, z, iron)
stroke("Stock", [(-0.116, 0.091), (0.116, 0.091)], 0.011, z, iron)
stroke(
    "Crown",
    [(0.202 * cos(a), 0.024 + 0.207 * sin(a)) for a in np.linspace(3.54, 5.885, 80)],
    0.014,
    z,
    iron,
)
for sign in (-1, 1):
    stroke(
        "Fluke",
        [(sign * 0.137, -0.067), (sign * 0.194, -0.030), (sign * 0.212, -0.096)],
        0.012,
        z,
        iron,
    )
for x in (-0.42, 0.42):
    for y in (-0.42, 0.42):
        turn(
            "Machined washer",
            [
                (0.071, 0.069),
                (0.074, 0.072),
                (0.074, 0.079),
                (0.071, 0.081),
                (0.031, 0.081),
                (0.03, 0.07),
            ],
            steel,
            80,
            x,
            y,
            True,
        )
        bead("Washer seat", 0.071, 0.071, 0.0025, oxide, x, y, 72)
        nut = turn("Hex nut", [(0.056, 0.081), (0.056, 0.12)], zinc, 6, x, y)
        for face in nut.data.polygons:
            face.use_smooth = False
        bevel(nut, 0.004)
        turn(
            "Anchor stud",
            [(0.028, 0.117), (0.028, 0.136), (0.026, 0.139)],
            dark,
            64,
            x,
            y,
        )
        v = []
        for i in range(221):
            a = tau * i / 48
            for r, offset in [(0.0275, -0.0017), (0.030, 0), (0.0275, 0.0017)]:
                v.append(
                    (x + r * cos(a), y + r * sin(a), 0.118 + 0.0042 * i / 48 + offset)
                )
        mesh(
            "Cut helix",
            v,
            [
                (i * 3 + k, i * 3 + k + 3, i * 3 + k + 4, i * 3 + k + 1)
                for i in range(220)
                for k in range(2)
            ],
            steel,
        )
        stroke("Stud head", [(x - 0.011, y), (x + 0.011, y)], 0.0016, 0.139, steel)
# Capture actual evaluated surface heights, including fillets, studs and type.
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
vertices = []
polygons = []
tris = 0
for ob in list(sc.objects):
    ev = ob.evaluated_get(deps)
    geo = ev.to_mesh()
    base = len(vertices)
    vertices.extend([ev.matrix_world @ v.co for v in geo.vertices])
    polygons.extend([tuple(i + base for i in f.vertices) for f in geo.polygons])
    tris += sum(len(f.vertices) - 2 for f in geo.polygons)
    ev.to_mesh_clear()
stats = {"triangles": tris, "vertices": len(vertices), "objects": len(sc.objects)}
print("CASTING", stats, flush=True)
(out / "mesh.json").write_text(json.dumps(stats))
bvh = BVHTree.FromPolygons(vertices, polygons)
size = 1024
coord = ((np.arange(size) + 0.5) / size - 0.5) * 1.04
field = np.zeros((size, size), dtype=np.float32)
for row, y in enumerate(coord[::-1]):
    for col, x in enumerate(coord):
        hit = bvh.ray_cast((x, y, 1), (0, 0, -1), 1.1)[0]
        if hit is not None:
            field[row, col] = hit.z
np.save(out / "iron.npy", field)
print("Height field complete", flush=True)
floor = material("Slate ground", (0.034, 0.033, 0.034), 0.06, 0.74)
box("Studio floor", (0, 0, -0.028), (200, 200, 0.055), floor, 0.002)


def aim(ob, point=(0, 0, 0.34)):
    ob.rotation_euler = (
        (Vector(point) - ob.location).to_track_quat("-Z", "Y").to_euler()
    )


bpy.ops.object.camera_add(location=(1.12, -4.12, 2.45))
cam = bpy.context.object
aim(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = 1.39
sc.camera = cam
for pos, power, size, color in [
    ((-2, -0.95, 1.7), 245, 1.25, (1, 0.89, 0.80)),
    ((1.7, 1.6, 1.6), 115, 1.36, (0.58, 0.76, 1)),
    ((-0.65, 0.95, 1.0), 24, 0.65, (1, 0.65, 0.42)),
    ((1, -1.8, 1.8), 37, 1.85, (0.94, 0.94, 1)),
]:
    bpy.ops.object.light_add(type="AREA", location=pos)
    light = bpy.context.object
    light.data.energy = power
    light.data.shape = "DISK"
    light.data.size = size
    light.data.color = color
    aim(light)
bpy.ops.object.select_all(action="DESELECT")
sc.render.filepath = "//solid.png"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "bollard.blend"), compress=True)
sc.render.filepath = str(out / "solid.png")
bpy.ops.render.render(write_still=True)
wire = bpy.data.materials.new("Inspection wire")
wire.use_nodes = True
tree = wire.node_tree
bs = tree.nodes.get("Principled BSDF")
edges = tree.nodes.new("ShaderNodeWireframe")
edges.use_pixel_size = True
edges.inputs[0].default_value = 0.64
mix = tree.nodes.new("ShaderNodeMixRGB")
mix.inputs[1].default_value = (0.013, 0.027, 0.040, 1)
mix.inputs[2].default_value = (0.34, 0.76, 1, 1)
tree.links.new(edges.outputs[0], mix.inputs[0])
tree.links.new(mix.outputs[0], bs.inputs["Base Color"])
for ob in sc.objects:
    if ob.type in ("MESH", "CURVE", "FONT") and ob.name != "Studio floor":
        ob.data.materials[0] = wire
sc.render.filepath = str(out / "wire.png")
sc.cycles.samples = 5
bpy.ops.render.render(write_still=True)
