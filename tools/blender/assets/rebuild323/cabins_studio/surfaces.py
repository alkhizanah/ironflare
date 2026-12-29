"""Construction charts, metre-space geometry and a single packed atlas shared by the PBR finishes."""

from pathlib import Path
from tempfile import TemporaryDirectory
from math import pi, tau, sin, cos, sqrt, atan2
import bpy
import numpy as np
from mathutils import Vector as V
from PIL import Image

X, Y, Z = [V(x) for x in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
QUAD = ((0, 0), (1, 0), (1, 1), (0, 1))
verts, faces, uvset, tags, ids, shades = [], [], [], [], {}, []
rng = np.random.default_rng(int(number) * 1000)
charts = {}
finishes = {}
PBR = {}


def atlas(size):
    global pixels
    pixels = np.zeros((size, size, 3), dtype=np.uint8)


def chart(name, x, y, w, h, base, group, brush, pad=6):
    """Padded chart coordinates run from the bottom left, just like the model UVs."""
    W, H = w - 2 * pad, h - 2 * pad
    v, u = np.mgrid[0:H, 0:W].astype("f")
    u /= W - 1
    v /= H - 1
    grain = rng.standard_normal(u.shape, dtype="f")

    def noise(cols, rows=None):
        a = rng.standard_normal((rows or cols, cols), dtype="f")
        return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))

    rgb = np.broadcast_to(np.array(list(bytes.fromhex(base)), dtype="f"), (H, W, 3)).copy()
    brush(rgb, u, v, grain, noise, name)
    pixels[y : y + h, x : x + w] = np.pad(
        np.clip(rgb, 0, 255), ((pad, pad), (pad, pad), (0, 0)), mode="edge"
    )
    charts[name] = (x + pad + 0.5, y + pad + 0.5, W - 1, H - 1)
    finishes[name] = group


def face(points, tag, normal=None, uv=None, soft=False):
    pts = list(map(V, points))
    if uv is None:
        uv = (
            QUAD
            if len(pts) == 4
            else [
                (0.5 + 0.48 * cos(tau * i / len(pts)), 0.5 + 0.48 * sin(tau * i / len(pts)))
                for i in range(len(pts))
            ]
        )
    if normal is not None and (pts[1] - pts[0]).cross(pts[-1] - pts[0]).dot(normal) < 0:
        pts.reverse()
        uv = uv[::-1]
    x, y, w, h = charts[tag]
    assert len(uv) == len(pts)
    ring = []
    for p, (s, t) in zip(pts, uv):
        p = tuple(round(q, 6) for q in p)
        if p not in ids:
            ids[p] = len(verts)
            verts.append(p)
        ring.append(ids[p])
        uvset.append(((x + w * s) / len(pixels), (y + h * t) / len(pixels)))
    assert len(set(ring)) == len(pts)
    faces.append(ring)
    tags.append(finishes[tag])
    shades.append(soft)


def block(c, d, tag, omit="", over=None):
    """Face tags are west, east, front, back, top and underside."""
    x, y, z = V(c) - V(d) * 0.5
    a, b, h = d
    for side, o, lift, rise, N in (
        ("w", (x, y + b, z), -Y * b, Z * h, -X),
        ("e", (x + a, y, z), Y * b, Z * h, X),
        ("f", (x, y, z), X * a, Z * h, -Y),
        ("b", (x + a, y + b, z), -X * a, Z * h, Y),
        ("t", (x, y, z + h), X * a, Y * b, Z),
        ("u", (x, y, z), X * a, Y * b, -Z),
    ):
        if side not in omit:
            face([V(o) + lift * s + rise * t for s, t in QUAD], (over or {}).get(side, tag), N)


def member(a, b, w, d, tag, cap=True):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    v = u.cross(Z if abs(u.z) < 0.98 else X).normalized()
    k = u.cross(v)
    profile = [v * ((s - 0.5) * w) + k * ((t - 0.5) * d) for s, t in QUAD]
    for i, p in enumerate(profile):
        q = profile[i - 1]
        face([a + q, a + p, b + p, b + q], tag)
    if cap:
        face([a + p for p in profile], tag, -u)
        face([b + p for p in profile], tag, u)


def tube(a, b, r, n, tag, cap=True):
    a, b = V(a), V(b)
    u = (b - a).normalized()
    x = u.cross(Z if abs(u.z) < 0.98 else X).normalized()
    y = u.cross(x)
    path = [r * (x * cos(i * tau / n) + y * sin(i * tau / n)) for i in range(n)]
    for i, p in enumerate(path):
        q = path[i - 1]
        face([a + q, a + p, b + p, b + q], tag, uv=[((i + s) / n, t) for s, t in QUAD], soft=True)
    if cap:
        face([a + p for p in path], tag, -u)
        face([b + p for p in path], tag, u)


def finish():
    n = sum(len(f) - 2 for f in faces)
    print("Triangles", n, limit, flush=True)
    assert n <= limit
    for op, key in ((min, "lo"), (max, "hi")):
        bound = np.array([op(axis) for axis in zip(*verts)])
        assert np.max(abs(bound - spec[key])) < 0.0001, (key, bound, spec[key])
    mesh = bpy.data.meshes.new(spec["asset"])
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    with TemporaryDirectory(prefix="studio-" + number + "-", dir="/home/siduck/ssd/tmp") as folder:
        path = Path(folder) / (number + "-finishes.jpg")
        Image.fromarray(pixels[::-1]).save(path, quality=94, subsampling=0)
        image = bpy.data.images.load(str(path))
        image.pack()
        image.filepath = "//" + path.name
    for name, (rough, metal) in PBR.items():
        mat = bpy.data.materials.new(spec["asset"].split("/")[-1] + " " + name)
        mat.use_nodes = True
        tree = mat.node_tree
        bs = tree.nodes.get("Principled BSDF")
        tx = tree.nodes.new("ShaderNodeTexImage")
        tx.location = (-430, 300)
        tx.image = image
        tree.links.new(tx.outputs[0], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = rough
        bs.inputs["Metallic"].default_value = metal
        if name in globals().get("IOR", {}):
            bs.inputs["IOR"].default_value = IOR[name]
        mesh.materials.append(mat)
    assert set(tags) == set(PBR)
    for poly, tag, shade in zip(mesh.polygons, tags, shades):
        poly.material_index = list(PBR).index(tag)
        poly.use_smooth = shade
    layer = mesh.uv_layers.new(name="Charts")
    layer.data.foreach_set("uv", np.array(uvset, dtype="f").ravel())
    obj = bpy.data.objects.new(spec["asset"], mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": n, "materials": list(PBR)}
