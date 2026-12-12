import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import studioenv

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CARS = os.path.join(ROOT, "src", "client", "assets", "cars")

AXLES = {
    "trevita": ((-0.833, 0.335, 1.257), (-0.816, 0.357, -1.392)),
    "veneno": ((-0.863, 0.334, 1.246), (-0.879, 0.360, -1.452)),
    "w1": ((-0.833, 0.351, 1.251), (-0.833, 0.351, -1.519)),
    "venomf5": ((-0.787, 0.337, 1.311), (-0.821, 0.358, -1.526)),
}

GAME_TO_BL = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def game_to_bl(p):
    return Vector((p[0], -p[2], p[1]))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)

    return [o for o in bpy.data.objects if o not in before]


def load_image(path, colour):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"

    return img


def game_material(mat, base, mask_path, normal_path, coat):
    nt = mat.node_tree
    nodes = nt.nodes
    links = nt.links
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")

    for link in list(bsdf.inputs["Base Color"].links):
        links.remove(link)

    tex = nodes.new("ShaderNodeTexImage")
    tex.image = base
    tex.interpolation = "Cubic"
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])

    mask = nodes.new("ShaderNodeTexImage")
    mask.image = load_image(mask_path, False)
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(mask.outputs["Color"], sep.inputs["Color"])

    rough = nodes.new("ShaderNodeMath")
    rough.operation = "MAXIMUM"
    rough.inputs[1].default_value = 0.05
    links.new(sep.outputs["Red"], rough.inputs[0])
    links.new(rough.outputs[0], bsdf.inputs["Roughness"])
    links.new(sep.outputs["Green"], bsdf.inputs["Metallic"])

    nrm = nodes.new("ShaderNodeTexImage")
    nrm.image = load_image(normal_path, False)
    nsep = nodes.new("ShaderNodeSeparateXYZ")
    links.new(nrm.outputs["Color"], nsep.inputs["Vector"])
    comb = nodes.new("ShaderNodeCombineXYZ")
    links.new(nsep.outputs["X"], comb.inputs["X"])
    flip = nodes.new("ShaderNodeMath")
    flip.operation = "SUBTRACT"
    flip.inputs[0].default_value = 1.0
    links.new(nsep.outputs["Z"], flip.inputs[1])
    links.new(flip.outputs[0], comb.inputs["Y"])
    links.new(nsep.outputs["Y"], comb.inputs["Z"])
    nmap = nodes.new("ShaderNodeNormalMap")
    nmap.space = "OBJECT"
    links.new(comb.outputs["Vector"], nmap.inputs["Color"])
    links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if coat:
        coat_w = nodes.new("ShaderNodeMath")
        coat_w.operation = "MULTIPLY"
        coat_w.inputs[1].default_value = coat
        low = nodes.new("ShaderNodeMath")
        low.operation = "LESS_THAN"
        low.inputs[1].default_value = 0.3
        links.new(sep.outputs["Red"], low.inputs[0])
        links.new(low.outputs[0], coat_w.inputs[0])
        links.new(coat_w.outputs[0], bsdf.inputs["Coat Weight"])
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    bsdf.inputs["Specular IOR Level"].default_value = 0.5


def load_game_car(car, coat=0.0):
    folder = os.path.join(CARS, car)
    parts = []
    body = import_glb(os.path.join(folder, "body.glb"))
    parts.append(("body", body))
    axles = AXLES.get(car)

    if axles:
        for axle, base in enumerate(axles):
            name = "wheelR" if axle == 1 and os.path.exists(os.path.join(folder, "wheelR.glb")) else "wheel"

            for side in (1, -1):
                obs = import_glb(os.path.join(folder, f"{name}.glb"))
                rot = Matrix.Rotation(math.pi, 4, "Z") if side < 0 else Matrix.Identity(4)
                at = game_to_bl((base[0] * side, base[1], base[2]))

                for o in obs:
                    if o.parent is None:
                        o.matrix_world = Matrix.Translation(at) @ rot @ o.matrix_world

                parts.append((name, obs))

    done = set()

    for part, obs in parts:
        for o in obs:
            if o.type != "MESH":
                continue

            for mat in o.data.materials:
                if mat is None or mat.name in done:
                    continue

                done.add(mat.name)
                img = next((n.image for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image), None)

                if img is None:
                    continue

                img.colorspace_settings.name = "sRGB"
                game_material(mat, img, os.path.join(folder, f"{part}.mat.png"), os.path.join(folder, f"{part}.nrm.png"), coat)

    return [o for _, obs in parts for o in obs if o.type == "MESH"]


def load_car(car, model="game", src=None, coat=0.0):
    game = load_game_car(car, coat)

    if model != "source":
        return game

    match = world_bbox(game)

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

    return load_source_car(os.path.expanduser(src), match, SOURCE_YAW.get(car, 0.0))


def world_bbox(obs):
    dg = bpy.context.evaluated_depsgraph_get()
    lo = np.full(3, 1e9)
    hi = np.full(3, -1e9)

    for o in obs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        m = np.array(o.matrix_world)
        w = co @ m[:3, :3].T + m[:3, 3]

        if len(w):
            lo = np.minimum(lo, w.min(0))
            hi = np.maximum(hi, w.max(0))

        ev.to_mesh_clear()

    return lo, hi


