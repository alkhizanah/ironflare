import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "kit"))

import bmesh
import bpy
import dfkit as k
from mathutils import Matrix, Vector

OUT = os.environ.get("OUT", "/tmp/dfkit")
SIZE = int(os.environ.get("TEX", "512"))

PAINT = (0.2, 0.215, 0.155)
STEEL = (0.09, 0.096, 0.104)
BARE = (0.29, 0.295, 0.3)
DEEP = (0.012, 0.012, 0.014)
BAND = (0.72, 0.34, 0.04)
LENS = (0.05, 0.16, 0.24)
CREAM = (0.58, 0.55, 0.47)
SOOT = (0.03, 0.026, 0.024)

FRONT = Vector((0, -1, 0))


class Part:
    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Base")

    def tint(self, faces, rgb, smooth=False):
        for f in faces:
            f.smooth = smooth

            for l in f.loops:
                l[self.col] = (*rgb, 1)

    def lathe(self, at, axis, rings, sides=16, closed=False):
        axis = axis.normalized()
        side = axis.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 0.1 else Vector((1, 0, 0))
        up = side.cross(axis)
        last = None

        for t, r, rgb in rings:
            if r <= 0:
                now = [self.bm.verts.new(at + axis * t)]
            else:
                now = [self.bm.verts.new(at + axis * t + (side * math.cos(a) + up * math.sin(a)) * r) for a in (2 * math.pi * i / sides for i in range(sides))]

            if last:
                made = []

                for i in range(sides):
                    j = (i + 1) % sides
                    a = last if len(last) == 1 else [last[i], last[j]]
                    b = now if len(now) == 1 else [now[j], now[i]]
                    made.append(self.bm.faces.new([*reversed(b), *reversed(a)]))

                self.tint(made, rgb, True)

            last = now

    def slab(self, lo, hi, rgb, bevel=0.012, taper=(1, 1), turn=0, about=None):
        lo, hi = Vector(lo), Vector(hi)
        mid = (lo + hi) / 2
        half = (hi - lo) / 2
        b = min(bevel, half.x * 0.6, half.y * 0.6)
        layers = [(-half.z, 0, 1, 1), (half.z - b, 0, *taper), (half.z, b, *taper)]
        spin = Matrix.Rotation(turn, 4, "X")
        origin = Vector(about) if about else mid
        rows = []

        for z, inset, tx, ty in layers:
            x, y = half.x * tx - inset, half.y * ty - inset
            pts = [(-x + b, -y), (x - b, -y), (x, -y + b), (x, y - b), (x - b, y), (-x + b, y), (-x, y - b), (-x, -y + b)]
            rows.append([self.bm.verts.new(origin + spin @ (mid + Vector((px, py, z)) - origin)) for px, py in pts])

        made = [self.bm.faces.new([rows[r][i], rows[r][(i + 1) % 8], rows[r + 1][(i + 1) % 8], rows[r + 1][i]]) for r in range(2) for i in range(8)]
        made.append(self.bm.faces.new(rows[2]))
        made.append(self.bm.faces.new(list(reversed(rows[0]))))
        self.tint(made, rgb)

    def bar(self, lo, hi, rgb):
        v = [self.bm.verts.new((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]

        self.tint([self.bm.faces.new([v[i] for i in f]) for f in ((0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6))], rgb)

    def object(self):
        me = bpy.data.meshes.new(self.name)

        bmesh.ops.triangulate(self.bm, faces=self.bm.faces[:])
        self.bm.normal_update()

        for e in self.bm.edges:
            e.smooth = len(e.link_faces) == 2 and all(f.smooth for f in e.link_faces) and e.calc_face_angle(0) < math.radians(53)

        self.bm.to_mesh(me)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)

        return ob


def tube(p, x, z, front, back, r, sides=12):
    at = Vector((x, 0, z))

    p.lathe(at, FRONT, [
        (back + 0.16, r * 0.62, SOOT),
        (back, r * 0.76, SOOT),
        (back, r * 1.05, SOOT),
        (back + 0.05, r * 1.02, STEEL),
        (back + 0.32, r, PAINT),
        (back + 0.33, r * 1.09, STEEL),
        (back + 0.365, r * 1.09, STEEL),
        (back + 0.375, r, STEEL),
        (front - 0.25, r, PAINT),
        (front - 0.21, r, BAND),
        (front - 0.055, r * 1.1, STEEL),
        (front, r * 1.1, STEEL),
        (front, r * 0.86, BARE),
        (front - 0.2, r * 0.8, DEEP),
    ], sides)


def seat():
    p = Part("seat")

    p.slab((-0.27, -0.2, -0.07), (0.27, 0.2, 0.022), STEEL, 0.02, (0.94, 0.92))
    p.slab((-0.33, -0.255, -0.09), (-0.2, 0.255, 0.012), PAINT, 0.02, (0.86, 0.96))
    p.slab((0.2, -0.255, -0.09), (0.33, 0.255, 0.012), PAINT, 0.02, (0.86, 0.96))

    for x in (-0.262, 0.262):
        for y in (-0.19, 0.19):
            p.lathe(Vector((x, y, 0.006)), Vector((0, 0, 1)), [(0, 0.021, BARE), (0.015, 0.019, BARE), (0.015, 0, BARE)], 5)

    p.lathe(Vector((0, 0, 0.015)), Vector((0, 0, 1)), [(0, 0.17, BARE), (0.028, 0.165, BARE), (0.03, 0, STEEL)], 14)

    return p


def yoke():
    p = Part("yoke")

    p.lathe(Vector((0, 0, 0.034)), Vector((0, 0, 1)), [(0, 0.145, PAINT), (0.03, 0.14, PAINT), (0.036, 0, PAINT)], 14)
    p.slab((-0.082, -0.05, 0.06), (0.082, 0.05, 0.135), PAINT, 0.012, (0.9, 0.86))

    for s in (-1, 1):
        p.slab((min(s * 0.082, s * 0.106), -0.055, 0.055), (max(s * 0.082, s * 0.106), 0.055, 0.25), STEEL, 0.01, (1, 0.62))
        p.lathe(Vector((s * 0.1, 0, 0.215)), Vector((s, 0, 0)), [(0, 0.034, BARE), (0.014, 0.032, BARE), (0.014, 0, BARE)], 8)

    return p


def head():
    p = Part("head")

    p.slab((-0.074, -0.18, -0.052), (0.074, 0.22, 0.066), PAINT, 0.014, (0.86, 0.94))
    p.slab((-0.05, -0.1, 0.066), (0.05, 0.03, 0.13), STEEL, 0.012, (0.88, 0.9))
    p.lathe(Vector((0, -0.095, 0.098)), FRONT, [(0, 0.027, STEEL), (0.022, 0.027, STEEL), (0.012, 0.018, BARE), (0.012, 0, LENS)], 8)
    p.lathe(Vector((0, -0.17, -0.004)), FRONT, [(0, 0.034, STEEL), (0.2, 0.031, STEEL), (0.21, 0.014, BARE), (0.4, 0.013, STEEL), (0.402, 0.02, STEEL), (0.46, 0.02, STEEL), (0.44, 0, DEEP)], 7)
    p.slab((0.074, 0.02, -0.04), (0.112, 0.15, 0.05), STEEL, 0.01, (0.9, 0.9))

    for s in (-1, 1):
        for y in (-0.12, 0.13):
            p.bar((min(s * 0.06, s * 0.16), y - 0.03, -0.03), (max(s * 0.06, s * 0.16), y + 0.03, 0.03), STEEL)

        tube(p, s * 0.205, 0.01, 0.56, -0.5, 0.079)

    return p


def arm():
    p = Part("arm")

    p.slab((-0.27, -0.045, -0.1), (0.02, 0.045, -0.07), STEEL, 0.01)
    p.slab((-0.27, -0.07, -0.13), (-0.22, 0.07, -0.02), PAINT, 0.012)
    p.slab((-0.03, -0.04, -0.09), (0.03, 0.04, -0.045), PAINT, 0.01, (0.8, 0.8))
    p.lathe(Vector((0, 0, -0.075)), Vector((0, 0, 1)), [(0, 0.036, BARE), (0.03, 0.034, BARE), (0.03, 0, STEEL)], 10)

    return p


def single():
    p = Part("single")

    tube(p, 0, 0, 0.5, -0.45, 0.062)
    p.slab((-0.028, -0.13, 0.05), (0.028, 0.02, 0.105), STEEL, 0.01, (0.85, 0.9))
    p.lathe(Vector((0, -0.125, 0.08)), FRONT, [(0, 0.021, STEEL), (0.016, 0.021, STEEL), (0.016, 0.016, BARE), (0.008, 0.014, LENS), (0.008, 0, LENS)], 8)
    p.slab((-0.035, -0.09, -0.074), (0.035, 0.09, -0.04), PAINT, 0.01)
    p.lathe(Vector((-0.075, -0.1, 0.018)), FRONT, [(0, 0.022, STEEL), (0.16, 0.02, STEEL), (0.165, 0.01, BARE), (0.33, 0.009, STEEL), (0.332, 0.015, STEEL), (0.37, 0.015, STEEL), (0.355, 0, DEEP)], 7)
    p.slab((-0.1, -0.1, -0.012), (-0.045, 0.1, 0.044), STEEL, 0.01)

    return p


def nose():
    p = Part("nose")

    p.lathe(Vector((0, 0, 0)), FRONT, [(-0.1, 0.05, STEEL), (-0.03, 0.05, BAND), (0.0, 0.05, CREAM), (0.03, 0.043, CREAM), (0.062, 0.026, STEEL), (0.076, 0, LENS)], 9)

    return p


def material(image):
    m = bpy.data.materials.new("launcher")
    m.use_nodes = True
    t = m.node_tree
    n = t.nodes
    n.clear()

    def node(kind, **kw):
        q = n.new(kind)

        for a, v in kw.items():
            setattr(q, a, v)

        return q

    out = node("ShaderNodeOutputMaterial")
    emit = node("ShaderNodeEmission")
    base = node("ShaderNodeVertexColor", layer_name="Base")
    place = node("ShaderNodeTexCoord")
    fine = node("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 34
    fine.inputs["Detail"].default_value = 7
    wide = node("ShaderNodeTexNoise")
    wide.inputs["Scale"].default_value = 9
    wide.inputs["Detail"].default_value = 5
    ao = node("ShaderNodeAmbientOcclusion", samples=24)
    ao.inputs["Distance"].default_value = 0.12
    bevel = node("ShaderNodeBevel", samples=12)
    bevel.inputs["Radius"].default_value = 0.0065
    geo = node("ShaderNodeNewGeometry")
    dot = node("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    edge = node("ShaderNodeMapRange")
    edge.inputs["From Min"].default_value = 0.985
    edge.inputs["From Max"].default_value = 0.86
    chips = node("ShaderNodeMapRange")
    chips.inputs["From Min"].default_value = 0.44
    chips.inputs["From Max"].default_value = 0.6
    worn = node("ShaderNodeMath", operation="MULTIPLY")
    spots = node("ShaderNodeMapRange")
    spots.inputs["From Min"].default_value = 0.66
    spots.inputs["From Max"].default_value = 0.71
    spots.inputs["To Max"].default_value = 0.55
    most = node("ShaderNodeMath", operation="MAXIMUM")
    tone = node("ShaderNodeMapRange")
    tone.inputs["To Min"].default_value = 0.62
    tone.inputs["To Max"].default_value = 1.5
    toned = node("ShaderNodeVectorMath", operation="SCALE")
    mixed = node("ShaderNodeMix", data_type="RGBA")
    bare = node("ShaderNodeRGB")
    bare.outputs[0].default_value = (0.46, 0.465, 0.47, 1)
    dust = node("ShaderNodeMix", data_type="RGBA")
    dusty = node("ShaderNodeRGB")
    dusty.outputs[0].default_value = (0.24, 0.2, 0.15, 1)
    settle = node("ShaderNodeMath", operation="MULTIPLY")
    settle.inputs[1].default_value = 0.2
    dark = node("ShaderNodeMapRange")
    dark.inputs["To Min"].default_value = 0.22
    final = node("ShaderNodeVectorMath", operation="SCALE")
    k_ = t.links.new

    for q in (fine, wide):
        k_(place.outputs["Object"], q.inputs["Vector"])

    k_(bevel.outputs[0], dot.inputs[0])
    k_(geo.outputs["Normal"], dot.inputs[1])
    k_(dot.outputs["Value"], edge.inputs["Value"])
    k_(fine.outputs[0], chips.inputs["Value"])
    k_(edge.outputs[0], worn.inputs[0])
    k_(chips.outputs[0], worn.inputs[1])
    k_(fine.outputs[0], spots.inputs["Value"])
    k_(worn.outputs[0], most.inputs[0])
    k_(spots.outputs[0], most.inputs[1])
    k_(wide.outputs[0], tone.inputs["Value"])
    k_(base.outputs[0], toned.inputs[0])
    k_(tone.outputs[0], toned.inputs["Scale"])
    k_(wide.outputs[0], settle.inputs[0])
    k_(settle.outputs[0], dust.inputs[0])
    k_(toned.outputs[0], dust.inputs[6])
    k_(dusty.outputs[0], dust.inputs[7])
    k_(most.outputs[0], mixed.inputs[0])
    k_(dust.outputs[2], mixed.inputs[6])
    k_(bare.outputs[0], mixed.inputs[7])
    k_(ao.outputs["AO"], dark.inputs["Value"])
    k_(mixed.outputs[2], final.inputs[0])
    k_(dark.outputs[0], final.inputs["Scale"])
    k_(final.outputs[0], emit.inputs[0])
    k_(emit.outputs[0], out.inputs[0])

    tex = node("ShaderNodeTexImage", image=image)
    n.active = tex

    return m, emit, out, tex


k.reset()
obs = [f().object() for f in (seat, yoke, head, arm, single, nose)]
image = bpy.data.images.new("launcher", SIZE, SIZE)
mat, emit, out, tex = material(image)

for ob in obs:
    ob.data.materials.append(mat)
    ob.data.uv_layers.new(name="UVMap")

bpy.ops.object.select_all(action="DESELECT")

for ob in obs:
    ob.select_set(True)

bpy.context.view_layer.objects.active = obs[0]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(58), island_margin=0.004, scale_to_bounds=False)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=0.006, rotate=True)
bpy.ops.object.mode_set(mode="OBJECT")

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = int(os.environ.get("SAMPLES", "48"))
sc.cycles.device = "CPU"
sc.render.bake.margin = 6

for i, ob in enumerate(obs):
    ob.location.z = i * 3

for i, ob in enumerate(obs):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sc.render.bake.use_clear = i == 0
    bpy.ops.object.bake(type="EMIT")

for ob in obs:
    ob.location.z = 0

os.makedirs(OUT, exist_ok=True)
image.filepath_raw = os.path.join(OUT, "launcher.png")
image.file_format = "PNG"
image.save()
image.pack()

plain = bpy.data.materials.new("painted")
plain.use_nodes = True
pic = plain.node_tree.nodes.new("ShaderNodeTexImage")
pic.image = image
body = plain.node_tree.nodes["Principled BSDF"]
plain.node_tree.links.new(pic.outputs[0], body.inputs["Base Color"])
body.inputs["Metallic"].default_value = 0.35
body.inputs["Roughness"].default_value = 0.48

for ob in obs:
    ob.data.materials.clear()
    ob.data.materials.append(plain)
    ob.data.attributes.remove(ob.data.attributes["Base"])
    print("STATS", ob.name, "tris", len(ob.data.polygons), "size", [round(v, 3) for v in ob.dimensions])

def joined(name, parts):
    copies = []

    for ob, at in parts:
        c = ob.copy()
        c.data = ob.data.copy()
        c.location = Vector(at)
        sc.collection.objects.link(c)
        copies.append(c)

    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")

    for c in copies:
        c.select_set(True)

    bpy.context.view_layer.objects.active = copies[0]
    bpy.ops.object.join()
    copies[0].name = name

    return copies[0]


far = [
    joined("foot", [(obs[0], (0, 0, 0)), (obs[1], (0, 0, 0))]),
    joined("tubes", [(obs[2], (0, 0, 0)), (obs[5], (-0.205, -0.47, 0.01)), (obs[5], (0.205, -0.47, 0.01))]),
    joined("tube", [(obs[4], (0, 0, 0)), (obs[5], (0, -0.42, 0)), (obs[3], (0, 0, 0))]),
]

for ob in obs + far:
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, ob.name + ".glb"), export_format="GLB", use_selection=True, export_yup=True, export_apply=True, export_image_format="AUTO" if ob.name == "head" else "NONE", export_tangents=False)

