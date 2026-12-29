"""Bake grain in object space on the coarse cage. Subsequent tiers inherit its UVs."""

from functools import lru_cache

import bpy
import numpy as np


def islands(tris, width):
    # Each triangle runs along its longest edge, with a three-texel bleed.
    raw = []
    for t in tris:
        a, b, c = np.roll(t, -np.argmax(np.linalg.norm(t - np.roll(t, -1, axis=0), axis=1)), axis=0)
        x = (b - a) / np.linalg.norm(b - a)
        normal = np.cross(x, c - a)
        y = np.cross(normal / np.linalg.norm(normal), x)
        raw.append((t - a) @ np.array([x, y]).T)
    scale = width / np.sqrt(2.5 * sum(abs(np.linalg.det(t[1:] - t[0])) / 2 for t in raw))
    while True:
        uvs = [None] * len(tris)
        x = y = h = 0
        for i in sorted(range(len(raw)), key=lambda i: -np.ptp(raw[i][:, 1])):
            coords = raw[i] * scale
            w, dy = np.ceil(np.ptp(coords, axis=0) + 7).astype(int)
            if x + w > width:
                x = 0
                y += h
                h = 0
            uvs[i] = (coords - coords.min(0) + (x + 3.5, y + 3.5)).astype("f")
            h = max(h, dy)
            x += w
        if y + h <= width:
            return uvs
        scale *= 0.95


def noise_field():
    rng = np.random.default_rng(4899)
    table = rng.standard_normal((64, 64, 64), dtype="f")

    def noise(x, y, z, f):
        a, b, c = x * f + 34.5, y * f + 11.8, z * f + 7
        i, j, k = np.floor(a).astype("i"), np.floor(b).astype("i"), np.floor(c).astype("i")
        a -= i
        b -= j
        c -= k
        s, t, r = (i + 1) % 64, (j + 1) % 64, (k + 1) % 64
        i %= 64
        j %= 64
        k %= 64
        base = ((1 - a) * table[i, j, k] + a * table[s, j, k]) * (1 - b) + (
            (1 - a) * table[i, t, k] + a * table[s, t, k]
        ) * b
        top = ((1 - a) * table[i, j, r] + a * table[s, j, r]) * (1 - b) + (
            (1 - a) * table[i, t, r] + a * table[s, t, r]
        ) * b
        return (1 - c) * base + c * top

    return noise


def field(x, y, z, snow, noise):
    # Primary banding follows the inclined foliation and cuts across the joint.
    u = 0.84 * x + 0.54 * y
    v = 0.54 * x - 0.84 * y
    w = z - 0.66 * x + 0.32 * y

    def fb(freq):
        return noise(u, v, w, freq)

    cloud = 0.74 * fb(0.043) + 0.6 * fb(0.082) + 0.31 * fb(0.19) + 0.18 * fb(0.4)
    grains = fb(1.12)
    if snow:
        wind = noise(x, y, z * 1.7, 0.11)
        level = 1.012 + 0.086 * cloud + 0.115 * wind + 0.127 * grains + 0.063 * fb(0.58)
        level *= 0.825 + 0.175 * np.minimum(1, np.maximum(0, z / 31))
        return level[:, None] * np.float32([0.974, 0.995, 1.082])
    grit = fb(1.97)
    talc = fb(0.29) + 0.6 * fb(0.61) + 0.32 * grains
    mica = fb(0.68) + 0.75 * grains + 0.27 * grit
    hyp = noise(u * 0.31, v * 0.68, w + cloud * 3, 0.22)
    crystal = 0.68 * talc + 0.4 * cloud + 0.50 * hyp
    quartz = np.clip((crystal + 0.36 * grains - 0.52) * 2.81, 0, 1)
    feldspar = np.clip((fb(0.125) + 0.55 * grains + 0.4 * grit - 0.45) * 1.68, 0, 1)
    dark = np.clip((-mica - 0.53) * 3, 0, 1)
    fold = noise(u, v, w + cloud * 6, 0.058) + 0.19 * fb(0.21) + 0.086 * fb(0.32) + 0.044 * mica
    faults = np.exp(-np.square(15 * fold)) * np.clip(0.5 - cloud, 0, 1)
    vein = np.exp(-np.square(8 * (fold - 0.104))) * np.clip(cloud + 0.48, 0, 1)
    # Fine mica concentrates in lenses. The large intact faces catch the
    # light in broad planes between them, especially on the eastern rib.
    lens = np.clip(0.56 + 0.39 * cloud - 0.23 * hyp, 0, 1)
    granularity = (0.58 + 0.38 * lens) * (1 - 0.14 * np.clip((x - 40) / 40, 0, 1))
    pigment = 0.343 + 0.061 * cloud + 0.049 * hyp + 0.042 * talc
    pigment += granularity * (0.079 * grains + 0.070 * grit + 0.047 * mica)
    pigment += granularity * (0.133 * quartz - 0.108 * dark) - 0.164 * faults + 0.117 * vein
    rgb = pigment[:, None] * np.float32([1.014, 0.975, 0.935])
    rgb += feldspar[:, None] * np.float32([0.097, 0.048, -0.021])
    # Golden and grey-green crustose lichen follow individual quartz pockets.
    lichen = fb(0.154) + 0.54 * fb(0.364) + 0.24 * grains
    moss = np.clip((lichen - 1.23) * 3.7, 0, 1) * np.clip(talc + 0.96, 0, 1)
    rgb += (moss * (0.82 + 0.25 * grains))[:, None] * np.float32([0.274, 0.137, -0.099])
    rgb += np.clip((-lichen - 1.15) * 2.8, 0, 1)[:, None] * np.float32([0.079, 0.112, 0.026])
    # The embedded part stays damp. In the cleft reduce bounced light occlusion
    # to a narrow zone well behind both edges, leaving the lips their full tone.
    seam = np.exp(-(((x - 26 - 0.224 * (z - 66)) / 21) ** 2) - ((y + 22 - 0.435 * (z - 66)) / 22) ** 2)
    wet = np.clip((14 - z + cloud * 4) / 18, 0, 1)
    return rgb * (1 - 0.41 * seam - 0.32 * wet)[:, None]


