import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import vmhandgeo as hg
import vmhandposes as hp

MODE = os.environ.get("MODE", "preview")
OUT = os.path.expanduser(os.environ.get("OUT", "~/.cache/df-patches/hands/work"))
ONLY = [p for p in os.environ.get("POSES", "").split(",") if p]

PART_COLORS = {
    "palm": (0.08, 0.08, 0.09),
    "index": (0.1, 0.1, 0.11),
    "middle": (0.1, 0.1, 0.11),
    "ring": (0.1, 0.1, 0.11),
    "pinky": (0.1, 0.1, 0.11),
    "thumb": (0.1, 0.1, 0.11),
    "pad": (0.2, 0.2, 0.2),
    "cuff": (0.07, 0.07, 0.08),
    "strap": (0.14, 0.14, 0.15),
    "tab": (0.16, 0.16, 0.17),
    "sleeve": (0.12, 0.16, 0.26),
}

PARTS = list(PART_COLORS)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def to_object(name, m, left=False, rects=None):
    if left:
        verts, faces = hg.mirror(m)
    else:
        verts, faces = m.v, m.f

    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)

    for part in PARTS:
        mat = bpy.data.materials.get("p_" + part) or bpy.data.materials.new("p_" + part)
        mat.diffuse_color = (*PART_COLORS[part], 1)
        me.materials.append(mat)

    for poly, part in zip(me.polygons, m.part):
        poly.material_index = PARTS.index(part)

    if rects is not None:
        uvs = hg.apply_layout(m, rects)
        layer = me.uv_layers.new(name="UV")
        for poly in me.polygons:
            for li, vi in zip(poly.loop_indices, poly.vertices):
                layer.data[li].uv = uvs[vi]

    if m.weld:
        bm = bmesh.new()
        bm.from_mesh(me)
        # UVs belong to face corners, so welding keeps the atlas seams.
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.00001)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
        me.update()

    for poly in me.polygons:
        poly.use_smooth = True

    return ob


def proxy_object(name, proxy, left=False):
    objs = []

    for s in proxy.shapes:
        if s[0] == "box":
            bpy.ops.mesh.primitive_cube_add(size=2)
            o = bpy.context.active_object
            rot = s[2]
            o.matrix_world = Matrix4(rot, s[1], s[3])
            bev = o.modifiers.new("b", "BEVEL")
            bev.width = s[4]
            bev.segments = 3
        else:
            a, b, r = s[1], s[2], s[3]
            d = b - a
            bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=float(np.linalg.norm(d)), location=tuple((a + b) / 2), vertices=24)
            o = bpy.context.active_object
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector(tuple(d)))

        bpy.context.view_layer.update()

        if left:
            o.matrix_world = Mirror() @ o.matrix_world

        mat = bpy.data.materials.get("proxy") or bpy.data.materials.new("proxy")
        mat.diffuse_color = (0.55, 0.5, 0.42, 1)
        o.data.materials.append(mat)
        objs.append(o)

    return objs


def Matrix4(rot, c, half):
    from mathutils import Matrix

    m = Matrix.Identity(4)

    for i in range(3):
        for j in range(3):
            m[i][j] = rot[i][j] * half[j]

        m[i][3] = c[i]

    return m


def Mirror():
    from mathutils import Matrix

    m = Matrix.Identity(4)
    m[0][0] = -1

    return m


def camera(loc, target, lens=40):
    cam = bpy.data.cameras.new("c")
    cam.lens = lens
    cam.clip_start = 0.005
    o = bpy.data.objects.new("c", cam)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    bpy.context.scene.camera = o

    return o