for ob in far:
    bpy.data.objects.remove(ob)


def lit(name, energy, turn, size):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = energy
    light.size = size
    ob = bpy.data.objects.new(name, light)
    ob.location = Vector(turn)
    ob.rotation_euler = (-Vector(turn)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(ob)


sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.56, 0.62, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
lit("key", 90, (2, -2.4, 3), 1.2)
lit("rim", 60, (-2, 2.4, 1.6), 1.6)

head_ob, yoke_ob, seat_ob, arm_ob, single_ob, nose_ob = obs[2], obs[1], obs[0], obs[3], obs[4], obs[5]
head_ob.location.z = 0.215
noses = [nose_ob]

for s in (-1, 1):
    q = nose_ob if s < 0 else nose_ob.copy()
    q.location = (s * 0.205, -0.5, 0.225)

    if s > 0:
        sc.collection.objects.link(q)

arm_ob.location = (1.15, 0, 0.12)
single_ob.location = (1.15, 0, 0.12)
cam = bpy.data.cameras.new("c")
cam.lens = 60
eye = bpy.data.objects.new("c", cam)
sc.collection.objects.link(eye)
sc.camera = eye
sc.render.resolution_x, sc.render.resolution_y = 1200, 700
sc.cycles.samples = 40
sc.view_settings.view_transform = "Standard"

for i, at in enumerate([(1.9, -2.3, 1.3), (-1.2, 2.6, 1.4)]):
    eye.location = Vector(at) + Vector((0.45, 0, 0))
    eye.rotation_euler = (Vector((0.45, 0, 0.12)) - eye.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"view{i}.png")
    bpy.ops.render.render(write_still=True)
