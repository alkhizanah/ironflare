import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
src, body_tex, wheel_tex, out = args

S = 2.40578
X0 = -0.033
LIFT = 0.696
AXLE = 1.374
WZ = 0.40
R = 0.40
HALF_W = 0.16
TRACK = 1.072 - HALF_W
BODY_TRIS = 12000
LOD_TRIS = 3000

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
body = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
body.name = "hypercar"
me = body.data
for v in me.vertices:
    c = body.matrix_world @ v.co
    v.co = Vector((c.x * S - X0, c.y * S, c.z * S + LIFT))
body.matrix_world.identity()

bm = bmesh.new()
bm.from_mesh(me)
cut = []
for f in bm.faces:
    for yc in (-AXLE, AXLE):
        if all((v.co.y - yc) ** 2 + (v.co.z - WZ) ** 2 < 0.405 ** 2 and abs(v.co.x) > 0.6 for v in f.verts):
            cut.append(f)
            break
bmesh.ops.delete(bm, geom=cut, context="FACES")
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(me)
bm.free()
print("cut", len(cut), "left", len(me.polygons))

img = bpy.data.images.load(body_tex)
mat = me.materials[0]
for n in mat.node_tree.nodes:
    if n.type == "TEX_IMAGE":
        n.image = img
    if n.type == "BSDF_PRINCIPLED":
        n.inputs["Roughness"].default_value = 0.6
        n.inputs["Metallic"].default_value = 0.0

def decimate(ob, tris):
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = tris / len(ob.data.polygons)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="d")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(ob.data)
    bm.free()

def white(ob):
    ca = ob.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for d in ca.data:
        d.color = (1, 1, 1, 1)
    ob.data.color_attributes.active_color = ca

lod = body.copy()
lod.data = body.data.copy()
lod.name = "hypercar_lod"
bpy.context.scene.collection.objects.link(lod)
decimate(body, BODY_TRIS)
decimate(lod, LOD_TRIS)
for ob in (body, lod):
    for p in ob.data.polygons:
        p.use_smooth = True
    white(ob)
lodmat = bpy.data.materials.new("hypercar_lod")
lodmat.use_nodes = True
lod.data.materials.clear()
lod.data.materials.append(lodmat)

def lathe(bm, uv, profile, segs, uvf):
    rings = []
    for i in range(segs + 1):
        a = i / segs * 2 * math.pi
        ring = []
        for k, (x, r) in enumerate(profile):
            ring.append((bm.verts.new((x, math.cos(a) * r, math.sin(a) * r)) if i < segs else None, uvf(i / segs, k, x, r, a)))
        rings.append(ring)
    for i in range(segs):
        for k in range(len(profile) - 1):
            a0, b0 = rings[i][k], rings[i][k + 1]
            nxt = rings[(i + 1) % segs]
            a1, b1 = nxt[k], nxt[k + 1]
            u1 = rings[i + 1]
            f = bm.faces.new((a0[0], b0[0], b1[0], a1[0]))
            for loop, t in zip(f.loops, (a0[1], b0[1], u1[k + 1][1], u1[k][1])):
                loop[uv].uv = t

def wheel():
    me = bpy.data.meshes.new("wheel")
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    segs = 24
    h = HALF_W
    tyre = [(-h, 0.272), (-h - 0.006, 0.31), (-h + 0.004, 0.35), (-h + 0.03, 0.378), (-h + 0.07, R), (h - 0.07, R), (h - 0.03, 0.378), (h - 0.004, 0.35), (h + 0.006, 0.31), (h, 0.272)]
    tv = [0.505, 0.6, 0.68, 0.72, 0.78, 0.94, 0.97, 0.985, 0.99, 0.995]
    lathe(bm, uv, tyre, segs, lambda t, k, x, r, a: (t * 4, tv[k]))
    rim = [(-h + 0.004, 0.272), (-h + 0.012, 0.262), (-h + 0.035, 0.245), (-h + 0.06, 0.15), (-h + 0.05, 0.07), (-h + 0.04, 0.03), (-h + 0.035, 0.0005)]
    def rim_uv(t, k, x, r, a):
        return (0.25 + math.cos(a) * r / 0.272 * 0.25, 0.25 - math.sin(a) * r / 0.272 * 0.25)
    lathe(bm, uv, rim, segs, rim_uv)
    back = [(h - 0.01, 0.272), (h - 0.01, 0.0005)]
    lathe(bm, uv, back, segs, lambda t, k, x, r, a: (0.75, 0.25))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    flip = []
    for f in bm.faces:
        c = f.calc_center_median()
        n = f.normal
        r = math.hypot(c.y, c.z)
        if r > 0.275:
            want = n.dot(c) > 0
        elif c.x < 0:
            want = n.x < 0
        else:
            want = n.x > 0
        if not want:
            flip.append(f)
    bmesh.ops.reverse_faces(bm, faces=flip)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("wheel", me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new("wheel")
    m.use_nodes = True
    tex = m.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(wheel_tex)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    m.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    white(ob)
    return ob

wh = wheel()

def export(ob, path, images=True):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    kw = dict(filepath=path, use_selection=True, export_format="GLB", export_yup=True, export_apply=True, export_normals=True, export_texcoords=True, export_materials="EXPORT" if images else "PLACEHOLDER")
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE")
    except TypeError:
        bpy.ops.export_scene.gltf(**kw, export_colors=True)

export(body, out + "/body.glb")
export(lod, out + "/body.lod1.glb", images=False)
export(wh, out + "/wheel.glb")
for ob in (body, lod, wh):
    print("STATS", ob.name, len(ob.data.polygons), len(ob.data.vertices), [round(v, 3) for v in ob.dimensions])