def workbench(res=(700, 700)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.display.shading.show_shadows = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    sc.world = w
    sc.display.shading.background_type = "VIEWPORT"
    sc.display.shading.background_color = (0.32, 0.33, 0.35)


def preview():
    names = ONLY or list(hp.SOLVERS)
    shots = []

    for name in names:
        reset()
        workbench()
        pose, proxy = hp.SOLVERS[name]()
        left = name in hp.LEFT
        m = hg.build(pose)
        to_object(name, m, left)
        proxy_object("proxy", proxy, left)
        sx = -1 if left else 1
        views = {
            "vm": ((sx * 0.13, -0.38, 0.17), (sx * 0.0, 0.03, -0.03)),
            "side": ((sx * 0.4, 0.02, -0.03), (0, 0.0, -0.03)),
            "under": ((-sx * 0.2, 0.25, -0.3), (0, 0.0, -0.03)),
            "other": ((-sx * 0.4, 0.0, 0.02), (0, 0.0, -0.03)),
        }

        for v, (loc, tgt) in views.items():
            camera(loc, tgt)
            path = f"{OUT}/prev_{name}_{v}.png"
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            shots.append(path)

    print("SHOTS", " ".join(shots))


os.makedirs(OUT, exist_ok=True)

if MODE == "preview":
    preview()


LOOKS = ["swat"]

GLOVE_PARTS = ("palm", "index", "middle", "ring", "pinky", "thumb", "cuff")


def look_roles(look):
    import crewmats as cm
    import realmats as rm

    if look == "swat":
        import swatgear as m

        r = m.roles()

        return {"glove": r["glove"], "pad": lambda: cm.plastic("pad", "#2a2c30", "#4a4d52", "#3a3c40"), "strap": r["nylon"], "sleeve": r["uniform"]}

    raise KeyError(look)


def role_of(part):
    if part in GLOVE_PARTS:
        return "glove"

    if part == "pad":
        return "pad"

    if part in ("strap", "tab"):
        return "strap"

    return "sleeve"


def rest_mesh():
    m = hg.build(hp.rest_pose())
    rects, _ = hg.layout(m)

    return m, rects


def cycles(samples=8):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.device = "CPU"
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 4
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    sc.world = w


def bake_image(ob, name, kind, res):
    img = bpy.data.images.new(name, res, res, alpha=False)

    for mat in ob.data.materials:
        nt = mat.node_tree
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        nt.nodes.active = n

    bake = bpy.context.scene.render.bake
    bake.margin = 10
    bake.use_selected_to_active = False

    for o in bpy.context.scene.objects:
        o.select_set(o is ob)

    bpy.context.view_layer.objects.active = ob

    if kind == "DIFFUSE":
        bake.use_pass_direct = False
        bake.use_pass_indirect = False
        bake.use_pass_color = True
        bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
    else:
        bpy.ops.object.bake(type=kind)

    for mat in ob.data.materials:
        nt = mat.node_tree

        for n in list(nt.nodes):
            if n.type == "TEX_IMAGE":
                nt.nodes.remove(n)

    return img


def save(img, path):
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()


def bake_all():
    res = int(os.environ.get("RES", "1024"))
    looks = [l for l in os.environ.get("LOOKS", ",".join(LOOKS)).split(",") if l]
    m, rects = rest_mesh()

    import json

    json.dump(rects, open(f"{OUT}/rects.json", "w"))

    reset()
    cycles(int(os.environ.get("SAMPLES", "16")))
    ob = to_object("rest", m, False, rects)
    ob.location.z = 1.15
    save(bake_image(ob, "ao", "AO", res), f"{OUT}/ao.png")

    for look in looks:
        reset()
        cycles(4)
        roles = look_roles(look)
        built = {k: f() for k, f in roles.items()}
        ob = to_object("rest", m, False, rects)
        me = ob.data
        me.materials.clear()

        for part in PARTS:
            me.materials.append(built[role_of(part)])

        for poly, part in zip(me.polygons, m.part):
            poly.material_index = PARTS.index(part)

        ob.location.z = 1.15
        bpy.context.view_layer.update()
        save(bake_image(ob, "a", "DIFFUSE", res), f"{OUT}/{look}_flat.png")
        ob.rotation_euler.x = -math.pi / 2
        ob.location.z = 1.3
        bpy.context.view_layer.update()
        save(bake_image(ob, "b", "DIFFUSE", res), f"{OUT}/{look}_hang.png")

    print("BAKED", looks)


if MODE == "bake":
    bake_all()


def export_all():
    import json

    dest = os.path.expanduser(os.environ.get("DEST", "~/projects/ironflare/src/client/assets/characters"))
    _, rects = rest_mesh()
    rects = json.load(open(f"{OUT}/rects.json")) if os.path.exists(f"{OUT}/rects.json") else rects
    names = ONLY or list(hp.SOLVERS)
    report = []

    for name in names:
        reset()
        cycles(int(os.environ.get("SAMPLES", "24")))
        pose, proxy = hp.SOLVERS[name]()
        left = name in hp.LEFT
        m = hg.build(pose)
        ob = to_object("vmhand_" + name, m, left, rects)
        props = proxy_object("proxy", proxy, left)

        for p in props:
            for mod in p.modifiers:
                bpy.context.view_layer.objects.active = p
                bpy.ops.object.modifier_apply(modifier=mod.name)

        me = ob.data
        me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        me.color_attributes.active_color = me.color_attributes["Col"]
        mat = bpy.data.materials.new("vmhand")
        mat.use_nodes = True
        me.materials.clear()
        me.materials.append(mat)

        for poly in me.polygons:
            poly.material_index = 0

        bake = bpy.context.scene.render.bake
        bake.target = "VERTEX_COLORS"
        bake.use_selected_to_active = False

        for o in bpy.context.scene.objects:
            o.select_set(o is ob)

        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
        col = me.color_attributes["Col"]

        for d in col.data:
            a = d.color[0]
            k = 0.5 + 0.5 * a
            d.color = (k, k, k, 1.0)

        for p in props:
            bpy.data.objects.remove(p)

        for o in bpy.context.scene.objects:
            o.select_set(o is ob)

        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        path = f"{dest}/vmhand_{name}.glb"
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_texcoords=True, export_normals=True, export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_materials="EXPORT", export_yup=True, export_apply=True)
        report.append((name, tris))

    print("EXPORTED", report)


