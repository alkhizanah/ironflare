import ctypes
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

import bikebake

bikebake.BIKES["xdiavel"] = {
    "mats": {
        "paint_black": ("paint", (0.011, 0.011, 0.012)),
        "Material.003": ("rubber", (0.021, 0.021, 0.022)),
        "Material.004": ("lens",),
        "glass_glass__0": ("gloss", (0.012, 0.012, 0.014)),
    },
    "weights": {"paint_black": 1.3, "Material.003": 1.15},
}

repo = os.path.abspath(os.path.join(here, "..", "..", "..", ".."))

args = sys.argv[sys.argv.index("--") + 1 :]
src, out = args[0], args[1]
length = float(os.environ.get("BIKE_LENGTH", "2.05"))
brand = [b for b in os.environ.get("BRAND", "").split(",") if b]
tyre = os.environ.get("TYRE", "Material.001").split(",")
lamp_mat = os.environ.get("LAMP", "fara")
wheel_mats = [m for m in os.environ.get("WHEEL_MATS", "").split(",") if m]
ring_half = float(os.environ.get("RING_HALF", "0"))
island_half = float(os.environ.get("ISLAND_HALF", "1"))
ring_in = float(os.environ.get("RING_IN", "0.62"))
ring_out = float(os.environ.get("RING_OUT", "1.05"))
reach = float(os.environ.get("WHEEL_REACH", "1.06"))
island_in = float(os.environ.get("ISLAND_IN", "0.72"))
budget = int(os.environ.get("BUDGET", "30000"))
error_scale = {k: float(v) for k, v in (kv.split(":") for kv in os.environ.get("ERROR_SCALE", "").split(",") if kv)}
permissive = [m for m in os.environ.get("PERMISSIVE", "").split(",") if m]
uv_weight = float(os.environ.get("UV_WEIGHT", "1"))
normal_weight = float(os.environ.get("NORMAL_WEIGHT", "0.5"))
bike = os.environ.get("BIKE", "xdiavel")
paint_mask = os.environ.get("PAINT_MASK", "")
rake = math.radians(float(os.environ.get("RAKE", "28")))
head_at = [float(v) for v in os.environ.get("HEAD", "-0.47,0.80").split(",")]
steer_back = float(os.environ.get("STEER_BACK", "0.03"))
bar_floor = float(os.environ.get("BAR_FLOOR", "0.93"))
cutout = [m for m in os.environ.get("CUTOUT", "").split(",") if m]
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=src)

parts = [o for o in scene.objects if o.type == "MESH"]

for o in parts:
    o.data = o.data.copy()
    o.data.transform(o.matrix_world)

for o in parts:
    o.parent = None
    o.matrix_world = Matrix.Identity(4)

for o in [o for o in scene.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o)


def material_of(o):
    return o.data.materials[0].name if o.data.materials and o.data.materials[0] else ""


def split_materials(o):
    if len(o.data.materials) < 2:
        return [o]

    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.mesh.separate(type="MATERIAL")

    return list(bpy.context.selected_objects)


parts = [p for o in parts for p in split_materials(o)]

for o in parts:
    if o.data.materials and o.data.materials[0]:
        names = [m.name for m in o.data.materials if m]
        used = {p.material_index for p in o.data.polygons}
        keep = [o.data.materials[i] for i in sorted(used)]

        if len(keep) == 1 and len(names) > 1:
            o.data.materials.clear()
            o.data.materials.append(keep[0])

for o in [o for o in parts if any(material_of(o).startswith(b) for b in brand)]:
    print("BRAND", o.name, material_of(o))
    bpy.data.objects.remove(o)

parts = [o for o in scene.objects if o.type == "MESH"]


def face_islands(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    key = np.unique(np.round(co.reshape(-1, 3) * 20000).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    parent = list(range(int(key.max()) + 1))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    for e in me.edges:
        a, b = find(key[e.vertices[0]]), find(key[e.vertices[1]])

        if a != b:
            parent[a] = b

    groups = {}

    for p in me.polygons:
        groups.setdefault(find(key[p.vertices[0]]), []).append(p.index)

    return list(groups.values())


def delete_faces(o, faces):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces], context="FACES")
    bm.to_mesh(o.data)
    bm.free()


junk = [n for n in os.environ.get("JUNK", "").split(",") if n]
card_max = float(os.environ.get("CARD_MAX", "0.25"))

for o in [o for o in parts if any(o.name.startswith(j) for j in junk)]:
    print("JUNK", o.name, len(o.data.polygons))
    parts.remove(o)
    bpy.data.objects.remove(o)

for o in [o for o in parts if material_of(o) == os.environ.get("CARD_MAT", "")]:
    co = np.array([v.co for v in o.data.vertices])
    cards = []

    for faces in face_islands(o.data):
        pts = co[sorted({v for f in faces for v in o.data.polygons[f].vertices})]

        if (pts.max(0) - pts.min(0)).max() > card_max:
            cards += faces

    if cards:
        print("CARDS", o.name, len(cards))
        delete_faces(o, cards)

