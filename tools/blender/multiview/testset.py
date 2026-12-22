import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

SIX = {"front": (0, 0), "right": (90, 0), "back": (180, 0), "left": (270, 0), "top": (0, 90), "bottom": (0, -90)}
OBLIQUE = {f"az{a}_el20": (a, 20) for a in (45, 135, 225, 315)}
UNSEEN = [(22, 15), (68, 30), (112, 10), (158, 35), (202, 20), (248, 12), (292, 32), (338, 18), (45, 50), (225, 50), (135, -10), (315, 5)]


def axes(az, el):
    a, e = math.radians(az), math.radians(el)
    right = Vector((math.cos(a), math.sin(a), 0))
    up = Vector((-math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e)))

    return right, up, right.cross(up)


def paint(mat, size):
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base = bsdf.inputs["Base Color"]
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "Color" if mat.get("vc") is None else mat["vc"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    last = col.outputs[0]

    for scale, amount in ((14 / size, 0.35), (60 / size, 0.35), (200 / size, 0.25)):
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 3
        nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMapRange")
        mul.inputs[1].default_value, mul.inputs[2].default_value = 0.3, 0.7
        mul.inputs[3].default_value, mul.inputs[4].default_value = 1 - amount, 1 + amount
        nt.links.new(noise.outputs[0], mul.inputs[0])
        vec = nt.nodes.new("ShaderNodeVectorMath")
        vec.operation = "SCALE"
        nt.links.new(last, vec.inputs[0])
        nt.links.new(mul.outputs[0], vec.inputs["Scale"])
        last = vec.outputs[0]

    nt.links.new(last, base)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH" and len(o.data.polygons) > 12 and not o.name.startswith("Icosphere")]

    for o in list(bpy.context.scene.objects):
        if o not in obs:
            o.hide_render = True

    points = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices])
    lo, hi = points.min(0), points.max(0)
    shift = Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))

    for o in obs:
        world = o.matrix_world.copy()
        o.parent = None

        for m in list(o.modifiers):
            o.modifiers.remove(m)

        o.data.transform(shift @ world)
        o.matrix_world = Matrix.Identity(4)

    return obs, hi - lo


def dump(obs, out):
    verts, faces, base = [], [], 0

    for o in obs:
        me = o.data
        me.calc_loop_triangles()
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        f = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", f)
        verts.append(v.reshape(-1, 3))
        faces.append(f.reshape(-1, 3) + base)
        base += len(verts[-1])

    np.savez(out, verts=np.concatenate(verts), faces=np.concatenate(faces))


def scene(size, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 3
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 3
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs[1].default_value, ramp.inputs[2].default_value = -1, 1
    ramp.inputs[3].default_value, ramp.inputs[4].default_value = 0.55, 1.15
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs["Strength"])
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 0.9
    sun.data.angle = 1.2
    sun.rotation_euler = (math.radians(35), 0, math.radians(20))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"

    return sc, cam


def shoot(sc, cam, dims, az, el, res, path):
    right, up, back = axes(az, el)
    centre = Vector((0, 0, dims[2] / 2))
    span = float(np.linalg.norm(dims)) * 1.05
    half = [sum(abs(a[i]) * dims[i] for i in range(3)) for a in (right, up)]
    span = max(half) * 1.12
    cam.data.ortho_scale = span
    cam.data.clip_end = 1000
    m = Matrix((right, up, back)).transposed().to_4x4()
    m.translation = centre + back * float(np.linalg.norm(dims)) * 2
    cam.matrix_world = m
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

    return {"az": az, "el": el, "centre": list(centre), "span": span, "res": res}


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    src, out, samples = args[0], args[1], int(args[2]) if len(args) > 2 else 24
    obs, dims = load(src)

    for mat in {m for o in obs for m in o.data.materials if m}:
        mat.use_backface_culling = False
        textured = any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes)

        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Metallic"].default_value = 0
                n.inputs["Roughness"].default_value = 0.85

                for name in ("Metallic", "Roughness", "Normal", "Alpha"):
                    for link in list(n.inputs[name].links):
                        mat.node_tree.links.remove(link)

                n.inputs["Alpha"].default_value = 1

        if not textured and obs[0].data.color_attributes:
            mat["vc"] = obs[0].data.color_attributes[0].name
            paint(mat, float(max(dims)))

    os.makedirs(out, exist_ok=True)
    dump(obs, os.path.join(out, "truth.npz"))
    sc, cam = scene(dims, samples)
    meta = {"dims": [float(d) for d in dims], "source": src, "input": {}, "unseen": {}}

    for name, (az, el) in {**SIX, **OBLIQUE}.items():
        meta["input"][name] = shoot(sc, cam, dims, az, el, 1024, os.path.join(out, "views10", name + ".png"))

    for az, el in UNSEEN:
        name = f"az{az}_el{el}"
        meta["unseen"][name] = shoot(sc, cam, dims, az, el, 768, os.path.join(out, "unseen", name + ".png"))

    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)


main()