if MODE == "export":
    export_all()


def textured():
    import json

    rects = json.load(open(f"{OUT}/rects.json"))
    look = os.environ.get("LOOK", "swat")
    img = bpy.data.images.load(f"{OUT}/vmhands_{look}.png")
    names = ONLY or list(hp.SOLVERS)
    shots = []

    for name in names:
        reset()
        img = bpy.data.images.load(f"{OUT}/vmhands_{look}.png")
        workbench((900, 900))
        bpy.context.scene.display.shading.color_type = "TEXTURE"
        pose, proxy = hp.SOLVERS[name]()
        left = name in hp.LEFT
        ob = to_object(name, hg.build(pose), left, rects)
        mat = bpy.data.materials.new("t")
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = img
        mat.node_tree.links.new(tex.outputs[0], mat.node_tree.nodes["Principled BSDF"].inputs[0])
        mat.node_tree.nodes.active = tex
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        proxy_object("proxy", proxy, left)
        sx = -1 if left else 1

        for v, (loc, tgt) in {"vm": ((sx * 0.1, -0.3, 0.12), (0, 0.02, -0.04)), "back": ((sx * 0.3, -0.05, 0.05), (0, 0.0, -0.04)), "under": ((-sx * 0.15, 0.2, -0.25), (0, 0.0, -0.04))}.items():
            camera(loc, tgt)
            path = f"{OUT}/tex_{name}_{v}.png"
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            shots.append(path)

    print("SHOTS", " ".join(shots))


if MODE == "textured":
    textured()