if paint_mask:
    from PIL import Image

    from PIL import ImageFilter

    close = int(os.environ.get("PAINT_CLOSE", "15"))
    shut = Image.open(paint_mask).convert("RGB").getchannel(0).filter(ImageFilter.MaxFilter(close)).filter(ImageFilter.MinFilter(close))
    mask = np.asarray(shut) > 128
    mh, mw = mask.shape
    source_mat = bpy.data.materials.get(os.environ.get("PAINT_MAT", "Material.001"))
    black = source_mat.copy()
    black.name = "paint_black"

    for o in [o for o in list(parts) if o.data.materials and o.data.materials[0] == source_mat]:
        uv = o.data.uv_layers[0].data
        picked = []

        for p in o.data.polygons:
            corners = np.array([uv[i].uv for i in p.loop_indices])
            spots = np.vstack([corners.mean(0), corners * 0.7 + corners.mean(0) * 0.3]) % 1
            hits = [mask[min(mh - 1, int((1 - v) * mh)), min(mw - 1, int(u * mw))] for u, v in spots]

            if sum(hits) * 2 > len(hits):
                picked.append(p.index)

        if not picked:
            continue

        twin = o.copy()
        twin.data = o.data.copy()
        twin.name = o.name + "_paint"
        scene.collection.objects.link(twin)
        twin.data.materials[0] = black
        keep = set(picked)
        delete_faces(twin, [i for i in range(len(o.data.polygons)) if i not in keep])
        delete_faces(o, picked)
        parts.append(twin)
        print("PAINT", o.name, len(picked), "of", len(o.data.polygons) + len(picked))

for o in parts:
    o["spin"] = 1 if o.name.startswith("Wheel_F") else 2 if o.name.startswith("Wheel_B") else 0


def trace(mask):
    m = np.pad(mask, 1)
    edges = {}
    ys, xs = np.nonzero(m)

    for y, x in zip(ys.tolist(), xs.tolist()):
        for outside, a, b in (
            (not m[y - 1, x], (x, y), (x + 1, y)),
            (not m[y, x + 1], (x + 1, y), (x + 1, y + 1)),
            (not m[y + 1, x], (x + 1, y + 1), (x, y + 1)),
            (not m[y, x - 1], (x, y + 1), (x, y)),
        ):
            if outside:
                edges.setdefault(a, []).append(b)

    loops = []

    while edges:
        start = next(iter(edges))
        loop = [start]
        at = start
        came = None

        while True:
            options = edges[at]

            if came is None or len(options) == 1:
                nxt = options[0]
            else:
                dx, dy = at[0] - came[0], at[1] - came[1]
                nxt = max(options, key=lambda o: dx * (o[1] - at[1]) - dy * (o[0] - at[0]))

            options.remove(nxt)

            if not options:
                del edges[at]

            came, at = at, nxt

            if at == start:
                break

            loop.append(at)

        loops.append(np.array(loop, np.float64) - 1)

    return loops


def thin(points_, eps):
    def line(p, a, b):
        d = b - a
        n = math.hypot(*d)

        if n < 1e-9:
            return np.linalg.norm(p - a, axis=1)

        return np.abs(d[0] * (p[:, 1] - a[1]) - d[1] * (p[:, 0] - a[0])) / n

    def run(p):
        if len(p) < 3:
            return p

        d = line(p[1:-1], p[0], p[-1])
        k = int(np.argmax(d)) + 1

        if d[k - 1] <= eps:
            return np.array([p[0], p[-1]])

        return np.concatenate([run(p[: k + 1])[:-1], run(p[k:])])

    far = int(np.argmax(np.linalg.norm(points_ - points_[0], axis=1)))
    a = run(points_[: far + 1])
    b = run(np.concatenate([points_[far:], points_[:1]]))

    return np.concatenate([a[:-1], b[:-1]])


def opaque_share(me, faces, alpha):
    uv = me.uv_layers[0].data
    rng = np.random.default_rng(0)
    hits = []
    h, w = alpha.shape

    for f in faces:
        pts = np.array([uv[i].uv for i in me.polygons[f].loop_indices])

        for weights in rng.dirichlet(np.ones(len(pts)), 60):
            q = (weights @ pts) % 1
            hits.append(alpha[min(h - 1, int(q[1] * h)), min(w - 1, int(q[0] * w))] > 0.5)

    return float(np.mean(hits))


