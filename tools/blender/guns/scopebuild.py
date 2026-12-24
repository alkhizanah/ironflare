import os
import sys

import bpy
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import opticpack as op

SIZE = 1024
GAP = 5
AXES = {
    "z": np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], float),
    "y": np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float),
    "x": np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float),
    "-x": np.array([[0, 1, 0], [0, 0, -1], [-1, 0, 0]], float),
}


class Build:
    def __init__(self, eye, phone):
        self.eye = eye
        self.phone = phone
        self.islands = []
        self.pieces = []

    def island(self, kind, width, height, **extra):
        self.islands.append(dict(kind=kind, w=width, h=height, **extra))

        return len(self.islands) - 1

    def add(self, island, pos, nrm, uv, tri, skip=False):
        if not skip:
            self.pieces.append({"island": island, "pos": np.array(pos, float), "nrm": op.unit(np.array(nrm, float)), "uv": np.array(uv, float), "tri": np.array(tri)})

    def lathe(self, axis, centre, runs, sides, start=-np.pi / 2, arc=2 * np.pi, skip=False):
        frame = AXES[axis]
        centre = np.array(centre, float)

        for kind, points, *rest in runs:
            extra = rest[0] if rest else {}
            pts = np.array(points, float)
            step = np.diff(pts, axis=0)
            length = np.linalg.norm(step, axis=1)

            if kind == "cap":
                radius = pts[0, 1]
                index = self.island(kind, 2 * radius, 2 * radius, **extra)
                a = start + 2 * np.pi * np.arange(sides) / sides
                flat = np.vstack([[[0, 0]], np.column_stack([np.cos(a), np.sin(a)])])
                local = np.column_stack([flat * radius, np.full(len(flat), pts[0, 0])])
                self.add(index, local @ frame + centre, np.tile(frame[2], (len(flat), 1)), 0.5 + flat * [0.5, -0.5], [[0, 1 + k, 1 + (k + 1) % sides] for k in range(sides)], skip)
                continue

            ribs = extra.get("ribs", 0) if not self.phone else 0
            n = 2 * ribs if ribs else sides
            along = np.concatenate([[0], np.cumsum(length)])
            index = self.island(kind, arc * pts[:, 1].max(), along[-1], turn=arc, **extra)
            seg = np.column_stack([-step[:, 1], step[:, 0]]) / length[:, None]
            nz = np.vstack([seg[:1], (seg[1:] + seg[:-1]) / 2, seg[-1:]])
            a = start + arc * np.arange(n + 1) / n
            lift = np.where(np.arange(n + 1) % 2, 0.55, 0.0) if ribs else np.zeros(n + 1)
            pos, nrm, uv, tri = [], [], [], []

            for j, (z, r) in enumerate(pts):
                for i, t in enumerate(a):
                    c, s = np.cos(t), np.sin(t)
                    pos.append([(r + lift[i]) * c, (r + lift[i]) * s, z])
                    nrm.append([nz[j, 1] * c, nz[j, 1] * s, nz[j, 0]])
                    uv.append([i / n, along[j] / along[-1]])

            w = n + 1

            for j in range(len(pts) - 1):
                for i in range(n):
                    p, q, u, v = j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i
                    tri += [[p, q, u], [p, u, v]]

            if ribs:
                for j, way in ((0, -1), (len(pts) - 1, 1)):
                    for i in range(0, n, 2):
                        at = len(pos)
                        pos += [pos[j * w + i + k] for k in range(3)]
                        nrm += [[0, 0, way]] * 3
                        uv += [[i / n, 0.5]] * 3
                        tri.append([at, at + 1, at + 2] if way > 0 else [at, at + 2, at + 1])

            self.add(index, np.array(pos) @ frame + centre, np.array(nrm) @ frame, uv, tri, skip)

    def prism(self, outline, z0, z1, kinds, cap="mount", bevel=0, skip=False, back=True, front=True):
        pts = np.array(outline, float)
        n = len(pts)

        for k in range(n):
            kind = kinds if isinstance(kinds, str) else kinds.get(k, "mount")

            if kind == "none":
                continue

            a, b = pts[k], pts[(k + 1) % n]
            d = b - a
            normal = [d[1], -d[0], 0]
            index = self.island(kind, abs(z1 - z0), np.linalg.norm(d))
            self.add(index, [[*a, z0], [*b, z0], [*b, z1], [*a, z1]], [normal] * 4, [[0, 0], [0, 1], [1, 1], [1, 0]], [[0, 1, 2], [0, 2, 3]], skip)

        lo, hi = pts.min(0), pts.max(0)
        flat = (pts - lo) / (hi - lo)

        for z, facing, on in ((z0, -1, back), (z1, 1, front)):
            if not on:
                continue

            index = self.island(cap, *(hi - lo))
            fan = [[0, k, k + 1] if facing > 0 else [0, k + 1, k] for k in range(1, n - 1)]
            self.add(index, np.column_stack([pts, np.full(n, z)]), [[0, 0, facing]] * n, np.column_stack([flat[:, 0], 1 - flat[:, 1]]), fan, skip)

    def pack(self):
        scale = SIZE / np.sqrt(sum(i["w"] * i["h"] for i in self.islands))

        while not self.shelve(scale):
            scale *= 0.99

        self.scale = scale

    def shelve(self, scale):
        order = sorted(self.islands, key=lambda i: -min(i["w"], i["h"]) if i["kind"] != "cap" else -i["h"])
        x, y, tall = GAP, GAP, 0

        for i in order:
            i["turned"] = i["h"] > i["w"]
            w, h = max(4, round(max(i["w"], i["h"]) * scale)), max(4, round(min(i["w"], i["h"]) * scale))

            if w > SIZE - 2 * GAP:
                w = SIZE - 2 * GAP

            if x + w + GAP > SIZE:
                x, y, tall = GAP, y + tall + GAP, 0

            if y + h + GAP > SIZE:
                return False

            i["rect"] = (x, y, w, h)
            x += w + GAP
            tall = max(tall, h)

        return True

    def body(self):
        parts = []

        for p in self.pieces:
            i = self.islands[p["island"]]
            x, y, w, h = i["rect"]
            uv = p["uv"][:, ::-1] if i["turned"] else p["uv"]
            parts.append({"pos": p["pos"] * 0.001, "nrm": p["nrm"], "uv": (uv * [w, h] + [x, y]) / SIZE, "tri": p["tri"]})

        return op.join(parts)


