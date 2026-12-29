"""Two alpine haul ropes. End rings overlap adjacent 12 m spans by 30 mm.

The game placement applies the grade and vertical scale in alpinelift.zig.
Both local endpoints therefore have zero elevation. Keep the sag symmetric
and never bake the station-to-station slope into the wire mesh.
"""

from math import cos, sin, sqrt, tau

import bpy
import numpy as np
from mathutils import Vector as V
from PIL import Image

materials = ("Stranded zinc steel", "Swage", "Wire cores")
vertices, polygons, uv_map, split, colors = {}, [], [], [], []
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
half = 6.01526
seat = 1.799
sag = 0.4
gauge = (0.0314, 0.02817)
length = 0.36
stop = 5.195


def paint(key):
    w, h = [(256, 128), (128, 96), (96, 96)][materials.index(key)]
    v, u = (np.mgrid[:h, :w].astype(np.float32) + 0.5) / (np.float32([h, w])[:, None, None])
    rng = np.random.default_rng(3214 + w)

    def noise(a, b):
        out = rng.standard_normal((b, a), dtype=np.float32)
        return np.asarray(Image.fromarray(out).resize((w, h), Image.Resampling.BICUBIC))

    grain = noise(w, h)
    cloud = noise(17, 9)
    if key == materials[0]:
        # Six rope lays, each made up of finer wire, with burnished crowns
        # and a thin dark groove between lays. Both texture axes are periodic.
        phase = (u * 8 + v * 6) % 1
        bright = np.sin(np.pi * phase) ** 0.76
        burnish = np.exp(-(((phase - 0.307) / 0.178) ** 2))
        fine = 0.061 * np.cos(tau * (v * 24 - u * 26))
        c = 0.172 + 0.372 * bright + 0.163 * burnish + fine + 0.014 * cloud + 0.021 * grain
        c -= 0.159 * np.exp(-(((phase - 0.88) / 0.067) ** 2))
        # Graphite remains in the underside of the working rope.
        c *= 0.853 + 0.127 * np.sin(v * tau) - 0.085 * np.cos(2 * v * tau)
    elif key == materials[1]:
        edge = np.minimum(u, 1 - u)
        c = 0.177 + grain * 0.023 + cloud * 0.024 + 0.016 * noise(113, 3)
        c -= 0.11 * np.exp(-(((edge - 0.024) / 0.019) ** 2))
        c += 0.149 * np.exp(-(((edge - 0.055) / 0.012) ** 2))
        c += 0.027 * np.cos(v * tau - 0.85)
    else:
        c = 0.104 + grain * 0.037
        for i in range(7):
            a = tau * i / 6
            r = 0.303 if i < 6 else 0
            x, y = u - 0.5 - r * cos(a), v - 0.5 - r * sin(a)
            d = np.hypot(x, y)
            c += np.where(d < 0.135, 0.248 + 0.062 * noise(21, 24) + y * 0.54, 0)
            c += 0.19 * np.exp(-(((d - 0.115) / 0.013) ** 2))
    pix = np.ones((h, w, 4), np.float32)
    pix[:, :, :3] = np.clip(c[:, :, None] * np.float32([1.02, 0.975, 0.918]), 0.01, 1)
    image = bpy.data.images.new(key, w, h, alpha=False)
    image.pixels.foreach_set(pix.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.507
    bsdf.inputs["Metallic"].default_value = 0.873 if key == materials[1] else 0.574
    return mat


def face(pts, uv, normals, key):
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(sum(normals, V())) < 0:
        pts = pts[::-1]
        uv = uv[::-1]
        normals = normals[::-1]
    polygons.append(tuple(vertices.setdefault(tuple(p), len(vertices)) for p in pts))
    uv_map.extend(uv)
    split.extend(normals)
    colors.append(key)


def z_at(y):
    return sag * ((y / half) ** 2 - 1)


def strand(x, ys, width, height, sides, kind):
    # The low tier's circumscribed quadrilateral keeps its full projected
    # gauge between views. All tiers use the same two axial diameters.
    start = tau / 20 if sides == 4 else tau / 4 if sides % 2 else 0
    radial = [(cos(start + i * tau / sides), sin(start + i * tau / sides)) for i in range(sides)]
    ax = max(abs(u) for u, v in radial)
    az = max(v for u, v in radial)
    neg = -min(v for u, v in radial)
    radial = [(u / ax, v / (az if v > 0 else neg)) for u, v in radial]
    arc = 0
    prev, ns, last = [], [], 0
    for k, y in enumerate(ys):
        center = V((x, y, z_at(y)))
        row = [center + X * (width * u) + Z * (height * v) for u, v in radial]
        slope = 2 * sag * y / half**2
        normals = [V((u / width, -v * slope / height, v / height)).normalized() for u, v in radial]
        if k:
            arc += sqrt((y - ys[k - 1]) ** 2 + (z_at(y) - z_at(ys[k - 1])) ** 2)
        u = arc / 0.485 if not kind else (y - ys[0]) / length
        if k:
            for i in range(sides):
                j = (i + 1) % sides
                st = [(last, i / sides), (u, i / sides), (u, (i + 1) / sides), (last, (i + 1) / sides)]
                face([prev[i], row[i], row[j], prev[j]], st, [ns[i], normals[i], normals[j], ns[j]], kind)
        if k == 0 or k == len(ys) - 1:
            cap = [(0.5 + 0.433 * u, 0.5 + 0.433 * v) for u, v in radial]
            face(row, cap, [Y if k else -Y] * sides, 1 if kind else 2)
        prev, ns, last = row, normals, u


def cables():
    for sign in (-1, 1):
        x = sign * seat
        # Exact midpoint and endpoints. Spend one extra longitudinal division
        # near each swage so the sleeve cannot drift off its guide segment.
        ys = [0, 1.73, 3.46, 5.195, half]
        if tier == 2:
            ys = [0, 1.30, 2.60, 3.90, 5.195, half]
        strand(x, [-y for y in reversed(ys[1:])] + ys, *gauge, (4, 6, 7)[tier], 0)
        for s in (-1, 1):
            strand(x, [s * stop - length / 2, s * stop + length / 2], hi.x - seat, 0.0437, (5, 7, 8)[tier], 1)


def build(spec, level):
    global lo, hi, tier
    lo, hi = V(spec["lo"]), V(spec["hi"])
    tier = level
    for store in (vertices, polygons, uv_map, split, colors):
        store.clear()
    cap = spec["cap"] * (2 + tier) // 2
    for part in [cables]:
        part()
        print(part.__name__, sum(len(p) - 2 for p in polygons))
    mesh = bpy.data.meshes.new("Haul rope pair")
    mesh.from_pydata(list(vertices), [], polygons)
    mesh.update()
    assert not mesh.validate(verbose=True), (
        len(mesh.polygons),
        len(polygons),
        sum(len(p) - 2 for p in polygons),
    )
    count = sum(len(p) - 2 for p in polygons)
    assert count <= cap, (count, cap)
    xyz = np.asarray(list(vertices))
    assert np.max(abs(xyz.min(0) - lo)) < 0.001, (xyz.min(0), lo)
    assert np.max(abs(xyz.max(0) - hi)) < 0.001, (xyz.max(0), hi)
    for key in materials:
        mesh.materials.append(paint(key))
    mesh.polygons.foreach_set("material_index", np.asarray(colors, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(colors), dtype=bool))
    uv = mesh.uv_layers.new(name="Helix")
    uv.data.foreach_set("uv", np.array(uv_map, dtype=np.float32).ravel())
    mesh.normals_split_custom_set(split)
    obj = bpy.data.objects.new("Alpine lift span", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return {"triangles": count, "materials": materials}
