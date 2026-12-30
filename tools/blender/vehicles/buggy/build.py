import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Matrix, Vector

import designs
import kit
import shade

OUT = os.environ["OUT"]
WHICH = os.environ["BUGGY"]
STAGE = os.environ.get("STAGE", "preview")
SIZE = int(os.environ.get("SIZE", "2048"))
WHEEL = int(os.environ.get("WHEEL", "1024"))
SAMPLES = int(os.environ.get("SAMPLES", "24"))
os.makedirs(OUT, exist_ok=True)
kit.reset()
d, body, made, front, rear = designs.DESIGNS[WHICH]()
sc = bpy.context.scene
sc.render.engine = "CYCLES"
import importlib.util

try:
    where = importlib.util.spec_from_file_location("cyclesgpu", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gpu.py"))
    card = importlib.util.module_from_spec(where)
    where.loader.exec_module(card)
    print("GPU", False if os.environ.get("CPU") else card.enable())
except Exception as e:
    print("CPU", e)

for ob in [body, front, rear, *made.values()]:
    if ob is None:
        continue

    m = ob.modifiers.new("w", "WEIGHTED_NORMAL")
    m.keep_sharp = True
    kit.select([ob])
    bpy.ops.object.modifier_apply(modifier="w")

counts = {ob.name: kit.tris(ob) for ob in [body, front, rear, *made.values()] if ob is not None}
print("TRIS", counts)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def frame(a, b, up=(0, 1, 0), rest=None):
    a, b = Vector(a), Vector(b)
    z = (b - a).normalized()
    u = Vector(up)
    x = u.cross(z).normalized()
    y = z.cross(x)
    s = (b - a).length / rest if rest else 1

    return a, x, y, z * s


def matrix(f):
    p, x, y, z = f
    m = Matrix.Identity(4)
    gx, gy, gz, gp = kit.G(x), kit.G(y), kit.G(z), kit.G(p)

    for r in range(3):
        m[r][0], m[r][2], m[r][1], m[r][3] = gx[r], gy[r], -gz[r], gp[r]

    return m


def spun(m, side):
    return m if side > 0 else m @ Matrix.Rotation(math.pi, 4, "Z")


def placed():
    out = []

    def put(name, m):
        if name in made:
            out.append((made[name], m))

    for ai, a in enumerate(d["axles"]):
        tag = "FR"[ai]

        for sg in (1, -1):
            side = lambda p: (p[0] * sg, p[1], p[2])
            hub = side(a["hub"])
            wheel = front if a["wheel"] == "F" or rear is None else rear
            base = Matrix.Translation(kit.G(hub))
            out.append((wheel, spun(base, sg)))
            name = "hubR" if a["wheel"] == "R" and "hubR" in made else "hubF"

            if name in made:
                out.append((made[name], spun(base, sg)))

            ends = []

            for l in a["links"]:
                p = side(l["a"])
                q = designs.add(hub, side(l["b"]))
                put(l["mesh"], matrix(frame(p, q)))
                ends.append((Vector(p), Vector(q)))

            s = a["shock"]
            top = Vector(side(s["top"]))

            if "link" in s:
                p, q = ends[s["link"]]
                foot = p.lerp(q, s["at"]) + Vector((0, s["lift"], 0))
            else:
                foot = Vector(designs.add(hub, side(s["hub"])))

            t = tag if "shock" + tag in made else "F"
            fwd = (0, 0, 1)
            put("shock" + t, matrix(frame(top, foot, fwd)))
            put("rod" + t, matrix(frame(foot, top, fwd)))
            way = (foot - top).normalized()
            put("spring" + t, matrix(frame(top + way * s["seat"][0], foot - way * s["seat"][1], fwd)))

        if a.get("beam"):
            c = (0, a["hub"][1], a["hub"][2])
            put("beam", matrix(frame(c, designs.add(c, (0, 0, 1 if ai == 0 else -1)))))
            pin = a["pinion"]
            put("prop", matrix(frame(a["prop"], (pin[0] * (1 if ai == 0 else 0) + (-0.16 if ai else 0), c[1] + pin[1], c[2] + pin[2]))))

            if a["steer"]:
                put("tie", matrix(frame((0.70, c[1] + 0.02, c[2] + 0.17), (-0.70, c[1] + 0.02, c[2] + 0.17))))

    c, s = math.cos(d["wheel_tilt"]), math.sin(d["wheel_tilt"])
    at = d["wheel_at"]
    put("hand", matrix((Vector(at), Vector((-1, 0, 0)), Vector((0, c, s)), Vector((0, s, -c)))))

    for p in d.get("whips", []):
        put("whip", matrix(frame(p, designs.add(p, (0, 1, -0.12)), (0, 0, 1))))

    if "spare" in d:
        sp = d["spare"]
        ax = Vector(sp["axis"]).normalized()
        y = Vector((1, 0, 0))
        out.append((front, matrix((Vector(sp["at"]), ax, y, ax.cross(y)))))

    return out


image = bpy.data.images.new("main", SIZE, SIZE, float_buffer=True, is_data=True)
tyre = bpy.data.images.new("tyre", WHEEL, WHEEL, float_buffer=True, is_data=True)
spec = {k: dict(v) for k, v in shade.SPEC.items()}

for k, v in designs.COL.items():
    if k in spec:
        spec[k]["color"] = v

        if k == "frame" and sum(v) > 1:
            spec[k]["wearc"] = (0.3, 0.29, 0.28)

if WHICH == "combat":
    spec["paint"].update(rough=0.62, dust=0.42, caked=1.0, soil=((0.050, 0.030, 0.017), (0.125, 0.080, 0.045)), wear=0.75, wearc=(0.30, 0.29, 0.27), camo=((0.20, 0.13, 0.07), (0.17, 0.18, 0.10)))
    spec["frame"].update(rough=0.55)

nodes = {}

for name in list(kit.MATS):
    if name in spec:
        nodes[name] = shade.build(name, spec[name], tyre if spec[name].get("wheel") else image, 1.0, {"dune": 0.30, "crawler": 0.75, "combat": 0.34}[WHICH])
    else:
        print("NO SPEC", name)

shade.route(nodes, "beauty", image)


def render(prefix, views, samples=48, res=(1280, 720)):
    keep = [(ob, ob.matrix_world.copy()) for ob in {id(o): o for o, _ in placed()}.values()]
    copies = []

    for ob, m in placed():
        c = bpy.data.objects.new("c", ob.data)
        sc.collection.objects.link(c)
        c.matrix_world = m
        copies.append(c)

    for ob, _ in keep:
        ob.hide_render = True

    if not sc.world:
        sc.world = bpy.data.worlds.new("w")

    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = nt.nodes.get("Background")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sun_elevation, sky.sun_rotation = 0.75, 2.4

    try:
        sky.sky_type = "MULTIPLE_SCATTERING"
    except TypeError:
        pass

    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.12
    bpy.ops.mesh.primitive_plane_add(size=40)
    plane = bpy.context.object
    g = bpy.data.materials.new("ground")
    g.use_nodes = True
    g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.36, 0.28, 0.19, 1)
    g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1
    plane.data.materials.append(g)
    plane.is_shadow_catcher = STAGE == "thumb"
    sc.render.film_transparent = STAGE == "thumb"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.exposure = -0.7

    for name, eye, look, lens in views:
        cam.data.lens = lens
        cam.location = kit.G(eye)
        cam.rotation_euler = (kit.G(look) - kit.G(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"{prefix}_{name}.png")
        bpy.ops.render.render(write_still=True)

    for c in copies:
        bpy.data.objects.remove(c)

    bpy.data.objects.remove(plane)

    for ob, _ in keep:
        ob.hide_render = False


h = d["height"] * 0.45
VIEWS = [
    ("front", (3.6, 1.9, 4.6), (0, h, 0.1), 50),
    ("side", (6.4, 1.3, 0.0), (0, h, 0), 50),
    ("rear", (-3.4, 2.1, -4.6), (0, h, -0.1), 50),
    ("detail", (2.3, 1.0, 2.7), (0.4, 0.6, 1.0), 50),
]
json.dump(d, open(os.path.join(OUT, "rig.json"), "w"), indent=1)

if STAGE == "preview":
    render("p", VIEWS[: int(os.environ.get("VIEWS", "4"))], samples=int(os.environ.get("SAMPLES", "24")))
    sys.exit()

if STAGE == "thumb":
    k = 1 if WHICH != "crawler" else 1.08
    render("thumb", [("", (4.6 * k, 2.1 * k, 6.0 * k), (0, h * 0.98, -0.05), 62)], samples=SAMPLES, res=(640, 360))
    sys.exit()

links = list(made.values())
kit.pack([body] + links, margin=0.0012)
wheels = [front] + ([rear] if rear else [])
kit.pack(wheels, margin=0.002)

for i, ob in enumerate(links + wheels):
    ob.location = kit.G((8 + (i % 6) * 3, 1.0, (i // 6) * 3))

bpy.context.view_layer.update()
bake = sc.render.bake
bake.margin = 6
sc.cycles.use_denoising = False
sets = [([body] + links, image, "body.m1", "main"), (wheels, tyre, "body.m2", "tyre")]


def pixels(img):
    n = img.size[0]
    a = np.empty(n * n * 4, np.float32)
    img.pixels.foreach_get(a)

    return a.reshape(n, n, 4)[::-1]


def srgb(x):
    x = np.clip(x, 0, 1)

    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def png(a, path):
    im = bpy.data.images.new("o", a.shape[1], a.shape[0], alpha=False, is_data=True)
    im.pixels.foreach_set(np.concatenate([a[::-1], np.ones_like(a[:, :, :1])], 2).astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()


shots = {}

for obs, img, tag, _ in sets:
    kit.select(obs)

    for kind, n in (("color", SAMPLES), ("pack", SAMPLES), ("normal", max(8, SAMPLES // 2))):
        shade.route(nodes, kind, img)
        sc.cycles.samples = n

        if kind == "normal":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", use_clear=True, margin=6)
        else:
            bpy.ops.object.bake(type="EMIT", use_clear=True, margin=6)

        a = pixels(img)[:, :, :3].copy()

        if kind == "color":
            a = srgb(a)

        shots[(tag, kind)] = a
        png(a, os.path.join(OUT, f"{tag}.{kind}.png"))
        print("baked", tag, kind)

still = {}

for ob in [body, *links, *wheels]:
    ob.location = (0, 0, 0)

bpy.context.view_layer.update()


def which(ob):
    return 1 if ob in wheels else 0


groups = {}

for ob in [body, *links, *wheels]:
    groups[ob.name] = [(which(ob), kit.arrays(ob))]

spare = [(front, m) for ob, m in placed()[-1:] if "spare" in d]

if spare:
    groups["body"].append((1, kit.arrays(front, spare[0][1])))

rest = [(which(ob), kit.arrays(ob, m)) for ob, m in placed()[: -1 if spare else None] if ob not in wheels and ob is not made["hand"]]
arr = {}

for name, gs in groups.items():
    for i, (m, (p, n, t)) in enumerate(gs):
        arr[f"{name}|{i}|{m}"] = np.concatenate([p, n, t], 1)

for i, (m, (p, n, t)) in enumerate(rest):
    arr[f"rest|{i}|{m}"] = np.concatenate([p, n, t], 1)

np.savez_compressed(os.path.join(OUT, "mesh.npz"), **arr)
print("DONE", WHICH)