SOURCE_YAW = {"w1": 180.0}


def load_source_car(path, match, yaw=0.0):
    obs = import_glb(path)
    beams = [o for o in obs if o.type == "MESH" and ("glass_light" in o.name.lower() or "glow" in o.name.lower())]

    for o in beams:
        o.hide_render = True

    meshes = [o for o in obs if o.type == "MESH" and o not in beams]
    root = bpy.data.objects.new("source_root", None)
    bpy.context.scene.collection.objects.link(root)

    for o in obs:
        if o.parent is None:
            o.parent = root

    spin = Matrix.Rotation(math.radians(yaw), 4, "Z")
    root.matrix_world = spin
    bpy.context.view_layer.update()
    lo, hi = world_bbox(meshes)
    mlo, mhi = match
    s = (mhi[1] - mlo[1]) / (hi[1] - lo[1])
    centre = (lo + hi) / 2
    mcentre = (mlo + mhi) / 2
    t = Vector((mcentre[0], mcentre[1], mlo[2])) - Vector((centre[0], centre[1], lo[2])) * s
    root.matrix_world = Matrix.Translation(t) @ Matrix.Scale(s, 4) @ spin
    bpy.context.view_layer.update()

    return meshes


def setup_world(params, res=512):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("studio") if scene.world is None else scene.world
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    W, H = res * 2, res
    img = bpy.data.images.get("studio_env") or bpy.data.images.new("studio_env", W, H, float_buffer=True, alpha=False)

    if img.size[0] != W:
        img.scale(W, H)

    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    phi = (u - 0.5) * 2 * np.pi
    theta = (v - 0.5) * np.pi
    phi, theta = np.meshgrid(phi, theta)
    bx = np.cos(theta) * np.cos(phi)
    by = -np.cos(theta) * np.sin(phi)
    bz = np.sin(theta)
    rgb = studioenv.radiance(params, bx, bz, -by)
    pix = np.concatenate([rgb, np.ones(rgb.shape[:2] + (1,))], axis=2).astype(np.float32)
    img.pixels.foreach_set(pix.ravel())
    img.update()

    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = img
    env.interpolation = "Linear"
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    plain = nt.nodes.new("ShaderNodeBackground")
    plain.inputs["Color"].default_value = (0.7, 0.7, 0.7, 1)
    path = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(bg.outputs["Background"], mix.inputs[1])
    nt.links.new(plain.outputs["Background"], mix.inputs[2])
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(mix.outputs[0], out.inputs["Surface"])

    floor = bpy.data.objects.get("floor")

    if floor is None:
        me = bpy.data.meshes.new("floor")
        me.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
        floor = bpy.data.objects.new("floor", me)
        bpy.context.scene.collection.objects.link(floor)
        mat = bpy.data.materials.new("floor")
        floor.data.materials.append(mat)
        floor.visible_camera = False

    mat = floor.data.materials[0]
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    a = float(params.get("floor", 0.5))
    bsdf.inputs["Base Color"].default_value = (a, a, a, 1)
    bsdf.inputs["Roughness"].default_value = 1.0
    floor.hide_render = a <= 0.0

    return img


def setup_camera(eye, target, fovy, width, height):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("cam")

    if cam is None:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        scene.collection.objects.link(cam)

    scene.camera = cam
    e = game_to_bl(eye)
    t = game_to_bl(target)
    d = (t - e).normalized()
    cam.matrix_world = Matrix.Translation(e) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle_y = math.radians(fovy)
    cam.data.clip_start = 0.05
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100


def setup_render(samples=24, exposure=0.0):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.use_adaptive_sampling = False
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = exposure
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = int(os.environ.get("CARLAB_THREADS", "8"))


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


CAMERAS = {
    "rear": {"eye": (0.0, 1.35, -6.4), "target": (0.0, 0.62, 0.0), "fovy": 22.0},
    "f34": {"eye": (-4.6, 1.6, 4.6), "target": (0.0, 0.55, 0.0), "fovy": 30.0},
    "side": {"eye": (-6.6, 0.9, 0.0), "target": (0.0, 0.55, 0.0), "fovy": 30.0},
}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {}

    for a in argv:
        k, _, v = a.partition("=")
        out[k.lstrip("-")] = v

    return out


def main():
    a = args()
    reset()
    car = a.get("car", "trevita")
    model = a.get("model", "game")
    load_car(car, model, a.get("src"), float(a.get("coat", "0")))

    params = json.load(open(a["env"])) if "env" in a else studioenv.DEFAULT
    setup_world(params)
    setup_render(int(a.get("samples", "24")), float(params.get("exposure", 0.0)))
    w, h = int(a.get("w", "800")), int(a.get("h", "560"))
    cams = json.load(open(a["cams"])) if "cams" in a else CAMERAS

    for name in a.get("views", "rear").split(","):
        c = cams[name]
        setup_camera(c["eye"], c["target"], c["fovy"], w, h)
        render(os.path.join(a.get("out", "/tmp"), f"{model}_{car}_{name}.png"))


if __name__ == "__main__":
    main()