def noise(rng, shape, cell):
    h, w = shape
    gh, gw = int(h / cell[1]) + 3, int(w / cell[0]) + 3
    g = rng.random((gh, gw))
    y, x = np.mgrid[0:h, 0:w]
    y, x = y / cell[1], x / cell[0]
    iy, ix = y.astype(int), x.astype(int)
    fy, fx = y - iy, x - ix
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)

    return (g[iy, ix] * (1 - fx) + g[iy, ix + 1] * fx) * (1 - fy) + (g[iy + 1, ix] * (1 - fx) + g[iy + 1, ix + 1] * fx) * fy


def fbm(rng, shape, cell, octaves=4):
    total, weight = np.zeros(shape), 0

    for k in range(octaves):
        size = (max(cell[0] / 2**k, 1), max(cell[1] / 2**k, 1))
        total += noise(rng, shape, size) * 0.5**k
        weight += 0.5**k

    return total / weight


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)

    return t * t * (3 - 2 * t)


BASE = {
    "tube": (0.036, 0.40, 0.55),
    "knurl": (0.030, 0.52, 0.45),
    "dial": (0.033, 0.42, 0.50),
    "cap": (0.036, 0.40, 0.55),
    "mount": (0.052, 0.50, 0.60),
    "pocket": (0.052, 0.50, 0.60),
    "bolted": (0.052, 0.50, 0.60),
    "screw": (0.110, 0.36, 0.90),
    "rubber": (0.017, 0.72, 0.0),
    "inner": (0.008, 0.82, 0.0),
    "band": (0.150, 0.34, 0.80),
}


