"""Aged larch, chipped whitewash, tarnished iron and snow for a winter signpost."""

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
        "Larch": (1536, 384),
        "Paint": (640, 768),
        "Endgrain": (320, 160),
        "Powder": (448, 448),
        "Collar": (384, 192),
        "Straps": (256, 96),
        "Zinc": (64, 64),
    }
    f = Field(*sizes[key], 315 + sum(map(ord, key)))
    u, v = f.u, f.v
    grain = f.grain
    cloud = (
        0.49 * f.noise(6, 5)
        + 0.33 * f.noise(12, 10)
        + 0.21 * f.noise(24, 20)
        + 0.14 * f.noise(48, 40)
        + 0.105 * f.noise(96, 80)
    )
    if key == "Larch":
        # Four full-length staves, one for each cardinal face of the shaft.
        strips = [
            f.scan((8, a, 1015, b))[::4] for a, b in ((902, 923), (834, 859), (930, 956), (805, 826))
        ]
        grainbase = np.vstack([s / s.mean() for s in strips])
        veins = 0.052 * f.noise(24, 256) + 0.039 * f.noise(37, 154) + 0.039 * grain
        rgb = (
            np.power(grainbase, 1.18)[..., None] * np.float32([0.413, 0.289, 0.188])
            + (veins + 0.043 * cloud)[..., None]
        )
        for j in range(24):
            x = u - f.rng.uniform(0.02, 0.98)
            y = v - f.rng.uniform(0.02, 0.98)
            dist = np.hypot(77 * x, 65 * y) + 0.079 * cloud
            rgb *= (
                1
                - 0.67 * np.exp(-3 * dist * dist)
                + 0.23 * np.sin(11 * dist) * np.exp(-0.53 * dist * dist)
            )[..., None]
        check = np.abs(np.sin(v * 161 + 0.11 * cloud)) < 0.064
        rgb *= 1 - 0.64 * (check & (f.noise(8, 50) > 0.042))[..., None]
        return rgb * (0.81 + 0.19 * np.clip(u * 3.9, 0, 1))[..., None]
    if key == "Paint":
        # Work in local face coordinates: all four ends have the same diagonal
        # cut but their grain, exposed dark wood and checking are independent.
        h = (v * 4) % 1
        fibers = 0.043 * f.noise(22, 410) + 0.045 * f.noise(8, 166) + 0.033 * grain
        board = (0.797 + fibers + 0.032 * cloud)[..., None] * [1.056, 1, 0.938]
        age = np.clip(0.53 * f.noise(35, 420) + 0.5 * grain + 0.74 * cloud - 1.21, 0, 1)
        patina = np.clip(0.73 * cloud + 0.42 * grain - 0.61, 0, 1)
        board *= 1 - (0.47 * age + 0.071 * patina)[..., None]
        edge = np.minimum.reduce((3.42 * (1 - u), h, 1 - h, (3.42 * (1 - u) + 1 - h - 0.35) * 0.707))
        wear = 0.062 * cloud + 0.022 * grain + 0.031 * f.noise(65, 103)
        # Heavier damage along the bottom and leading edge, broken strands
        # of paint along the board grain instead of a uniform dark outline.
        peel = np.clip((0.043 + wear + 0.041 * (h < 0.2) + 0.034 * (u > 0.84) - edge) * 79, 0, 1)
        raw = (0.328 + 0.064 * cloud + 0.092 * grain + fibers)[..., None] * [1.12, 0.824, 0.55]
        board = board * (1 - peel[..., None]) + raw * peel[..., None]
        return board * (0.87 + 0.13 * np.clip(u * 5, 0, 1))[..., None]
    if key == "Endgrain":
        x, y = u - 0.26, v - 0.49
        rings = np.cos(139 * np.hypot(x * 0.73, y * 0.37) + 0.98 * cloud)
        return np.where(
            (v > 0.5)[..., None],
            (0.245 + 0.055 * cloud + 0.059 * grain + 0.044 * f.noise(15, 108))[..., None]
            * [1.18, 0.931, 0.735],
            (0.265 + 0.051 * rings + 0.04 * cloud + 0.047 * grain)[..., None] * [1.16, 0.894, 0.681],
        )
    if key == "Powder":
        snow = f.scan((272, 402, 624, 513))
        return (0.991 * snow / snow.mean() + 0.069 * cloud + 0.04 * grain)[..., None] * [
            0.967,
            0.987,
            1.057,
        ]
    if key == "Collar":
        oxide = np.clip((0.97 * cloud + 0.193 * grain + 0.3 * f.noise(34, 28) - 0.634) * 6, 0, 1)
        blue = (1 + 0.108 * cloud + 0.075 * grain)[..., None] * [0.28, 0.51, 0.621]
        rust = (0.28 + 0.063 * grain + 0.05 * cloud)[..., None] * [1.16, 0.822, 0.598]
        return blue * (1 - oxide[..., None]) + rust * oxide[..., None]
    if key == "Straps":
        oxide = np.clip(0.82 * cloud + 0.42 * grain - 0.76, 0, 1)
        edge = np.exp(-np.minimum(v, 1 - v) * 47)
        return (0.164 + 0.027 * cloud + 0.044 * grain + 0.148 * edge)[..., None] * [
            1,
            0.945,
            0.917,
        ] + oxide[..., None] * [0.206, 0.089, 0.028]
    return (0.586 + 0.037 * cloud + 0.05 * grain + 0.12 * np.sin(np.hypot(u - 0.5, v - 0.5) * 21))[
        ..., None
    ] * [0.962, 0.994, 1.02]


def material(key):
    rgb = pixels(key)
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.018, 1)
    name = "Fingerpost • " + key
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
    bsdf.inputs["Roughness"].default_value = {"Straps": 0.68, "Zinc": 0.47}.get(key, 0.818)
    bsdf.inputs["Metallic"].default_value = {"Straps": 0.36, "Zinc": 0.57}.get(key, 0)
    return mat
