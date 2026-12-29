"""Alpine cordwood. Each round gets its own weathering and sequence of growth years."""

from math import tau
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


def roundel(index):
    f = Field(176, 176, 3731 + index)
    rand = f.rng.uniform
    x, y = (f.u - 0.5) / 0.372, (f.v - 0.5) / 0.372
    swell = 0.52 * f.noise(3) + 0.28 * f.noise(6) + 0.21 * f.noise(13) + 0.119 * f.noise(27)
    profile = np.hypot(x, y) + swell * 0.052 + 0.009 * f.grain
    # The heart grew away from the prevailing wind. The rings follow its
    # eccentricity, while the rough outer bark follows the actual cross section.
    a, b = x - rand(-0.18, 0.18), y - rand(-0.14, 0.14)
    theta = np.arctan2(b, a)
    radius = np.hypot(a, b)
    age = radius * (1 + 0.024 * np.sin(theta * 3 + index) + 0.016 * np.cos(theta * 5 - index))
    age += 0.018 * swell + 0.022 * np.sin(radius * 9 + index) + 0.007 * f.noise(20)
    years = rand(9, 16)
    period = (age * years) % 1
    late = np.exp(-(((period - 0.67) * 6.1) ** 2))
    ring = (0.194 * late + 0.044 * np.sin(period * tau)) * np.clip(2.3 * radius, 0.3, 1)
    saw = rand(0.1, 3.1)
    scratches = np.sin((x * np.cos(saw) + y * np.sin(saw)) * rand(100, 180) + swell * 1.4)
    tone = rand(0.84, 1.16) * np.array([0.548, 0.391, 0.26], dtype="f")
    grain = 0.076 * f.grain + 0.051 * f.noise(72) + 0.062 * swell + 0.024 * scratches - ring
    grain -= 0.084 * np.exp(-(radius**2) * 48)
    grain += 0.041 * np.clip((profile - 0.63) * 5, 0, 1)
    rgb = tone + grain[..., None]
    for j in range(f.rng.integers(3, 8)):
        angle = rand(-3.14, 3.14)
        along = a * np.cos(angle) + b * np.sin(angle)
        cross = b * np.cos(angle) - a * np.sin(angle)
        cross += swell * 0.012 + 0.004 * f.grain + 0.007 * np.sin(17 * along + index)
        start = rand(0.16, 0.76) if j > 2 else rand(-0.04, 0.13)
        width = rand(0.006, 0.019)
        depth = np.exp(-np.square(cross / width)) * np.clip((along - start) * 12, 0, 1)
        rgb *= 1 - 0.69 * depth[..., None]
    # Moisture darkens part of the rim. Irregular white flecks on the bark
    # pick out tiny remnants of frost beyond the saw kerf.
    stain = np.clip(0.68 * swell + (profile - 0.793) * 2.4, 0, 1)
    rgb *= 1 - 0.28 * stain[..., None]
    fissures = np.cos(34 * theta + 2 * swell)
    bark = 0.085 * f.grain + 0.043 * swell + 0.025 * fissures + 0.056 * f.noise(31)
    rind = np.array([0.208, 0.144, 0.103]) + bark[..., None]
    frost = np.clip(1.13 * swell + 0.65 * f.grain + 0.7 * y - 1.65, 0, 0.82)
    rgb += (frost * (profile > 0.79))[..., None] * 0.58
    rind += np.clip((swell + 0.65 * f.grain - 1.33) * 0.4, 0, 0.54)[..., None]
    boundary = np.clip((profile - 0.95) * 28, 0, 1)[..., None]
    rgb *= 1 - 0.34 * np.exp(-np.square(60 * (profile - 0.964)))[..., None]
    return rgb * (1 - boundary) + rind * boundary


