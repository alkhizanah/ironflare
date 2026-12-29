"""Stained and split larch. Wood grain follows each individual beam."""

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


base_paint = finish_paint


def finish_paint(px, kind, key, u, v, clouds, noise, grit, R):
    base_paint(px, kind, key, u, v, clouds, noise, grit, R)
    if kind == "snow":
        edge = 0.974 + 0.057 * clouds + 0.079 * grit + 0.089 * noise(29, 23)
        px[:, :, :3] = np.clip(edge[:, :, None] * [0.947, 0.968, 1.051], 0, 1)
    if key == "strap":
        px[:, :, :3] *= [1.225, 1.208, 1.127]
        px[:, :, :3] *= (1 + .092*noise(103, 92) + .067*grit)[:, :, None]
    if key == "nail":
        px[:, :, :3] *= [1.067, 1.054, 1.016]


default_tex = texture
palette.update({"strap": ("555456", "steel"), "nail": ("928f85", "steel")})


def texture(key):
    sizes = {
        "Head": (1024, 256),
        "Leg": (896, 288),
        "Rail": (1024, 288),
        "Tooth": (384, 288),
        "Cut": (384, 192),
        "End": (256, 256),
    }
    if key not in sizes:
        return default_tex(key)
    w, h = sizes[key]
    f = Field(w, h, 91 + sum(map(ord, key)))
    u, v = f.u, f.v
    cloud = (
        0.41 * f.noise(10, 3) + 0.24 * f.noise(22, 9) + 0.16 * f.noise(48, 28) + 0.1 * f.noise(105, 27)
    )
    grit = f.grain
    if key in ("Cut", "End"):
        x, y = u - 0.47, v - 0.49
        if key == "Cut":
            x, y = u * 4 % 1 - 0.53, v * 2 % 1 - 0.48
        ring = np.hypot(x, y) + 0.018 * cloud
        shade = 0.386 if key == "End" else 0.213
        c = shade + 0.047 * np.sin(157 * ring) + 0.079 * grit + 0.083 * cloud + 0.054 * f.noise(16, 146)
        ang = np.arctan2(y, x) + np.floor(u * 4) * (key == "Cut") + 0.09 * cloud
        c -= 0.246 * ((abs(np.sin(ang * 2)) < 0.092) & (ring > 0.101))
        rgb = c[:, :, None] * [1.13, 0.867, 0.627]
        if key == "Cut":
            frost = np.clip((y - 0.43 + 0.062 * cloud + 0.018 * grit) * 24, 0, 1)[:, :, None]
            rgb = rgb * (1 - frost) + frost * [0.89, 0.888, 0.922]
    else:
        stripes = [
            f.scan((12, a, 1014, b))[::4] for a, b in ((802, 829), (901, 925), (832, 858), (928, 957))
        ]
        scan = np.vstack([s / s.mean() for s in stripes])
        t = v * 4 % 1
        lane = (v * 4).astype("i")
        wave = t + 0.019 * f.noise(12, 22) + 0.012 * cloud
        checks = (abs(np.sin(wave * 58)) < 0.083) & (f.noise(7, 39) > 0.031)
        stripe = (
            0.038 * f.noise(31, 229)
            + 0.044 * f.noise(14, 127)
            + 0.061 * grit
            + 0.047 * cloud
            - 0.127 * checks
        )
        power = {"Head": 0.58, "Leg": 0.466, "Rail": 0.531, "Tooth": 0.326}[key]
        c = power * scan**0.75 + stripe
        for _ in range(19):
            x = (u - f.rng.uniform(0.02, 0.98)) * w / 27
            y = (v - f.rng.uniform(0.05, 0.95)) * h / 11
            r = np.hypot(x, y) + 0.054 * cloud
            c += 0.113 * np.sin(17 * r) * np.exp(-r * r * 0.65) - 0.29 * np.exp(-5 * r * r)
        c += 0.074 * np.exp(-np.square((np.minimum(t, 1 - t) - 0.06) * 21))
        c *= np.float32([1, 0.944, 1.06, 0.96])[lane]
        if key == "Leg":
            c *= 0.318 + 0.682 * np.clip((u + 0.015 * cloud) * 5.87, 0, 1)
        if key == "Rail":
            c *= 0.61 + 0.39 * np.minimum(1, 13 * np.minimum(u, 1 - u))
            c *= np.float32([.978, .914, .931, .892])[lane]
        if key == "Tooth":
            c *= 0.43 + 0.57 * np.clip((abs(u - 0.5) - 0.171) * 7, 0, 1)
        if key == "Head":
            # Each finger is seated in a dark mortise at its actual station.
            x = u * 2.01543 - 0.99002
            distance = np.min(np.abs(x[:, :, None] - (np.arange(8) * 0.19 - 0.66)), axis=-1)
            inside = np.clip(1.88 - distance * 30.3, 0, 1) * np.clip(1.4 - abs(t - 0.227) * 2.31, 0, 1)
            c *= 1 - 0.665 * inside
            c *= 1 - .156*np.exp(-np.square((distance-.041)*109))
        rgb = c[:, :, None] * [1.13, 0.831, 0.565]
        if key == "Leg":
            rgb *= [.99, 0.964, 0.866]
        if key == "Head":
            rgb *= [.981, 0.968, 0.894]
        if key == "Rail":
            rgb *= [.986, 0.985, 0.968]
        rgb = rgb + cloud[:, :, None] * [0.007, 0.024, 0.053]
        silver = np.clip(0.74 * cloud + 0.42 * grit - 0.59, 0, 0.58)
        rgb += silver[:, :, None] * [0.229, 0.251, 0.312]
        if key == "Rail":
            frost = np.clip((t - 0.862 + 0.052 * cloud + 0.018 * grit) * 24, 0, 1)[:, :, None]
            rgb = rgb * (1 - frost) + frost * [0.93, 0.939, 0.964]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.018, 1)
    image = bpy.data.images.new("Trestle • " + key, w, h, alpha=False)
    image.pixels.foreach_set(px.ravel())
    image.pack()
    mat = bpy.data.materials.new("Trestle • " + key)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.809
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-340, 180)
    tex.image = image
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    return mat