def paint(build, ao):
    color = np.zeros((SIZE, SIZE, 3)) + 0.036
    rough = np.full((SIZE, SIZE), 0.5)
    metal = np.full((SIZE, SIZE), 0.5)
    normal = np.zeros((SIZE, SIZE, 3)) + [0, 0, 1]

    for number, i in enumerate(build.islands):
        rng = np.random.default_rng(100 + number)
        x0, y0, w, h = i["rect"]
        pad = GAP - 2
        gw, gh = (h, w) if i["turned"] else (w, h)
        pw, ph = i["w"] / gw, i["h"] / gh
        y, x = np.mgrid[-pad : gh + pad, -pad : gw + pad] + 0.5
        u, v = x / gw, y / gh
        a, s = u * i["w"], v * i["h"]
        shape = u.shape
        px = 1 / pw
        kind = i["kind"]
        base, gloss, met = BASE[kind]
        height = np.zeros(shape)
        tone = np.ones(shape)
        white = np.zeros(shape)
        red = np.zeros(shape)
        shine = np.zeros(shape)
        edge = np.minimum(np.minimum(a, i["w"] - a) if "turn" not in i else np.full(shape, 99.0), np.minimum(s, i["h"] - s))

        if kind == "cap":
            r = np.hypot(u - 0.5, v - 0.5) * i["w"]
            edge = i["w"] / 2 - r
            height += 0.012 * np.sin(r * 9)
            tone += 0.05 * np.sin(r * 9)

            if i.get("slot"):
                inside = np.maximum(np.abs(a - i["w"] / 2) - i["w"] * 0.32, np.abs(s - i["h"] / 2) - 0.75)
                height -= 0.9 * smooth(0.18, -0.18, inside)
                tone *= 1 - 0.55 * smooth(0.1, -0.2, inside)
                ring = np.abs(r - i["w"] * 0.40)
                height -= 0.25 * smooth(0.35, 0.1, ring)
                tone *= 1 - 0.35 * smooth(0.35, 0.1, ring)

            if i.get("hex"):
                t = np.arctan2(v - 0.5, u - 0.5)
                hexed = r * np.cos((t + np.pi / 6) % (np.pi / 3) - np.pi / 6)
                hole = smooth(0.12, -0.12, hexed - i["w"] * 0.25)
                height -= 1.0 * hole
                tone *= 1 - 0.8 * hole

        if kind == "knurl":
            wave = 0.5 - 0.5 * np.cos(2 * np.pi * u * i["ribs"])
            wave = smooth(0.12, 0.75, wave)
            stop = smooth(0.0, 0.8, np.minimum(s, i["h"] - s))
            height += 0.55 * wave * stop
            tone *= 0.55 + 0.6 * wave * stop
            shine += 0.35 * wave * stop

        if kind == "dial":
            ticks = i["ticks"]
            t = u * ticks
            near = np.abs(t - np.round(t)) * i["w"] / ticks
            major = np.round(t) % 5 == 0
            reach = np.where(major, 0.78, 0.45) * i["h"]
            from_edge = i["h"] - s if i.get("flip") else s
            mark = smooth(0.38, 0.2, near) * smooth(0.1, -0.1, from_edge - reach) * smooth(0.25, 0.5, from_edge)
            white = np.maximum(white, mark)
            height -= 0.12 * mark

        if i.get("index"):
            for at in i["index"]:
                d = np.hypot((u - at[0]) * i["w"], s - at[1])
                spot = smooth(0.95, 0.7, d)
                red = np.maximum(red, spot)
                height -= 0.15 * spot

        for at in i.get("grooves", ()):
            d = np.abs(s - at)
            height -= 0.35 * smooth(0.6, 0.18, d)
            tone *= 1 - 0.55 * smooth(0.6, 0.18, d)

        if i.get("flats"):
            for at in i["flats"]:
                d = np.maximum(np.abs(u - at[0]) * i["w"] - at[2], np.abs(s - at[1]) - at[3])
                height -= 0.3 * smooth(0.2, -0.2, d)
                tone *= 1 - 0.12 * smooth(0.2, -0.2, d)

        if kind == "inner":
            height += 0.12 * np.sin(s * 2 * np.pi / 0.8)
            tone += 0.25 * np.sin(s * 2 * np.pi / 0.8)

        if kind == "pocket":
            count = max(1, round(i["w"] / 26))
            t = (u * count) % 1
            d = np.hypot(np.maximum(np.abs(t - 0.5) * i["w"] / count - (i["w"] / count * 0.36 - 1.2), 0), np.maximum(np.abs(s - i["h"] / 2) - (i["h"] * 0.30 - 1.2), 0)) - 1.2
            sink = smooth(0.25, -0.35, d)
            height -= 0.9 * sink
            tone *= 1 - 0.42 * sink

        if kind == "bolted":
            for k in (0.25, 0.75):
                r = np.hypot(a - i["w"] * k, s - i["h"] / 2)
                size = min(i["h"] * 0.42, 2.6)
                rim = smooth(0.25, 0.0, np.abs(r - size))
                head = smooth(0.1, -0.1, r - size + 0.2)
                t = np.arctan2(s - i["h"] / 2, a - i["w"] * k)
                hexed = r * np.cos((t + np.pi / 6) % (np.pi / 3) - np.pi / 6)
                hole = smooth(0.12, -0.12, hexed - size * 0.5)
                height += 0.3 * head - 0.4 * rim - 0.9 * hole
                tone = tone * (1 - 0.6 * rim) * (1 + 0.8 * head) * (1 - 0.8 * hole)
                shine += 0.5 * head * (1 - hole)

        fine = fbm(rng, shape, (2 * px * 0.5, 2 * px * 0.5), 2)
        cloud = fbm(rng, shape, (9 * px, 9 * px), 4)
        streak = fbm(rng, shape, (14 * px, 0.5 * px), 3)
        scratch = smooth(0.80, 0.92, fbm(rng, shape, (7 * px, 0.35 * px), 2)) * smooth(0.5, 0.7, noise(rng, shape, (8 * px, 5 * px)))
        dust = 0.45 * smooth(0.35, 0.85, fbm(rng, shape, (22 * px, 22 * px), 5))
        round_off = np.clip(0.55 - np.clip(edge, 0, None), 0, None)
        height -= round_off**2 * 1.3
        chip = fbm(rng, shape, (3.2 * px, 3.2 * px), 2)
        patch = smooth(0.42, 0.62, noise(rng, shape, (11 * px, 11 * px)))
        wear = smooth(0.40, 0.86, chip + 0.42 * smooth(0.6, 0.0, edge) - 0.22 + 0.10 * patch) * smooth(0.8, 0.1, edge) * (0.30 + 0.70 * patch)

        if kind in ("inner", "rubber"):
            wear *= 0
            scratch = scratch * 0.2
        elif kind == "knurl":
            top = smooth(0.7, 1.0, 0.5 - 0.5 * np.cos(2 * np.pi * u * i["ribs"]))
            wear = np.maximum(wear * 0.7, top * smooth(0.52, 0.72, cloud) * 0.6)

        height += (fine - 0.5) * 0.03 - 0.03 * scratch
        value = base * tone * (0.82 + 0.36 * cloud) * (0.86 + 0.28 * streak) * (0.90 + 0.2 * fine)
        rgb = value[..., None] * np.array([0.97, 1.0, 1.06])
        rgb = rgb * (1 - 0.22 * dust[..., None]) + np.array([0.105, 0.092, 0.075]) * 0.22 * dust[..., None] * (0.15 if kind == "inner" else 1)
        bare = np.clip(0.85 * wear + 0.35 * scratch, 0, 1)[..., None]
        rgb = rgb * (1 - bare) + np.array([0.27, 0.27, 0.275]) * bare
        rgb = rgb * (1 - 0.88 * white[..., None]) + np.array([0.60, 0.60, 0.57]) * 0.88 * white[..., None]
        rgb = rgb * (1 - 0.9 * red[..., None]) + np.array([0.42, 0.035, 0.025]) * 0.9 * red[..., None]
        ro = gloss + 0.14 * (cloud - 0.5) + 0.12 * dust - 0.12 * shine - 0.10 * wear
        me = np.clip(met + 0.35 * bare[..., 0], 0, 1) * (1 - 0.9 * np.maximum(white, red)) * (1 - 0.4 * dust)
        dh_s, dh_a = np.gradient(height, ph, pw)
        n = np.stack([-dh_a, dh_s, np.ones(shape)], -1)

        if i["turned"]:
            rgb, ro, me = rgb.transpose(1, 0, 2), ro.T, me.T
            n = np.stack([dh_s * -1, dh_a, np.ones(shape)], -1).transpose(1, 0, 2)

        area = (slice(y0 - pad, y0 + h + pad), slice(x0 - pad, x0 + w + pad))
        color[area], rough[area], metal[area] = rgb, ro, me
        normal[area] = op.unit(n)

    shade = ao[..., None]
    color = color * (0.30 + 0.70 * shade)
    srgb = np.where(color <= 0.0031308, color * 12.92, 1.055 * np.clip(color, 1e-6, None) ** (1 / 2.4) - 0.055)
    mr = np.stack([np.clip(0.25 + 0.75 * ao, 0, 1), np.clip(rough + 0.12 * (1 - ao), 0.2, 0.95), np.clip(metal, 0, 1)], -1)

    def image(a):
        return Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255 + 0.5))

    return {"baseColor": image(srgb), "metallicRoughness": image(mr), "normal": image(normal * 0.5 + 0.5)}, float(rough.mean()), float(metal.mean())