@lru_cache(maxsize=2)
def bake(raw, snow):
    width = 512 if snow else 1856
    tris = np.frombuffer(raw, dtype="f").reshape(-1, 3, 3)
    coords = islands(tris, width)
    noise = noise_field()
    pixels = np.ones((width, width, 4), dtype="f")
    pixels[:, :, :3] = 0.84 if snow else 0.315
    for index, (tri, uv) in enumerate(zip(tris, coords)):
        x, y = np.floor(uv.min(0) - 3).astype(int)
        h, k = np.ceil(uv.max(0) + 3).astype(int)
        b, a = np.mgrid[y:k, x:h].astype("f")
        mat = np.linalg.solve(uv[1:] - uv[0], tri[1:] - tri[0])
        loc = (
            tri[0]
            + (a.reshape(-1, 1) + 0.5 - uv[0, 0]) * mat[0]
            + (b.reshape(-1, 1) + 0.5 - uv[0, 1]) * mat[1]
        )
        color = field(*loc.T, snow, noise)
        if not snow:
            # Wet toe and sheltered lower shelf show less oxidation than dry granite.
            if 126 <= index < 189:
                color *= np.float32([0.867, 0.868, 0.825])
            if 189 <= index < 229:
                color *= np.float32([0.559, 0.562, 0.532])
            if index < 126:
                # Iron-rich weathering is concentrated on the sunward side.
                exposure = np.clip((loc[:, 1] + 10) / 68, 0, 1)
                color *= (0.942 + 0.085 * exposure)[:, None] * np.float32([1.0, 1.014, 1.015])
            # Feather small crumbs of old snow into the lee of the seam and the granite toes.
            x0, y0, z0 = loc.T
            grains = noise(x0, y0, z0, 0.49)
            lumps = noise(x0, y0, z0, 0.14)
            bottom = 1.8 + 2.33 * lumps + 1.5 * grains + 0.54 * np.sin(x0 * 0.55)
            coat = bottom - z0
            if 189 <= index < 229:
                lip = 42 + 0.077 * x0 - np.maximum(0, 38 - x0) * 0.76
                coat = np.maximum(coat, z0 - lip + 1.85 * lumps + 2.6 * grains)
            if index >= 229:
                coat = np.maximum(coat, z0 - 29.4 + 1.8 * lumps + 2.8 * grains)
            amount = np.clip((coat + 1) * 0.48, 0, 0.95)[:, None]
            color += (np.float32([0.785, 0.819, 0.918]) + 0.092 * grains[:, None] - color) * amount
        pixels[y:k, x:h, :3] = np.clip(color, 0.024, 1).reshape(k - y, h - x, 3)
    return pixels, np.array(coords) / width


def paint(xyz, faces, slots):
    texcoords = np.empty((len(faces), 3, 2), dtype="f")
    mats = []
    for slot, name in enumerate(["Quartz granite", "Wind pack"]):
        mask = np.asarray(slots) == slot
        pts = np.asarray(xyz, dtype="f")[np.asarray(faces)[mask]]
        px, uv = bake(pts.tobytes(), bool(slot))
        texcoords[mask] = uv
        w = len(px)
        image = bpy.data.images.new("Outcrop • " + name, w, w, alpha=False)
        image.pixels.foreach_set(px.ravel())
        image.pack()
        mat = bpy.data.materials.new("Outcrop • " + name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 0.83 if slot else 0.764
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.location = (-340, 180)
        tex.image = image
        mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
        mats.append(mat)
    return mats, list(texcoords)
