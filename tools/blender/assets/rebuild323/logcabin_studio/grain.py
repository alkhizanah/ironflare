"""Winter lodge finishes. The original Alpine scan supplies wood fibres, stone and snow."""

from pathlib import Path

import bpy
from PIL import Image
import numpy as np

ATLAS = Image.open(Path("src/client/assets/textures/alpine.jpg")).convert("L")


class Field:
    def __init__(self, w, h, seed):
        self.rng = np.random.default_rng(seed)
        self.shape = (h, w)
        v, u = np.mgrid[:h, :w].astype("f")
        self.u = (u + 0.5) / w
        self.v = (v + 0.5) / h
        self.grain = self.rng.standard_normal(self.shape, dtype="f")

    def noise(self, n, m=None):
        m = m or n
        a = self.rng.standard_normal((m + 1, n + 1), dtype="f")
        a[-1] = a[0]
        a[:, -1] = a[:, 0]
        x, y = self.u * n, self.v * m
        i, j = x.astype("i"), y.astype("i")
        x -= i
        y -= j
        return (a[j, i] * (1 - x) + a[j, i + 1] * x) * (1 - y) + (
            a[j + 1, i] * (1 - x) + a[j + 1, i + 1] * x
        ) * y

    def scan(self, box):
        patch = ATLAS.crop(tuple(int(t * 2) for t in box))
        return np.asarray(patch.resize(self.shape[::-1], Image.Resampling.LANCZOS), dtype="f") / 255