def occlusion(body):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("scope")
    me.from_pydata((body["pos"] * 100).tolist(), [], body["tri"].tolist())
    layer = me.uv_layers.new(name="uv")
    corner = body["tri"].reshape(-1)
    layer.uv.foreach_set("vector", np.column_stack([body["uv"][corner, 0], 1 - body["uv"][corner, 1]]).astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(body["nrm"].tolist())
    ob = bpy.data.objects.new("scope", me)
    scene = bpy.context.scene
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("scope")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = bpy.data.images.new("ao", SIZE, SIZE, float_buffer=True)
    mat.node_tree.nodes.active = node
    me.materials.append(mat)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.world = bpy.data.worlds.new("w")
    scene.world.light_settings.distance = 2.5
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.bake(type="AO", margin=GAP - 1)
    a = np.empty(SIZE * SIZE * 4, np.float32)
    node.image.pixels.foreach_get(a)

    return np.clip(a.reshape(SIZE, SIZE, 4)[::-1, :, 0], 0, 1)


def turret(b, axis, centre, base, radius, tall, sides, ribs, ticks, slot=True):
    collar, dial, grip = tall * 0.22, tall * 0.55, tall
    b.lathe(
        axis,
        centre,
        [
            ("tube", [(base, radius + 1.6), (base + collar - 0.8, radius + 1.6), (base + collar, radius + 0.8)], {"index": [(0.25, collar * 0.45), (0.75, collar * 0.45)]}),
            ("tube", [(base + collar, radius + 0.8), (base + collar, radius)]),
            ("dial", [(base + collar, radius), (base + dial, radius)], {"ticks": ticks}),
            ("knurl", [(base + dial, radius), (base + grip - 0.9, radius)], {"ribs": ribs}),
            ("tube", [(base + grip - 0.9, radius), (base + grip, radius - 0.9)]),
            ("cap", [(base + grip, radius - 0.9)], {"slot": slot}),
        ],
        sides,
    )


def ring(b, z0, z1, tube, sides):
    eye, out = b.eye, tube + 3.6
    b.lathe(
        "z",
        (0, eye, 0),
        [
            ("mount", [(z0, tube - 0.2), (z0, out - 0.7), (z0 + 0.7, out)]),
            ("mount", [(z0 + 0.7, out), (z1 - 0.7, out)], {"grooves": ((z1 - z0) * 0.5 - 0.7,)}),
            ("mount", [(z1 - 0.7, out), (z1, out - 0.7), (z1, tube - 0.2)]),
        ],
        sides,
    )

    for side in (1, -1):
        x0, x1 = side * (tube + 1.0), side * (tube + 8.2)
        box = [(x0, eye - 5.5), (x1, eye - 5.5), (x1, eye + 4.6), (x1 - side * 1.0, eye + 5.6), (x0, eye + 5.6)]

        if side < 0:
            box = box[::-1]

        top = 3 if side > 0 else 0
        inner = 4 if side > 0 else 4
        b.prism(box, z0 + 0.8, z1 - 0.8, {top: "bolted", inner: "none"})

        for k in (0.25, 0.75):
            z = z0 + 0.8 + (z1 - z0 - 1.6) * k
            b.lathe("y", (side * (tube + 4.4), eye, z), [("screw", [(5.4, 2.4), (7.0, 2.4), (7.5, 1.9)]), ("cap", [(7.5, 1.9)], {"hex": True})], 14, skip=b.phone)

    w = tube * 0.78
    b.prism([(-w - 3, 7.5), (w + 3, 7.5), (w, eye - tube * 0.55), (-w, eye - tube * 0.55)], z0 + 0.4, z1 - 0.4, {0: "none", 2: "none"})


def mount(b, z0, z1):
    b.prism([(-11, -1.5), (-8.5, -5), (8.5, -5), (11, -1.5), (11, 6.5), (9.5, 8), (-9.5, 8), (-11, 6.5)], z0, z1, {1: "none", 3: "pocket", 7: "pocket", 5: "mount"}, cap="bolted")
    b.prism([(11, -4.6), (14.4, -4.6), (14.4, 4.6), (13.2, 5.8), (11, 5.8)], z0 + 8, z1 - 8, {4: "none"})
    sides = 8 if b.phone else 20

    for z in (z0 + 20, z1 - 20):
        b.lathe("x", (0, 0.6, z), [("screw", [(14.2, 4.3), (17.6, 4.3), (18.4, 3.5)]), ("cap", [(18.4, 3.5)], {"slot": True})], sides)


def lpvo(phone):
    b = Build(36.0, phone)
    n, t = (28, 16) if phone else (64, 40)
    eye = (0, b.eye, 0)
    b.lathe("z", eye, [("inner", [(-79, 14.8), (-88.8, 16.0)]), ("rubber", [(-88.8, 16.0), (-90, 16.9), (-90, 18.3), (-88.9, 19.4)])], 36 if phone else 64)
    b.lathe(
        "z",
        eye,
        [
            ("knurl", [(-89, 19.2), (-79.5, 19.2)], {"ribs": 46}),
            ("tube", [(-79.5, 19.2), (-78.7, 18.4), (-62, 17.8)], {"grooves": (4.2, 14.5)}),
            ("tube", [(-62, 17.8), (-62, 18.9)]),
            ("dial", [(-62, 18.9), (-56.5, 18.9)], {"ticks": 40}),
            ("knurl", [(-56.5, 18.9), (-47, 18.9)], {"ribs": 40}),
            ("tube", [(-47, 18.9), (-46, 17.9), (-37, 13.6)]),
            ("tube", [(-37, 13.6), (62, 13.6)], {"grooves": (3.0, 95.0)}),
            ("tube", [(62, 13.6), (71, 16.6), (87.5, 16.6)], {"grooves": (12.0, 23.0)}),
            ("tube", [(87.5, 16.6), (89, 16.0), (89, 15.0)]),
            ("inner", [(89, 15.0), (79, 14.2)]),
        ],
        n,
    )
    b.lathe("z", eye, [("tube", [(-9, 13.4), (-7, 16.8)]), ("tube", [(-7, 16.8), (15, 16.8)], {"grooves": (2.0, 20.0)}), ("tube", [(15, 16.8), (17, 13.4)])], n if not phone else 18)
    turret(b, "y", (0, b.eye, 4), 14, 8.6, 15.5, t, 30, 40)
    turret(b, "x", (0, b.eye, 4), 14, 8.6, 13.5, t, 30, 40)
    turret(b, "-x", (0, b.eye, 4), 14, 8.0, 9.5, t, 26, 40)
    b.prism([(18.4, b.eye - 2.4), (28.0, b.eye - 1.5), (28.8, b.eye), (28.0, b.eye + 1.5), (18.4, b.eye + 2.4)], -55.5, -49, {4: "none"}, cap="tube")
    ring(b, -33, -17, 13.6, 18 if phone else 56)
    ring(b, 32, 48, 13.6, 18 if phone else 56)
    mount(b, -38, 52)
    sides = n
    lens = [op.disc(-0.0798, 0.0149, -1, (0, 0.036), sides), op.disc(0.0798, 0.0143, 1, (0, 0.036), sides)]

    return b, op.join(lens)


def sniper(phone):
    b = Build(38.4, phone)
    n, t = (28, 16) if phone else (64, 40)
    eye = (0, b.eye, 0)
    b.lathe("z", eye, [("inner", [(-113, 15.6), (-123.8, 17.2)]), ("rubber", [(-123.8, 17.2), (-125, 18.0), (-125, 19.8), (-123.7, 21.0)])], 36 if phone else 64)
    b.lathe(
        "z",
        eye,
        [
            ("knurl", [(-123.8, 20.8), (-111, 20.8)], {"ribs": 48}),
            ("tube", [(-111, 20.8), (-110, 20.0), (-90, 19.2)], {"grooves": (5.0, 17.5)}),
            ("dial", [(-90, 19.8), (-83, 19.8)], {"ticks": 40}),
            ("knurl", [(-83, 19.8), (-72, 19.8)], {"ribs": 42}),
            ("tube", [(-72, 19.8), (-71, 18.8), (-58, 15.0)]),
            ("tube", [(-58, 15.0), (52, 15.0)], {"grooves": (4.0, 106.0)}),
            ("tube", [(52, 15.0), (60, 16.6), (84, 25.6), (92, 26.6)], {"grooves": (38.0,)}),
            ("tube", [(92, 26.6), (123.4, 26.6)], {"grooves": (3.0, 5.0, 28.0)}),
            ("band", [(123.4, 26.6), (124.6, 25.8)]),
            ("tube", [(124.6, 25.8), (124.6, 24.2)]),
            ("inner", [(124.6, 24.2), (100, 23.0)]),
        ],
        n,
    )
    b.lathe("z", eye, [("tube", [(-14, 14.8), (-11.5, 18.6)]), ("tube", [(-11.5, 18.6), (15.5, 18.6)], {"grooves": (2.0, 25.0)}), ("tube", [(15.5, 18.6), (18, 14.8)])], n if not phone else 18)
    turret(b, "y", (0, b.eye, 2), 15.5, 10.6, 20.0, t, 34, 50)
    turret(b, "x", (0, b.eye, 2), 15.5, 10.6, 17.5, t, 34, 50)
    turret(b, "-x", (0, b.eye, 2), 15.5, 11.6, 13.0, t, 36, 50)
    ring(b, -50, -31, 15.0, 18 if phone else 56)
    ring(b, 28, 47, 15.0, 18 if phone else 56)
    mount(b, -56, 53)
    sides = n
    lens = [op.disc(-0.1138, 0.0157, -1, (0, 0.0384), sides), op.disc(0.1008, 0.0231, 1, (0, 0.0384), sides)]

    return b, op.join(lens)


def main():
    out = sys.argv[1]
    only = sys.argv[2:]

    for name, make in (("Optic_Scope4", lpvo), ("Optic_Scope8", sniper)):
        if only and name not in only:
            continue

        full, lens = make(False)
        full.pack()
        images, rough, metal = paint(full, occlusion(full.body()))
        surface = [round(rough, 3), round(metal, 3)]

        for phone in (False, True):
            b, lens = make(phone)
            b.pack()
            body = b.body()
            path = os.path.join(out, name + (".phone.glb" if phone else ".glb"))
            op.write(path, body, lens, None if phone else images, op.lens_image(), surface)
            print(os.path.basename(path), len(body["tri"]), "+", len(lens["tri"]), "=", len(body["tri"]) + len(lens["tri"]), "px/mm", round(b.scale, 2), os.path.getsize(path))


if __name__ == "__main__":
    main()
