"""MifBlender export for the excavation assets. All tiers share one chart set per asset."""

import sys
import json
from collections import Counter
from math import sin, cos, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector as V
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path.home() / "ssd/ironflare/mif-test/blender-user/scripts/addons"))
from MifBlender.ops_create import op_create_mesh

root = Path.home() / "ssd/ironflare/rebuild323"
out = root / "mif"
X, Y, Z = [V(p) for p in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
quad = ((0, 0), (1, 0), (1, 1), (0, 1))
charts = {}


def atlas(number, finishes, size=1024, channels=3):
    global code, spec, pbr, rng, pixels
    code = number
    spec = json.loads((root / "spec.json").read_text())[number]
    pbr = finishes
    rng = np.random.default_rng(229 * int(number))
    pixels = np.full((size, size, channels), 255, dtype="uint8")


def chart(key, rect, finish, color, paint, pad=5):
    x, y, w, h = rect
    W, H = w - 2 * pad, h - 2 * pad
    v, u = np.mgrid[0:H, 0:W].astype("f")
    u /= W - 1
    v /= H - 1

    def noise(nx, ny=None):
        a = rng.standard_normal((ny or nx, nx), dtype="f")
        return np.asarray(Image.fromarray(a).resize((W, H), Image.Resampling.BICUBIC))

    grain = rng.standard_normal(u.shape, dtype="f")
    rgb = np.broadcast_to(np.array(color, dtype="f"), (H, W, 3)).copy()
    alpha = paint(key, rgb, u, v, noise, grain)
    pixels[y : y + h, x : x + w, :3] = np.pad(
        np.clip(rgb, 0, 255), ((pad, pad), (pad, pad), (0, 0)), mode="edge"
    )
    if alpha is not None:
        pixels[y : y + h, x : x + w, 3] = np.pad(alpha, (pad, pad), mode="edge")
    charts[key] = (x + pad + 0.5, y + pad + 0.5, W - 1, H - 1, finish)


def tint(rgb, color, amount):
    a = np.clip(amount, 0, 1)[..., None]
    rgb[:] = rgb * (1 - a) + np.asarray(color) * a


def face(points, key, normal=None, uv=None, normals=None):
    points = list(map(V, points))
    if uv is None:
        uv = (
            quad
            if len(points) == 4
            else [
                (0.5 + 0.47 * cos(i * tau / len(points)), 0.5 + 0.47 * sin(i * tau / len(points)))
                for i in range(len(points))
            ]
        )
    if normal is not None and (points[1] - points[0]).cross(points[-1] - points[0]).dot(normal) < 0:
        points.reverse()
        uv = uv[::-1]
        if normals is not None:
            normals = normals[::-1]
    x, y, w, h, finish = charts[key]
    idx = []
    for p in points:
        pt = tuple(round(v, 7) for v in p)
        idx.append(vertices.setdefault(pt, len(vertices)))
    assert len(set(idx)) == len(uv) == len(idx)
    faces.append(idx)
    uvs.append([((x + u * w) / len(pixels), (y + v * h) / len(pixels)) for u, v in uv])
    slots.append(list(pbr).index(finish))
    shades.extend([tuple(V(v).normalized()) for v in normals] if normals else [None] * len(points))
    counts[key] += len(points) - 2


def block(c, d, key, omit="", over=None):
    x, y, z = V(c) - 0.5 * V(d)
    a, b, h = d
    for tag, o, i, j, n in (
        ("w", (x, y + b, z), -Y * b, Z * h, -X),
        ("e", (x + a, y, z), Y * b, Z * h, X),
        ("f", (x, y, z), X * a, Z * h, -Y),
        ("b", (x + a, y + b, z), -X * a, Z * h, Y),
        ("t", (x, y, z + h), X * a, Y * b, Z),
        ("u", (x, y + b, z), X * a, -Y * b, -Z),
    ):
        if tag not in omit:
            face([V(o) + s * i + t * j for s, t in quad], (over or {}).get(tag, key), n)


def build(model, browser_shade=None):
    global vertices, faces, uvs, slots, shades, counts
    for tier, label in enumerate((code, code + "-medium", code + "-high")):
        if "--" in sys.argv and label not in sys.argv[sys.argv.index("--") + 1 :]:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        vertices, faces, uvs, slots, shades, counts = {}, [], [], [], [], Counter()
        model(tier)
        cap = int(spec["cap"] * (1 + tier * 0.5))
        if tier == 0:
            cap = min(
                cap, json.loads((root / "before" / (code + ".stats.json")).read_text())["triangles"]
            )
        triangles = sum(counts.values())
        print(label, triangles, cap, counts, flush=True)
        assert triangles <= cap and set(slots) == set(range(len(pbr)))
        for op, key in ((min, "lo"), (max, "hi")):
            actual = np.array([op(axis) for axis in zip(*vertices)])
            assert np.max(abs(actual - spec[key])) < 0.0001, (key, actual)
        with TemporaryDirectory(dir="/home/siduck/ssd/tmp", prefix="mif-" + code + "-") as folder:
            path = Path(folder) / (
                code + "-finishes" + (".png" if pixels.shape[2] == 4 else ".jpg")
            )
            Image.fromarray(pixels[::-1]).save(path, quality=94, subsampling=0)
            image = bpy.data.images.load(str(path))
            image.pack()
            image.filepath = "//" + path.name
        names = []
        for key, (rough, metal, specular) in pbr.items():
            mat = bpy.data.materials.new(spec["asset"].split("/")[-1] + " " + key)
            names.append(mat.name)
            mat.use_nodes = True
            tree = mat.node_tree
            shader = tree.nodes.get("Principled BSDF")
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = image
            tex.location = (-440, 330)
            tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
            if key == "open cuts":
                mat.surface_render_method = "DITHERED"
                gate = tree.nodes.new("ShaderNodeMath")
                gate.operation = "GREATER_THAN"
                gate.location = (-220, -110)
                gate.inputs[1].default_value = 0.5
                tree.links.new(tex.outputs["Alpha"], gate.inputs[0])
                tree.links.new(gate.outputs[0], shader.inputs["Alpha"])
            shader.inputs["Roughness"].default_value = rough
            shader.inputs["Metallic"].default_value = metal
            shader.inputs["Specular IOR Level"].default_value = specular
        info = op_create_mesh(
            dict(
                name=spec["asset"],
                vertices=list(vertices),
                faces=faces,
                uvs={"Charts": uvs},
                materials=names,
                materialIndices=slots,
                smooth=True,
            )
        )
        assert not info.get("insideOutParts") and not info.get("zeroAreaFaces"), info
        mesh = bpy.data.objects[info["name"]].data
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles) == triangles
        for poly in mesh.polygons:
            for i in poly.loop_indices:
                if shades[i] is None:
                    shades[i] = tuple(poly.normal)
        mesh.normals_split_custom_set(shades)
        bpy.ops.wm.save_as_mainfile(filepath=str(out / (label + ".blend")), compress=True)
        extra = {}
        if browser_shade is not None:
            occlusion = mesh.color_attributes.new(name="Sheltered faces", type="BYTE_COLOR", domain="CORNER")
            for poly in mesh.polygons:
                light = browser_shade(poly)
                for corner in poly.loop_indices:
                    occlusion.data[corner].color = (light, light, light, 1.)
            mesh.color_attributes.active_color = occlusion
            extra["export_vertex_color"] = "ACTIVE"
        bpy.ops.export_scene.gltf(
            **extra,
            filepath=str(out / (label + ".glb")),
            export_format="GLB",
            export_image_format="AUTO",
            export_yup=True,
            export_animations=False,
        )