def fit_view():
    gun = os.environ["GUN"]
    length = float(os.environ["GLEN"])
    gy, gz, rake, fy, fz = [float(x) for x in os.environ["HOLD"].split(",")]
    sign = float(os.environ.get("SIGN", "1"))
    pistol = os.environ.get("PISTOL") == "1"
    assets = os.path.expanduser("~/projects/ironflare/src/client/assets")
    reset()
    workbench((900, 600))
    bpy.ops.import_scene.gltf(filepath=f"{assets}/guns/{gun}.glb")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    pts = []

    for o in meshes:
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = __import__("mathutils").Matrix.Identity(4)

        for v in o.data.vertices:
            pts.append((v.co.x, v.co.z, -v.co.y))

    pts = np.array(pts)
    lo, hi = pts.min(0), pts.max(0)
    c = (lo + hi) / 2
    s = length * 0.85 / (hi[0] - lo[0])
    shift = length * 0.42

    for o in meshes:
        for v in o.data.vertices:
            g = np.array((v.co.x, v.co.z, -v.co.y)) - c
            n = (g[2] * sign * s, g[1] * s, -g[0] * sign * s - shift)
            v.co = (n[0], -n[2], n[1])

    def place(name, at, angle):
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.gltf(filepath=f"{assets}/characters/vmhand_{name}.glb")

        for o in set(bpy.context.scene.objects) - before:
            if o.type != "MESH":
                continue

            from mathutils import Matrix

            o.matrix_world = Matrix.Translation((0, -at[1], at[0])) @ Matrix.Rotation(angle, 4, "X")
            mat = bpy.data.materials.new("h")
            mat.diffuse_color = (0.12, 0.13, 0.16, 1)
            o.data.materials.clear()
            o.data.materials.append(mat)

    d = math.radians(16) - math.radians(rake)
    place("grip_r", (gy, gz), d)
    place("cup_l" if pistol else "guard_l", (gy, gz) if pistol else (fy, fz), d if pistol else 0.0)
    out = []

    for v, (loc, tgt, lens) in {
        "vm": ((-0.19, -0.18 - gz, 0.17 + gy), (0.0, 0.5 - gz, gy), 30),
        "right": ((0.6, -gz + 0.1, gy), (0, -gz + 0.1, gy - 0.02), 40),
        "left": ((-0.6, -gz + 0.1, gy), (0, -gz + 0.1, gy - 0.02), 40),
    }.items():
        camera(loc, tgt, lens)
        path = f"{OUT}/fit_{gun}_{v}.png"
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        out.append(path)

    print("SHOTS", " ".join(out))


if MODE == "fit":
    fit_view()


GUNS = [
    ("Mid_Nine", 0.24, 1, "pistol"), ("Mid_HandCannon", 0.24, 1, "pistol"), ("Mid_Buzz", 0.68, -1, "smg"), ("Mid_Hornet", 0.68, 1, "smg"),
    ("Mid_Whip", 0.68, 1, "smg"), ("Mid_Liner", 1.04, 1, "rifle"), ("Mid_Brick", 1.04, 1, "rifle"), ("Mid_TriShot", 1.04, 1, "rifle"),
    ("Mid_ScoutCarbine", 1.04, 1, "rifle"), ("Mid_Bruiser", 1.04, 1, "rifle"), ("Mid_Marksman", 1.12, 1, "dmr"), ("Mid_Tapper", 1.12, 1, "dmr"),
    ("Mid_Hunter", 1.12, 1, "dmr"), ("Mid_Longshot", 1.3, 1, "sniper"), ("Mid_Scatter", 1.1, 1, "shotgun"), ("Mid_BarrelRoll", 1.1, 1, "shotgun"),
    ("Mid_Chatter", 1.15, 1, "lmg"), ("Mid_Anchor", 1.15, 1, "lmg"), ("Mid_Spinner", 1.15, 1, "special"), ("Mid_Boomer", 1.15, 1, "launcher"),
    ("Mid_Farsight", 1.3, 1, "sniper"),
]

def sample_tris(p, tris, step):
    out = [p]

    for t in tris:
        a, b, c = p[t[0]], p[t[1]], p[t[2]]
        edge = max(np.linalg.norm(b - a), np.linalg.norm(c - b), np.linalg.norm(a - c))
        n = int(min(16, math.ceil(edge / step)))

        if n < 2:
            continue

        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = i / n, j / n
                out.append((a + (b - a) * u + (c - a) * v)[None])

    return np.concatenate(out)


MAG_WORDS = ("clip", "magazine", "magbox", "cartridge", "warhead")


def load_gun(gun, length, sign):
    from mathutils import Matrix

    assets = os.path.expanduser("~/projects/ironflare/src/client/assets")
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=f"{assets}/guns/{gun}.glb")
    meshes = [o for o in set(bpy.context.scene.objects) - before if o.type == "MESH"]
    pts = []

    for o in meshes:
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)

        for v in o.data.vertices:
            pts.append((v.co.x, v.co.z, -v.co.y))

    pts = np.array(pts)
    lo, hi = pts.min(0), pts.max(0)
    c = (lo + hi) / 2
    s = length * 0.85 / (hi[0] - lo[0])
    shift = length * 0.42
    frame, mag = [], []

    for o in meshes:
        for v in o.data.vertices:
            g = np.array((v.co.x, v.co.z, -v.co.y)) - c
            v.co = (g[2] * sign * s, g[0] * sign * s + shift, g[1] * s)

        names = (o.name + " " + o.data.name + " " + " ".join(m.name for m in o.data.materials if m)).lower()
        game = np.array([(v.co.x, v.co.z, -v.co.y) for v in o.data.vertices])
        o.data.calc_loop_triangles()
        tris = np.array([t.vertices[:] for t in o.data.loop_triangles])
        (mag if any(w in names for w in MAG_WORDS) else frame).append(sample_tris(game, tris, length * 0.85 / 96))

    return meshes, np.concatenate(frame), (np.concatenate(mag) if mag else None)