def pixels(key):
    if key == "Rounds":
        return np.vstack([np.hstack([roundel(i * 6 + j) for j in range(6)]) for i in range(6)])
    sizes = {
        "Spruce": (1024, 384),
        "Rind": (768, 512),
        "Iron": (512, 96),
        "Snow": (512, 256),
        "Pins": (96, 96),
    }
    f = Field(*sizes[key], 678 + len(key))
    u, v = f.u, f.v
    cloud = (
        0.43 * f.noise(10, 5) + 0.31 * f.noise(19, 11) + 0.16 * f.noise(51, 23) + 0.14 * f.noise(91, 52)
    )
    if key == "Spruce":
        strips = [f.scan((10, a, 1013, b)) for a, b in ((832, 861), (900, 928), (928, 955), (869, 893))]
        texture = np.vstack([strip[::4] for strip in strips])
        depth = texture / np.mean(texture)
        groove = np.clip(-f.noise(12, 209) - 0.92, 0, 1)
        streak = f.noise(30, 270) * 0.044 + cloud * 0.035 + 0.055 * f.grain - 0.084 * groove
        shades = np.repeat(
            [[0.262, 0.188, 0.14], [0.286, 0.211, 0.154], [0.287, 0.223, 0.18], [0.51, 0.369, 0.265]],
            96,
            0,
        )
        rgb = depth[..., None] ** 1.17 * shades[:, None, :] + streak[..., None]
        checks = np.abs(np.sin(92 * v + cloud * 0.12)) < 0.029
        rgb *= (1 - 0.61 * (checks & (f.noise(7, 33) > 0.05)))[..., None]
        for j in range(10):
            x, y = u - f.rng.uniform(0.05, 0.95), v - f.rng.uniform(0.04, 0.96)
            r = np.hypot(92 * x, 132 * y) + cloud * 0.073
            rgb *= (1 - 0.67 * np.exp(-3 * r * r) + 0.19 * np.sin(r * 11) * np.exp(-0.55 * r * r))[
                ..., None
            ]
        frost = np.clip(2.1 * cloud + 0.91 * f.grain - 2.5, 0, 1)
        return rgb + frost[..., None] * 0.42
    if key == "Rind":
        relief = f.scan((263, 5, 377, 185)).T
        relief = np.array(Image.fromarray(relief).resize((768, 512))) / relief.mean()
        streak = 0.071 * f.grain + 0.047 * f.noise(38, 193) + 0.064 * cloud
        rgb = relief[..., None] ** 1.54 * np.array([0.401, 0.335, 0.277]) + streak[..., None]
        old = np.clip(2 * cloud + 1.1 * f.grain - 2.28, 0, 1)
        return rgb + 0.42 * old[..., None]
    if key == "Snow":
        gray = f.scan((273, 400, 622, 516))
        return (gray / gray.mean() * 0.992 + cloud * 0.031 + 0.044 * f.grain)[..., None] * [
            0.946,
            0.974,
            1.067,
        ]
    if key == "Iron":
        rust = np.clip(cloud + 0.53 * f.grain - 0.62, 0, 1)
        edge = np.exp(-np.minimum(v, 1 - v) * 48)
        return (0.164 + 0.033 * cloud + 0.046 * f.grain + 0.17 * edge)[..., None] * [
            1,
            0.99,
            1.02,
        ] + rust[..., None] * [0.19, 0.041, -0.009]
    d = np.hypot(u - 0.5, v - 0.5)
    return (0.522 + 0.049 * f.grain + 0.059 * cloud + 0.15 * np.sin(18 * d) + 0.21 * (v - 0.5))[
        ..., None
    ] * [1, 0.99, 0.98]


def material(key):
    rgb = pixels(key)
    h, w = rgb.shape[:2]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.018, 1)
    name = "Cordwood • " + key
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
    bsdf.inputs["Roughness"].default_value = {"Iron": 0.68, "Pins": 0.47}.get(key, 0.818)
    bsdf.inputs["Metallic"].default_value = {"Iron": 0.36, "Pins": 0.57}.get(key, 0)
    return mat