def pixels(key):
    sizes = {
        "Pine": (1536, 768),
        "Heart": (512, 512),
        "Board": (1024, 384),
        "Gable": (768, 384),
        "Door": (384, 512),
        "Granite": (768, 256),
        "Glass": (384, 384),
        "Powder": (640, 512),
        "Steel": (128, 128),
        "Rime": (128, 128),
    }
    f = Field(*sizes[key], 520 + sum(map(ord, key)))
    u, v = f.u, f.v
    grit = f.grain
    cloud = (
        0.5 * f.noise(8, 5)
        + 0.29 * f.noise(14, 10)
        + 0.15 * f.noise(29, 20)
        + 0.12 * f.noise(58, 41)
        + 0.09 * f.noise(112, 87)
    )
    if key in ["Pine", "Board"]:
        # Long checked fibres follow the visible crown on each hand-peeled trunk.
        patches = ((831, 860), (903, 925), (930, 956), (800, 829), (870, 894), (902, 944))
        n = 6 if key == "Pine" else 3
        strips = []
        for i in range(n):
            a, b = patches[i]
            sample = f.scan((4, a, 1020, b))[::n]
            strips.append(sample / sample.mean())
        wood = np.vstack(strips)
        lane = (v * n).astype("i")
        t = (v * n) % 1 - 0.5
        bias = f.noise(16, 35)
        wavy = t + 0.019 * bias + 0.007 * f.noise(38, 132)
        knots = np.zeros_like(t)
        for j in range(n):
            for i in range(4):
                x = (u - f.rng.uniform(0.02, 0.98)) * 64
                y = (t - f.rng.uniform(-0.22, 0.22)) * 21
                r = np.sqrt(x * x + y * y)
                halo = np.exp(-0.42 * x * x - 0.23 * y * y) * (lane == j)
                wavy += 0.04 * halo * y
                knots += halo * (0.46 * np.exp(-3 * r * r) + 0.17 * np.cos(12 * r))
        lines = np.sin(wavy * 157 + 0.37 * f.noise(8, 156))
        chinks = (abs(wavy + 0.035 * bias) < 0.008) & (cloud > -0.06)
        streak = (
            0.048 * f.noise(15, 330)
            + 0.038 * f.noise(33, 250)
            + 0.037 * cloud
            + 0.043 * grit
            + 0.034 * lines
        )
        flecks = np.clip(cloud + 0.6 * grit - 0.54, 0, 1) * 0.12
        if key == "Pine":
            tint = np.float32([0.32, 0.384, 0.329, 0.354, 0.313, 0.371])[lane]
            crown = 0.66 + 0.37 * np.exp(-15 * t * t)
            val = 0.906 * (tint * crown * wood**0.81 + streak + flecks - 0.23 * chinks - knots * 0.63)
            return val[..., None] * [1, 0.76, 0.588] + np.maximum(-cloud - 0.41, 0)[..., None] * [
                0.011,
                0.026,
                0.046,
            ]
        tint = np.float32([0.398, 0.47, 0.254])[lane]
        val = tint * wood**0.91 + streak + flecks - 0.25 * chinks - knots * 0.54
        return val[..., None] * [1, 0.739, 0.525]
    if key == "Heart":
        # Four different slowly oxidising end-grain patterns, rotated at the saw.
        x, y = (u * 2) % 1 - 0.51, (v * 2) % 1 - 0.49
        r = np.hypot(x, y)
        angle = np.arctan2(y, x)
        course = (u * 2).astype("i") + 2 * (v * 2).astype("i")
        rings = np.cos(139 * (r + 0.018 * cloud + 0.012 * np.cos(angle * 3 + course)))
        cut = (
            np.float32([0.381, 0.311, 0.392, 0.449])[course]
            + 0.047 * rings
            + 0.082 * grit
            + 0.069 * cloud
        )
        for k, a in enumerate([0.33, 2.26, 3.68, 4.86]):
            check = np.abs(np.sin(0.5 * (angle - a - 0.17 * course) + 0.011 * cloud))
            cut -= 0.204 * ((check < 0.021 + 0.012 * grit) & (r > 0.08 + 0.011 * course + 0.056 * k))
        cut *= 1 - 0.35 * np.clip(14 * (r - 0.389), 0, 1)
        return cut[..., None] * [1, 0.758, 0.556]
    if key in ["Gable", "Door"]:
        n = 20 if key == "Gable" else 7
        lane = (u * n).astype("i")
        tone = f.rng.uniform(0.8, 1.15, n)[lane]
        gap = np.minimum(u * n % 1, 1 - u * n % 1)
        planks = f.scan((6, 901, 1015, 953)).T
        planks = np.array(Image.fromarray(planks).resize(sizes[key])) / planks.mean()
        c = 0.297 if key == "Gable" else 0.448
        val = (
            tone * c * planks**0.54
            + 0.048 * f.noise(206, 9)
            + 0.037 * f.noise(97, 11)
            + 0.056 * grit
            + 0.037 * cloud
        )
        val *= 0.29 + 0.71 * np.clip(gap * 15, 0, 1)
        val += 0.116 * np.exp(-np.square(38 * (gap - 0.081)))
        if key == "Gable":
            edge = np.minimum(1 - v - abs(u - 0.5) * 2, v)
            val *= 0.56 + 0.44 * np.clip(edge * 5.7, 0, 1)
        return val[..., None] * [1, 0.738, 0.536]
    if key == "Granite":
        stone = f.scan((9, 211, 497, 373))
        ox = u * 18 + cloud * 0.12 + 0.062 * grit
        oy = v * 5.2 + cloud * 0.11 + 0.028 * grit
        d0 = np.full_like(u, 1e3)
        d1 = d0.copy()
        tint = np.zeros_like(u)
        for i in range(-1, 20):
            for j in range(-1, 7):
                x = i + f.rng.uniform(-0.25, 0.25)
                y = j + f.rng.uniform(-0.23, 0.23)
                d = (ox - x) ** 2 + (oy - y) ** 2
                mask = d < d0
                d1 = np.minimum(d1, np.maximum(d0, d))
                d0 = np.minimum(d0, d)
                tint[mask] = f.rng.uniform(-0.085, 0.08)
        c = 0.267 + 0.077 * grit + 0.051 * cloud + 0.48 * (stone - stone.mean()) + tint
        return (c * (0.38 + 0.62 * np.clip(6 * (d1 - d0), 0, 1)))[..., None] * [1.075, 1, 0.919]
    if key == "Glass":
        sky = 0.184 + 0.164 * v + 0.028 * cloud + 0.009 * grit
        for i in range(13):
            dx = abs(u - f.rng.uniform(0.01, 0.99))
            h = f.rng.uniform(0.33, 0.99)
            tree = (dx < (h - v) * (0.17 + 0.084 * f.noise(8, 63))) & (v < h)
            sky[tree] *= 0.62
        sky += np.exp(-np.square(14 * (v - 0.5 * u - 0.42))) * 0.057
        return sky[..., None] * [0.542, 0.72, 1.018]
    if key == "Powder":
        snow = f.scan((273, 399, 624, 517))
        pack = (
            0.918
            + 0.69 * (snow / snow.mean() - 1)
            + 0.056 * cloud
            + 0.079 * grit
            + 0.036 * f.noise(83, 65)
        )
        # Low winter light picks out wind-compressed ripples. The texture is
        # authored in slope UV space so its dark toe follows the actual eaves.
        lumps = f.noise(36, 27)*0.41 + f.noise(79, 74)*0.31 + f.noise(151, 103)*0.22
        relief = lumps-np.roll(np.roll(lumps, 2, axis=0), 2, axis=1)
        crest = v + 0.014*cloud + 0.008*lumps
        toe = np.clip((crest-0.875)*11.4, 0, 1)
        pack *= 1 + 0.095*relief + 0.053*lumps - 0.295*toe
        pack -= 0.115*np.exp(-np.square((crest-0.942)*89))
        pack -= 0.052*np.clip((abs(u-0.5)-0.438)*23, 0, 1)
        return pack[..., None] * np.where(
            (v < 0.21)[..., None], [0.704, 0.767, 0.923], [0.836, 0.908, 1.12]
        )
    if key == "Rime":
        return (0.768 + 0.066 * cloud + 0.097 * f.noise(24, 4))[..., None] * [0.846, 0.931, 1.08]
    return (0.115 + 0.024 * cloud + 0.03 * grit)[..., None] * [1.02, 0.994, 1]


def material(key):
    rgb = pixels(key)
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.018, 1)
    name = "Log cabin • " + key
    image = bpy.data.images.new(name, w, h, alpha=False)
    image.pixels.foreach_set(px.ravel())
    image.pack()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-360, 210)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = {"Glass": 0.3, "Steel": 0.55, "Rime": 0.34}.get(key, 0.818)
    bsdf.inputs["Metallic"].default_value = {"Steel": 0.44}.get(key, 0)
    return mat