def cut_card(o, faces, alpha, mat, name, res=384):
    from mathutils.geometry import delaunay_2d_cdt
    from PIL import Image, ImageDraw

    me = o.data
    uv = me.uv_layers[0].data
    loops = [i for f in faces for i in me.polygons[f].loop_indices]
    luv = np.array([uv[i].uv for i in loops], np.float64)
    shift = np.floor(luv.min(0) + 1e-4)
    local = luv - shift
    sources = []

    me.calc_loop_triangles()
    wanted = set(faces)

    for lt in me.loop_triangles:
        if lt.polygon_index in wanted:
            q = np.array([uv[i].uv for i in lt.loops], np.float64) - shift
            c = np.array([me.vertices[me.loops[i].vertex_index].co for i in lt.loops], np.float64)
            area = np.linalg.det(np.array([q[1] - q[0], q[2] - q[0]]))

            if abs(area) > 1e-12:
                sources.append((q, c, np.array(me.polygons[lt.polygon_index].normal)))

    lo, hi = local.min(0), local.max(0)
    step = float((hi - lo).max()) / res
    w, h = (int(math.ceil(v / step)) for v in (hi - lo))
    shape = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(shape)

    for f in faces:
        draw.polygon([tuple((np.array(uv[i].uv) - shift - lo) / step) for i in me.polygons[f].loop_indices], fill=255, outline=255)

    ah, aw = alpha.shape
    window = Image.fromarray((alpha * 255).astype(np.uint8)).resize((w, h), Image.BOX, box=(lo[0] * aw, lo[1] * ah, (lo[0] + w * step) * aw, (lo[1] + h * step) * ah))
    mask = (np.asarray(shape) > 0) & (np.asarray(window) > 100)
    verts, edges = [], []

    for loop in trace(mask):
        if len(loop) < 6:
            continue

        p = thin(loop, 1.6)
        area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])

        if len(p) < 3 or abs(area) < 6:
            continue

        base = len(verts)
        verts.extend(p.tolist())
        edges.extend((base + k, base + (k + 1) % len(p)) for k in range(len(p)))

    for q, _, _ in sources:
        base = len(verts)
        verts.extend(((q - lo) / step).tolist())
        edges.extend((base + k, base + (k + 1) % 3) for k in range(3))

    points2, _, tris_, _, _, _ = delaunay_2d_cdt([tuple(v) for v in verts], edges, [], 0, 1e-4)
    points2 = np.array([tuple(v) for v in points2]) * step + lo
    index, all_pos, all_uv, front_faces, back_faces = {}, [], [], [], []

    for t in tris_:
        corner = points2[list(t)]
        centre = corner.mean(0)
        pixel = (centre - lo) / step
        x, y = min(w - 1, max(0, int(pixel[0]))), min(h - 1, max(0, int(pixel[1])))

        if not mask[y, x]:
            continue

        best = None

        for q, c, normal in sources:
            m = np.array([q[1] - q[0], q[2] - q[0]]).T
            b1, b2 = np.linalg.solve(m, centre - q[0])
            inside = min(b1, b2, 1 - b1 - b2)

            if best is None or inside > best[0]:
                best = (inside, q, c, normal, m)

        if best[0] < -1e-3:
            continue

        _, q, c, normal, m = best
        b = np.linalg.solve(m, (corner - q[0]).T).T
        pos = c[0] + b[:, :1] * (c[1] - c[0]) + b[:, 1:] * (c[2] - c[0])
        cross = np.cross(pos[1] - pos[0], pos[2] - pos[0])

        if np.linalg.norm(cross) < 1e-9:
            continue

        order = [0, 1, 2] if cross @ normal > 0 else [2, 1, 0]

        for side, store in ((1, front_faces), (-1, back_faces)):
            face = []

            for k in order[::side]:
                key = (side, *np.round(pos[k], 5).tolist())

                if key not in index:
                    index[key] = len(all_pos)
                    all_pos.append(pos[k] if side > 0 else pos[k] - normal * 0.001)
                    all_uv.append(corner[k] + shift)

                face.append(index[key])

            if len(set(face)) == 3:
                store.append(face)

    all_faces = front_faces + back_faces
    all_pos = np.array(all_pos)
    all_uv = np.array(all_uv)
    fresh = bpy.data.meshes.new(name)
    fresh.from_pydata(all_pos.tolist(), [], all_faces)
    layer = fresh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", np.array([all_uv[i] for t in all_faces for i in t], np.float32).ravel())
    fresh.materials.append(mat)

    for poly in fresh.polygons:
        poly.use_smooth = False

    ob = bpy.data.objects.new(name, fresh)
    ob["cut"] = True
    scene.collection.objects.link(ob)
    print("CUTOUT", name, "faces", len(faces), "->", len(all_faces))

    return ob