WINDOWS = {"Mid_Hunter": (0.5, 0.65), "Mid_BarrelRoll": (0.58, 0.75), "Mid_TriShot": (0.68, 0.8)}


def measure_py(frame, mag, cls, gun=""):
    n = 96
    lo, hi = frame.min(0), frame.max(0)

    if mag is not None:
        lo = np.minimum(lo, mag.min(0))
        hi = np.maximum(hi, mag.max(0))

    length = hi[2] - lo[2]
    upper = frame[frame[:, 1] > (lo[1] + hi[1]) / 2]
    xc = (upper[:, 0].min() + upper[:, 0].max()) / 2
    central = frame[np.abs(frame[:, 0] - xc) <= 0.04]
    k = np.clip(((central[:, 2] - lo[2]) / length * n).astype(int), 0, n - 1)
    low = np.full(n, 1e9)
    np.minimum.at(low, k, central[:, 1])
    wide = np.zeros(n)
    near = central[:, 1] <= low[k] + 0.025
    kk = k[near]
    np.maximum.at(wide, kk, np.abs(central[near, 0] - xc))
    if os.environ.get("DUMP"):
        print("LOW", gun, " ".join(f"{i}:{low[i]:.3f}/{wide[i]:.3f}" for i in range(n) if low[i] < 1e8))

    pistol = cls == "pistol"
    a, b = (n * 3 // 10, n) if pistol else (n // 4, n * 82 // 100)

    if gun in WINDOWS:
        a, b = int(WINDOWS[gun][0] * n), int(WINDOWS[gun][1] * n)
    cand = [i for i in range(a, b) if low[i] < 1e8 and wide[i] <= WIDTH]
    deepest = min(cand, key=lambda i: low[i]) if cand else min(range(a, b), key=lambda i: low[i])
    bottom = low[deepest]
    reach = int(min(24, 0.06 / length * n))
    top = max(low[i] for i in range(max(0, deepest - reach), min(n, deepest + reach + 1)) if low[i] < 1e8)
    top = min(max(top, bottom + 0.05), bottom + 0.11)
    span = top - bottom
    cut = top - span * 0.2
    first = last = deepest

    while first > a and low[first - 1] <= cut:
        first -= 1

    while last + 1 < b and low[last + 1] <= cut:
        last += 1

    zof = lambda i: lo[2] + (i + 0.5) / n * length
    step = length / n
    za, zb = zof(first) - step, zof(last) + step

    def rear(y):
        m = (np.abs(frame[:, 0] - xc) <= 0.04) & (np.abs(frame[:, 1] - y) <= 0.007) & (frame[:, 2] >= za) & (frame[:, 2] <= zb)

        return frame[m, 2].max() if m.any() else zof(last)

    hi_y = top - span * 0.35
    lo_y = bottom + span * 0.2
    hz, lz = rear(hi_y), rear(lo_y)
    rake = min(max(math.atan2(lz - hz, hi_y - lo_y), -0.05), 0.6)
    back = hz + (hz - lz) / max(hi_y - lo_y, 0.01) * (top - hi_y)
    fore = back - (0.28 if cls == "launcher" else min(max(0.5 * (back - lo[2]), 0.17), 0.4))

    if mag is not None and cls != "launcher":
        seat = (mag.min(0) + mag.max(0)) / 2

        if abs(fore - seat[2]) < 0.09:
            fore = seat[2] - 0.09

    fore = max(fore, lo[2] + 0.05)
    fk = int(np.clip((fore - lo[2]) / length * n, 0, n - 1))
    under = min(low[max(0, fk - 1):min(n, fk + 2)])

    if under > 1e8:
        under = top

    return top, back, rake, under, fore, xc


WIDTH = float(os.environ.get("WIDTH", "0.026"))


def fit_all():
    from mathutils import Matrix

    assets = os.path.expanduser("~/projects/ironflare/src/client/assets")
    names = [g for g in GUNS if not ONLY or g[0] in ONLY]
    shots = []

    for gun, length, sign, cls in names:
        reset()
        workbench((640, 420))
        meshes, frame, mag = load_gun(gun, length, sign)
        fixed = {"Mid_Chatter": (-0.005, -0.25, math.radians(16), -0.026, -0.62, 0.0), "Mid_Boomer": (0.0, -0.426, 0.0, 0.0, -0.515, 0.0), "Mid_Farsight": (0.004, -0.29, 0.1, 0.004, -0.66, 0.0)}
        gy, gz, rake, fy, fz, xc = fixed[gun] if gun in fixed else measure_py(frame, mag, cls, gun)
        print("FIT", gun, round(gy, 3), round(gz, 3), round(math.degrees(rake), 1), round(fy, 3), round(fz, 3), "x", round(xc, 3))
        d = math.radians(16) - rake
        pistol = cls == "pistol"
        low = cls == "launcher"
        fg = {"Mid_Buzz": (-0.012, -0.308, -0.2), "Mid_Whip": (0.032, -0.289, 0.0), "Mid_ScoutCarbine": (0.003, -0.416, 0.0), "Mid_Boomer": (0.0, -0.515, 0.0)}

        for name, at, angle in ((("grip_low_r" if low else "grip_r"), (gy, gz), d), (("cup_l" if pistol else ("vgrip_low_l" if low else ("vgrip_l" if gun in fg else "guard_l"))), (gy, gz) if pistol else ((fg[gun][0], fg[gun][1]) if gun in fg else (fy, fz)), d if pistol else ((math.radians(16) - fg[gun][2]) if gun in fg else 0.0))):
            before = set(bpy.context.scene.objects)
            bpy.ops.import_scene.gltf(filepath=f"{assets}/characters/vmhand_{name}.glb")

            for o in set(bpy.context.scene.objects) - before:
                if o.type == "MESH":
                    o.matrix_world = Matrix.Translation((xc, -at[1], at[0])) @ Matrix.Rotation(angle, 4, "X")
                    mat = bpy.data.materials.new("h")
                    mat.diffuse_color = (0.12, 0.13, 0.16, 1)
                    o.data.materials.clear()
                    o.data.materials.append(mat)

        mid = -(gz + fz) / 2 if not pistol else -gz + 0.05
        span = max(0.35, abs(gz - fz) + 0.3)

        for v, (loc, tgt, lens) in {
            "right": ((1.4 * span, mid, gy), (0, mid, gy - 0.02), 40),
            "vm": ((-0.19, -0.2 - gz, 0.16 + gy), (0.0, 0.5 - gz, gy - 0.02), 28),
        }.items():
            camera(loc, tgt, lens)
            path = f"{OUT}/fitall_{gun}_{v}.png"
            bpy.context.scene.render.filepath = path
            bpy.ops.render.render(write_still=True)
            shots.append(path)

    print("SHOTS", " ".join(shots))


if MODE == "fitall":
    fit_all()


def gun_sides():
    out = []

    for gun, length, sign, cls in [g for g in GUNS if g[0] in ONLY]:
        reset()
        workbench((1000, 500))
        meshes, frame, mag = load_gun(gun, length, sign)
        lo = frame.min(0)
        hi = frame.max(0)
        cam = bpy.data.cameras.new("c")
        cam.type = "ORTHO"
        cam.ortho_scale = length
        o = bpy.data.objects.new("c", cam)
        bpy.context.collection.objects.link(o)
        midz = (lo[2] + hi[2]) / 2
        side = float(os.environ.get("SIDE", "1"))
        o.location = (side, -midz, (lo[1] + hi[1]) / 2)
        o.rotation_euler = (math.pi / 2, 0, math.pi / 2 if side > 0 else -math.pi / 2)
        bpy.context.scene.camera = o
        path = f"{OUT}/side_{gun}{'' if side > 0 else '_l'}.png"
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        print("SIDE", gun, "zmin", round(lo[2], 3), "zmax", round(hi[2], 3), "ymid", round((lo[1] + hi[1]) / 2, 3), "len", round(length, 3))


if MODE == "sides":
    gun_sides()