def apply_cutout():
    for o in [o for o in parts if material_of(o) in cutout]:
        me = o.data
        mat = me.materials[0]
        img = bikebake.base_node(mat).image
        px = np.empty(img.size[0] * img.size[1] * img.channels, np.float32)
        img.pixels.foreach_get(px)
        alpha = px.reshape(img.size[1], img.size[0], img.channels)[:, :, 3]
        parent = list(range(len(me.vertices)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]

            return x

        for e in me.edges:
            x, y = find(e.vertices[0]), find(e.vertices[1])

            if x != y:
                parent[x] = y

        groups = {}

        for p in me.polygons:
            groups.setdefault(find(p.vertices[0]), []).append(p.index)

        cards = [f for f in groups.values() if opaque_share(me, f, alpha) < 0.9]

        for k, faces in enumerate(cards):
            parts.append(cut_card(o, faces, alpha, mat, f"{o.name}_cut{k}"))

        drop = [f for faces in cards for f in faces]
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
        bm.to_mesh(me)
        bm.free()


if cutout:
    apply_cutout()


def points(objs):
    out = []

    for o in objs:
        co = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", co)
        out.append(co.reshape(-1, 3))

    return np.concatenate(out)


def transform(m):
    for o in parts:
        o.data.transform(m)


co = points(parts)
span = co.max(0) - co.min(0)

if span[0] > span[1]:
    transform(Matrix.Rotation(math.radians(90), 4, "Z"))

lamp = [o for o in parts if material_of(o) == lamp_mat]
co = points(parts)
middle = (co.max(0) + co.min(0)) / 2

if lamp and points(lamp)[:, 1].mean() > middle[1]:
    transform(Matrix.Rotation(math.radians(180), 4, "Z"))

if os.environ.get("FLIP"):
    transform(Matrix.Rotation(math.radians(180), 4, "Z"))

co = points(parts)
k = length / float(co[:, 1].max() - co[:, 1].min())
transform(Matrix.Diagonal((k, k, k, 1)))
co = points(parts)
lo, hi = co.min(0), co.max(0)
transform(Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
size = hi - lo
head = np.array([0.0, head_at[0] * k - (lo[1] + hi[1]) / 2, head_at[1] * k - lo[2]])
print("SCALE", round(k, 4), "HEAD", np.round(head, 4).tolist(), "SIZE", np.round(size, 4).tolist())

def fit_axle(co, sign):
    narrow = np.abs(co[:, 0] - np.median(co[:, 0])) < 0.2
    mid = float((co[:, 1].max() + co[:, 1].min()) / 2)
    half = co[(co[:, 1] - mid) * sign > 0]
    low = half[half[:, 2] < half[:, 2].min() + 0.02]
    contact = float(np.median(low[:, 1]))
    best = None

    for r in np.arange(0.18, 0.5, 0.0025):
        cy, cz = contact, r
        d = np.hypot(co[:, 1] - cy, co[:, 2] - cz)
        hits = int(((np.abs(d - r) < 0.008) & narrow).sum())

        if best is None or hits > best[0]:
            best = (hits, r, cy, cz)

    _, r, cy, cz = best

    return np.array([0.0, cy, cz], np.float32), float(r)


axles = []

if os.environ.get("AXLES"):
    for part in os.environ["AXLES"].split(";"):
        y, z, r = (float(v) for v in part.split(","))
        axles.append((np.array([0.0, y, z], np.float32), r))
elif tyre == ["fit"]:
    co = points(parts)
    axles = [fit_axle(co, -1), fit_axle(co, 1)]
else:
    tyre_pts = points([o for o in parts if material_of(o) in tyre])
    centre_y = float((tyre_pts[:, 1].max() + tyre_pts[:, 1].min()) / 2)

    for half in (tyre_pts[tyre_pts[:, 1] < centre_y], tyre_pts[tyre_pts[:, 1] >= centre_y]):
        a, b = half.min(0), half.max(0)
        axles.append(((a + b) / 2, float(b[2] - a[2]) / 2))

front, rear = axles
print("AXLES front", np.round(front[0], 3), round(front[1], 3), "rear", np.round(rear[0], 3), round(rear[1], 3))

LIB = ctypes.CDLL(os.environ.get("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so")))
F32P = ctypes.POINTER(ctypes.c_float)
U32P = ctypes.POINTER(ctypes.c_uint)
SZ = ctypes.c_size_t
LIB.meshopt_simplifyWithAttributes.restype = SZ
LIB.meshopt_simplifyWithAttributes.argtypes = [U32P, U32P, SZ, F32P, SZ, SZ, F32P, SZ, F32P, SZ, ctypes.c_void_p, SZ, ctypes.c_float, ctypes.c_uint, F32P]


def image_of_material(m):
    if m is None or not m.use_nodes:
        return False

    return any(n.type == "TEX_IMAGE" and n.image for n in m.node_tree.nodes)


def welded(o):
    me = o.data
    me.calc_loop_triangles()
    nl = len(me.loops)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    nrm = np.array([tuple(n.vector) for n in me.corner_normals], np.float32)
    uv = np.zeros((nl, 2), np.float32)

    if me.uv_layers:
        me.uv_layers[0].data.foreach_get("uv", uv.ravel())

    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    part = np.zeros(len(me.polygons), np.int32)

    if "part" in me.attributes:
        me.attributes["part"].data.foreach_get("value", part)

    lt = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", lt)
    loop_part = np.repeat(part, lt)
    textured = image_of_material(me.materials[0] if me.materials else None)
    key = np.hstack([vi[:, None], np.round(uv * 8192) if textured else np.zeros((nl, 2)), np.round(nrm * 32), loop_part[:, None]]).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    pos = np.ascontiguousarray(co[vi[first]], np.float32)
    vuv = uv[first]
    vn = nrm[first]
    attrs = np.ascontiguousarray(np.hstack([vuv if textured else vuv * 0, vn]), np.float32)

    return {
        "pos": pos, "uv": vuv, "nrm": vn, "attrs": attrs, "part": loop_part[first],
        "idx": np.ascontiguousarray(inv[tri], np.uint32),
        "flags": 4 | (0 if textured and material_of(o) not in permissive else 32),
        "scale": float(error_scale.get(material_of(o), error_scale.get("*", 1.0))),
    }


def run(d, error):
    idx = d["idx"]
    weights = np.array([uv_weight, uv_weight, normal_weight, normal_weight, normal_weight], np.float32)
    dest = np.zeros(len(idx), np.uint32)
    reached = ctypes.c_float(0)
    n = LIB.meshopt_simplifyWithAttributes(
        dest.ctypes.data_as(U32P), idx.ctypes.data_as(U32P), len(idx), d["pos"].ctypes.data_as(F32P), len(d["pos"]), 12,
        d["attrs"].ctypes.data_as(F32P), 20, weights.ctypes.data_as(F32P), 5, None, 0, ctypes.c_float(error * d["scale"]), d["flags"], ctypes.pointer(reached),
    )

    return dest[:n].reshape(-1, 3)


def rebuild(o, d, faces):
    fresh = bpy.data.meshes.new(o.name)
    fresh.from_pydata(d["pos"].tolist(), [], faces.tolist())
    layer = fresh.uv_layers.new(name="UVMap")
    layer.data.foreach_set("uv", d["uv"][faces.ravel()].ravel())
    fresh.attributes.new("part", "INT", "FACE").data.foreach_set("value", d["part"][faces[:, 0]].tolist())

    for m in o.data.materials:
        fresh.materials.append(m)

    for poly in fresh.polygons:
        poly.use_smooth = True

    fresh.normals_split_custom_set(d["nrm"][faces.ravel()].tolist())
    o.data = fresh


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def fit_budget(limit):
    total = sum(tri_count(o) for o in parts)
    print("SOURCE", total, "limit", limit)

    if total <= limit:
        return

    preps = [(o, welded(o)) for o in parts]
    low, high = 1e-6, 0.5

    for _ in range(40):
        mid = math.sqrt(low * high)

        if sum(len(run(d, mid)) for _, d in preps) > limit:
            low = mid
        else:
            high = mid

    for o, d in preps:
        before = tri_count(o)
        faces = run(d, high)
        rebuild(o, d, faces)
        print("CUT", o.name, material_of(o), before, "->", len(faces))

    print("ERROR metres", round(high, 5), "total", sum(tri_count(o) for o in parts))


def box(o):
    p = points([o])

    return p.min(0), p.max(0)


def round_box(a, b, axle):
    centre, r = axle
    mid = (a + b) / 2
    dy, dz = b[1] - a[1], b[2] - a[2]
    off = math.hypot(mid[1] - centre[1], mid[2] - centre[2])

    return off < r * 0.06 and abs(dy - dz) < max(dy, dz) * 0.12 and max(dy, dz) <= r * 2.1


def touches(a, b, axle):
    centre, r = axle
    dy = max(a[1] - centre[1], centre[1] - b[1], 0)
    dz = max(a[2] - centre[2], centre[2] - b[2], 0)

    return math.hypot(dy, dz) < r * 1.06


def spins(p, mat, axle):
    centre, r = axle
    a, b = p.min(0), p.max(0)

    if round_box(a, b, axle):
        return True

    d = np.hypot(p[:, 1] - centre[1], p[:, 2] - centre[2])

    if d.max() > r * reach:
        return False

    if mat in wheel_mats or mat in tyre:
        return True

    if np.abs(p[:, 0] - centre[0]).max() > island_half:
        return False

    return d.min() > r * island_in


def islands(me, co):
    _, weld = np.unique(np.round(co * 20000).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    nv = int(weld.max()) + 1
    parent = np.arange(nv)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]

        return x

    for e in me.edges:
        a, b = find(weld[e.vertices[0]]), find(weld[e.vertices[1]])

        if a != b:
            parent[a] = b

    roots = np.array([find(v) for v in range(nv)])
    first = np.array([p.vertices[0] for p in me.polygons])

    return roots[weld[first]]


def classify(o):
    me = o.data
    attr = me.attributes.get("part") or me.attributes.new("part", "INT", "FACE")
    a, b = box(o)
    values = np.zeros(len(me.polygons), np.int32)

    if "spin" in o:
        values[:] = o["spin"]
    elif round_box(a, b, front):
        values[:] = 1
    elif round_box(a, b, rear):
        values[:] = 2
    elif touches(a, b, front) or touches(a, b, rear):
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        face_island = islands(me, co)
        vert_island = np.empty(len(me.vertices), np.int64)

        for p in me.polygons:
            vert_island[list(p.vertices)] = face_island[p.index]

        mat = material_of(o)

        for isl in np.unique(face_island):
            pts = co[vert_island == isl]

            if spins(pts, mat, front):
                values[face_island == isl] = 1
            elif spins(pts, mat, rear):
                values[face_island == isl] = 2

    attr.data.foreach_set("value", values.tolist())

    for layer in list(me.uv_layers)[1:]:
        me.uv_layers.remove(layer)

    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"
    else:
        me.uv_layers.new(name="UVMap")

    return int((values == 1).sum()), int((values == 2).sum())


replace_half = float(os.environ.get("REPLACE_WHEELS", "0"))
clear_front = [float(v) for v in os.environ.get("CLEAR_FRONT", "").split(",") if v]


def sample_colour(o, faces):
    m = o.data.materials[0] if o.data.materials else None
    node = bikebake.base_node(m)
    img = node.image if node else None

    if img is None or not faces or not o.data.uv_layers:
        print("SAMPLE skip", o.name, img is not None, len(faces), len(o.data.uv_layers))
        return None

    w, h = img.size
    px = np.empty(w * h * img.channels, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, img.channels)[:, :, :3]
    uv = o.data.uv_layers[0].data
    out = []

    for f in faces:
        p = o.data.polygons[f]
        u = np.mean([uv[i].uv[0] for i in p.loop_indices]) % 1
        v = np.mean([uv[i].uv[1] for i in p.loop_indices]) % 1
        out.append(px[min(h - 1, int(v * h)), min(w - 1, int(u * w))])

    c = np.median(np.array(out), 0)

    if img.colorspace_settings.name == "sRGB":
        c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    return c


def wheel_material(name, colour, metal=0.0, rough=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    bsdf.inputs["Base Color"].default_value = (*[float(c) for c in colour], 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough

    return m


def new_wheel(value, axle, tyre_col):
    centre, r = axle
    tube = min(0.052, r * 0.17)
    bm = bmesh.new()

    def point(x, radius, a):
        return bm.verts.new((x, centre[1] + radius * math.cos(a), centre[2] + radius * math.sin(a)))

    def lathe(profile, segments, material, smooth):
        rows = [[point(x, radius, i / segments * math.tau) for x, radius in profile] for i in range(segments)]

        for i in range(segments):
            for j in range(len(profile)):
                k = (j + 1) % len(profile)
                f = bm.faces.new((rows[i][j], rows[(i + 1) % segments][j], rows[(i + 1) % segments][k], rows[i][k]))
                f.material_index = material
                f.smooth = smooth

    lathe([(tube * 0.9 * math.sin(b), r - tube + tube * math.cos(b)) for b in (j / 10 * math.tau for j in range(10))], 40, 0, True)
    rim = r - tube * 2 - 0.014
    lathe([(-0.03, rim + 0.022), (-0.036, rim + 0.004), (-0.012, rim - 0.012), (0.012, rim - 0.012), (0.036, rim + 0.004), (0.03, rim + 0.022)], 40, 1, False)
    lathe([(-0.07, 0.022), (-0.062, 0.045), (-0.03, 0.036), (0.03, 0.036), (0.062, 0.045), (0.07, 0.022)], 16, 2, False)
    lathe([(0.056, 0.062), (0.056, 0.128), (0.064, 0.128), (0.064, 0.062)], 28, 3, False)

    for i in range(28):
        side = 1 if i % 2 else -1
        a = i / 28 * math.tau
        lean = 0.55 if (i // 2) % 2 else -0.55
        root = [point(side * 0.052 + dx, 0.038, a + da) for dx, da in ((0.004, 0.0), (-0.004, 0.0), (0.0, 0.14))]
        tip = [point(side * 0.01 + dx, rim - 0.008, a + lean + da) for dx, da in ((0.003, 0.0), (-0.003, 0.0), (0.0, 0.018))]

        for j in range(3):
            f = bm.faces.new((root[j], root[(j + 1) % 3], tip[(j + 1) % 3], tip[j]))
            f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    made = []
    looks = ((f"tyre{value}", tyre_col, 0.0, 0.9), (f"rim{value}", (0.42, 0.43, 0.45), 1.0, 0.22), (f"hub{value}", (0.16, 0.17, 0.18), 1.0, 0.35), (f"disc{value}", (0.3, 0.3, 0.31), 1.0, 0.45))

    for kind, look in enumerate(looks):
        piece = bm.copy()
        bmesh.ops.delete(piece, geom=[f for f in piece.faces if f.material_index != kind], context="FACES")

        for f in piece.faces:
            f.material_index = 0

        me = bpy.data.meshes.new(look[0])
        piece.to_mesh(me)
        piece.free()
        me.materials.append(wheel_material(*look))
        me.uv_layers.new(name="UVMap")
        ob = bpy.data.objects.new(look[0], me)
        ob["spin"] = value
        scene.collection.objects.link(ob)
        made.append(ob)

    bm.free()

    return made


def tube(name, rows, material, caps=True):
    bm = bmesh.new()
    made_rows = [[bm.verts.new(p) for p in row] for row in rows]
    count = len(rows[0])

    for a, b in zip(made_rows, made_rows[1:]):
        for i in range(count if caps else count - 1):
            f = bm.faces.new((a[i], a[(i + 1) % count], b[(i + 1) % count], b[i]))
            f.smooth = True

    if caps:
        bm.faces.new(made_rows[0][::-1])
        bm.faces.new(made_rows[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.uv_layers.new(name="UVMap")
    ob = bpy.data.objects.new(name, me)
    ob["spin"] = 0
    scene.collection.objects.link(ob)

    return ob


def front_end(axle, head):
    centre, r = axle
    hub = Vector((0, centre[1], centre[2]))
    top = Vector((0, -head[0], head[1]))
    along = (hub - top).normalized()
    side = Vector((1, 0, 0))
    ahead = along.cross(side).normalized()

    def circle(at, radius):
        return [at + (side * math.cos(i / 10 * math.tau) + ahead * math.sin(i / 10 * math.tau)) * radius for i in range(10)]

    chrome = wheel_material("forkchrome", (0.45, 0.46, 0.48), 1.0, 0.15)
    black = wheel_material("forkblack", (0.018, 0.019, 0.022), 0.0, 0.25)
    made = []

    for x in (-0.085, 0.085):
        a, b = top + side * x, hub + side * x
        middle = a.lerp(b, 0.45)
        made.append(tube("forktube", [circle(a, 0.022), circle(middle, 0.022)], chrome))
        made.append(tube("forkslider", [circle(middle, 0.032), circle(b + along * 0.03, 0.028)], black))

    rows = []

    for i in range(17):
        angle = math.radians(38 + 112 * i / 16)
        rows.append([Vector((x, centre[1] - (r + 0.028 + lift) * math.cos(angle), centre[2] + (r + 0.028 + lift) * math.sin(angle))) for x, lift in ((-0.068, -0.02), (-0.048, 0.002), (0, 0.012), (0.048, 0.002), (0.068, -0.02))])

    made.append(tube("frontfender", rows, black, False))

    return made


if replace_half > 0:
    made = []

    for value, axle in ((1, front), (2, rear)):
        centre, r = axle
        tyre_cols = []

        for o in parts:
            me = o.data
            centres = np.array([tuple(p.center) for p in me.polygons], np.float32)

            if len(centres) == 0:
                continue

            d = np.hypot(centres[:, 1] - centre[1], centres[:, 2] - centre[2])
            across = np.abs(centres[:, 0] - centre[0])
            inside = (d < r * 1.12) & (across < replace_half)
            inside |= (d > r * 0.72) & (d < r * 1.3) & (across < replace_half * 2) & (centres[:, 2] < centre[2] - r * 0.45)

            if clear_front and value == 1:
                round_ = np.hypot(centres[:, 2] - centre[2], centres[:, 1] - centre[1])
                inside |= (-centres[:, 1] > clear_front[0]) & (centres[:, 2] < clear_front[1]) & (round_ < r * 1.4)

            if clear_front and value == 2:
                inside |= (centres[:, 2] < 0.15) & (centres[:, 1] > 0.3)

            tyre_band = np.where(inside & (d > r * 0.78))[0].tolist()
            tc = sample_colour(o, tyre_band[:400])

            if tc is not None:
                tyre_cols.append(tc)

            bm = bmesh.new()
            bm.from_mesh(me)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.where(inside)[0]], context="FACES")
            bm.to_mesh(me)
            bm.free()

        tyre_col = np.median(tyre_cols, 0) if tyre_cols else np.array([0.03, 0.03, 0.03])
        made += new_wheel(value, axle, tyre_col)
        print("REPLACED", value, np.round(tyre_col, 3))

    if clear_front:
        made += front_end(front, clear_front[2:4])

    parts.extend(made)

for o in [o for o in parts if len(o.data.polygons) == 0]:
    parts.remove(o)
    bpy.data.objects.remove(o)

counts = np.array([classify(o) for o in parts])
print("ISLAND FACES front", int(counts[:, 0].sum()), "rear", int(counts[:, 1].sum()))

ahead = np.array([-math.cos(rake), math.sin(rake)])
force_steer = [n for n in os.environ.get("STEER_FORCE", "").split(",") if n]
force_body = [n for n in os.environ.get("BODY_FORCE", "").split(",") if n]
steer_faces = 0

for o in parts:
    me = o.data
    values = np.zeros(len(me.polygons), np.int32)
    me.attributes["part"].data.foreach_get("value", values)

    if (values != 0).all():
        continue

    co = np.array([v.co for v in me.vertices])

    for n, faces in enumerate(face_islands(me)):
        faces = [f for f in faces if values[f] == 0]

        if not faces:
            continue

        pts = co[sorted({v for f in faces for v in me.polygons[f].vertices})]
        lead = (pts[:, 1:] - head[1:]) @ ahead
        lo_, hi_ = pts.min(0), pts.max(0)
        tag = f"{o.name}#{n}"
        front_end = lead.min() >= -steer_back
        bars = lo_[2] >= bar_floor and hi_[1] < 0.05 and hi_[2] >= bar_floor + 0.07
        wheel_zone = np.hypot(pts[:, 1] - front[0][1], pts[:, 2] - front[0][2]).max() < front[1] * 1.5 and np.abs(pts[:, 0]).max() < 0.2 and lead.min() > -0.2
        steer = (front_end or bars or wheel_zone or tag in force_steer) and tag not in force_body

        if steer:
            values[faces] = 3
            steer_faces += len(faces)

        if hi_[2] > 0.6 and lo_[1] < head[1] + 0.45 and (steer or lead.max() > -0.25):
            print("STEERCAND", "steer" if steer else "body", tag, len(faces), np.round(lo_, 3).tolist(), np.round(hi_, 3).tolist(), round(float(lead.min()), 3))

    me.attributes["part"].data.foreach_set("value", values.tolist())

print("STEER faces", steer_faces)

if os.environ.get("PARTS_ONLY"):
    tints = [(0.55, 0.55, 0.57), (0.95, 0.8, 0.1), (0.2, 0.4, 0.95), (0.9, 0.15, 0.15)]
    looks = []

    for i, c in enumerate(tints):
        m = bpy.data.materials.new(f"part{i}")
        m.use_nodes = True
        [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0].inputs["Base Color"].default_value = (*c, 1)
        looks.append(m)

    for o in parts:
        values = np.zeros(len(o.data.polygons), np.int32)
        o.data.attributes["part"].data.foreach_get("value", values)
        o.data.materials.clear()

        for m in looks:
            o.data.materials.append(m)

        o.data.polygons.foreach_set("material_index", values.tolist())

    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.7, 0.72, 0.75, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3
    sun.rotation_euler = (0.8, 0.2, 0.6)
    scene.collection.objects.link(sun)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1000
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.5

    for name, loc, rot, size in (("head_side", (5, -0.5, 0.8), (1.5708, 0, 1.5708), 0.9), ("head_top", (0, -0.45, 5), (0, 0, 0), 0.9), ("side", (5, 0, 0.6), (1.5708, 0, 1.5708), 2.5), ("other", (-5, 0, 0.6), (1.5708, 0, -1.5708), 2.5), ("top", (0, 0, 5), (0, 0, 0), 2.5), ("q34", (3.5, -3.5, 2.5), (1.1, 0, 0.785), 3.2)):
        cam.data.ortho_scale = size
        cam.location = loc
        cam.rotation_euler = rot
        scene.render.filepath = os.path.join(out, f"parts_{name}.png")
        bpy.ops.render.render(write_still=True)

    sys.exit(0)


def ring(o, value, axle):
    me = o.data
    centre, r = axle
    a, b = box(o)

    if wheel_mats and material_of(o) not in wheel_mats:
        return

    if not touches(a, b, axle):
        return

    attr = me.attributes["part"]
    values = np.zeros(len(me.polygons), np.int32)
    attr.data.foreach_get("value", values)
    centres = np.array([tuple(p.center) for p in me.polygons], np.float32)
    d = np.hypot(centres[:, 1] - centre[1], centres[:, 2] - centre[2])
    normals = np.array([tuple(p.normal) for p in me.polygons], np.float32)
    radial = np.stack([np.zeros(len(d)), centres[:, 1] - centre[1], centres[:, 2] - centre[2]], 1) / np.maximum(d, 1e-6)[:, None]
    facing = (normals * radial).sum(1)
    far = np.array([max(math.hypot(me.vertices[v].co[1] - centre[1], me.vertices[v].co[2] - centre[2]) for v in p.vertices) for p in me.polygons])
    band = (d > r * ring_in) & (far < r * (ring_out + 0.01)) & (np.abs(centres[:, 0] - centre[0]) < ring_half) & (values == 0) & (facing > -0.3)
    values[band] = value
    attr.data.foreach_set("value", values.tolist())


for k in os.environ.get("RING_ONLY", ""):
    for o in parts:
        attr = o.data.attributes["part"]
        values = np.zeros(len(o.data.polygons), np.int32)
        attr.data.foreach_get("value", values)
        values[values == int(k)] = 0
        attr.data.foreach_set("value", values.tolist())

    counts[:, int(k) - 1] = 0

if ring_half > 0:
    for k, axle in ((1, front), (2, rear)):
        if counts[:, k - 1].sum() < 300 or str(k) in os.environ.get("RING_AXLES", ""):
            for o in parts:
                ring(o, k, axle)

            print("RING FALLBACK", k)

high = None

if os.environ.get("HIGH", "1") != "0" and not bikebake.BIKES[bike].get("straight"):
    high = bikebake.high_copy(scene, parts, int(os.environ.get("HIGH_LEVEL", "2")))

fit_budget(budget)

for o in [o for o in parts if len(o.data.polygons) == 0]:
    parts.remove(o)
    bpy.data.objects.remove(o)


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]

    if len(objs) > 1:
        bpy.ops.object.join()

    ob = bpy.context.view_layer.objects.active
    ob.name = name

    return ob


bikebake.split_parts(bikebake.BIKES[bike], parts)
bikebake.drop_badges(bikebake.BIKES[bike], parts)

if bikebake.BIKES[bike].get("mirrors"):
    parts.extend(bikebake.mirror_parts(scene, parts))

low = join(parts, "full")

if bikebake.BIKES[bike].get("straight"):
    front, rear = bikebake.straighten(low, os.path.join(here, f"bikestraight_{bike}.npz"), (front, rear))
    size = points([low]).max(0) - points([low]).min(0)

me = low.data
nl = len(me.loops)
ls = np.empty(len(me.polygons), np.int32)
me.polygons.foreach_get("loop_start", ls)
lt = np.empty(len(me.polygons), np.int32)
me.polygons.foreach_get("loop_total", lt)
loop_face = np.repeat(np.arange(len(me.polygons)), lt)
facing = np.empty(nl * 3, np.float32)
me.corner_normals.foreach_get("vector", facing)
facing = facing.reshape(-1, 3)
flat_normals = np.empty(len(me.polygons) * 3, np.float32)
me.polygons.foreach_get("normal", flat_normals)
backwards = (facing * flat_normals.reshape(-1, 3)[loop_face]).sum(1) < -0.2

if backwards.any():
    facing[backwards] *= -1
    me.normals_split_custom_set(facing.tolist())

print("NORMALS turned", int(backwards.sum()), "of", nl)
bikebake.paint_out(bikebake.BIKES[bike])
bikebake.weld(low)
bikebake.unwrap(low, bikebake.BIKES[bike])


def take(value, name):
    copy = low.copy()
    copy.data = low.data.copy()
    copy.name = name
    scene.collection.objects.link(copy)
    bm = bmesh.new()
    bm.from_mesh(copy.data)
    layer = bm.faces.layers.int.get("part")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[layer] != value], context="FACES")
    bm.to_mesh(copy.data)
    bm.free()

    return copy


tracks = [(np.array(a[0], np.float64), float(a[1])) for a in (front, rear)]
albedo = bikebake.bake(bike, scene, low, out, tracks, high)


def lift_paint(path, names, rough, metal, floor):
    from PIL import Image, ImageDraw

    img = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255
    size = img.shape[0]
    shape = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(shape)
    me = low.data
    me.calc_loop_triangles()
    uv = me.uv_layers["Atlas"].data
    wanted = {i for i, m in enumerate(me.materials) if m and m.name in names}

    for t in me.loop_triangles:
        if t.material_index in wanted:
            draw.polygon([(uv[i].uv[0] * size, (1 - uv[i].uv[1]) * size) for i in t.loops], fill=255, outline=255)

    mask = np.asarray(shape) > 0
    grain = np.random.default_rng(5).normal(0, 0.004, mask.sum())
    img[mask, 0] = np.clip(rough + grain, 0.052, 0.07)
    img[mask, 1] = metal
    img[mask, 2] = np.maximum(img[mask, 2], floor)
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(path, optimize=True)
    print("PAINTMAT texels", int(mask.sum()), "ao mean", round(float(img[mask, 2].mean()), 3))


lift_paint(os.path.join(out, "body.mat.png"), {"paint_black"}, float(os.environ.get("PAINT_ROUGH", "0.059")), float(os.environ.get("PAINT_METAL", "0.08")), float(os.environ.get("PAINT_AO", "0.84")))
body_ob = take(0, "body")
front_ob = take(1, "wheelF")
rear_ob = take(2, "wheelR")
fork_ob = take(3, "fork")
image = bpy.data.images.load(albedo)
body_mat = bpy.data.materials.new("body_mat")
body_mat.use_nodes = True
bsdf = [n for n in body_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
bsdf.inputs["Roughness"].default_value = 0.6
tex = body_mat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = image
body_mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

for ob in (low, body_ob, front_ob, rear_ob, fork_ob):
    mesh = ob.data

    for layer in [l.name for l in mesh.uv_layers if l.name != "Atlas"]:
        mesh.uv_layers.remove(mesh.uv_layers[layer])

    mesh.uv_layers["Atlas"].name = "UVMap"

    for attr in [a.name for a in mesh.color_attributes]:
        mesh.color_attributes.remove(mesh.color_attributes[attr])

    col = mesh.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    col.data.foreach_set("color", np.ones(len(mesh.loops) * 4, np.float32))
    mesh.color_attributes.active_color = col
    mesh.materials.clear()
    mesh.materials.append(body_mat)

    for p in mesh.polygons:
        p.material_index = 0


def export(objs, path, images):
    bpy.ops.object.select_all(action="DESELECT")

    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        use_selection=True,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT" if images else "PLACEHOLDER",
        export_image_format="JPEG",
        export_jpeg_quality=92,
        export_vertex_color="ACTIVE",
    )


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


export([low], os.path.join(out, "lodsrc.glb"), False)
full_tris = tris(low)
export([body_ob], os.path.join(out, "body.glb"), True)

for ob, axle in ((front_ob, front), (rear_ob, rear)):
    ob.data.transform(Matrix.Translation((0, -axle[0][1], -axle[0][2])))
    export([ob], os.path.join(out, f"{ob.name}.glb"), False)

fork_ob.data.transform(Matrix.Translation((0, -head[1], -head[2])))
export([fork_ob], os.path.join(out, "fork.glb"), False)

info = {
    "front": [0.0, float(front[0][2]), float(-front[0][1])],
    "rear": [0.0, float(rear[0][2]), float(-rear[0][1])],
    "wheel": front[1],
    "rear_wheel": rear[1],
    "full_tris": full_tris,
    "body_tris": tris(body_ob),
    "front_tris": tris(front_ob),
    "rear_tris": tris(rear_ob),
    "fork_tris": tris(fork_ob),
    "head": [0.0, float(head[2]), float(-head[1])],
    "rake": math.degrees(rake),
    "size": [float(v) for v in size],
}

with open(os.path.join(out, "split.json"), "w") as f:
    json.dump(info, f)

print("SPLIT", json.dumps(info))
