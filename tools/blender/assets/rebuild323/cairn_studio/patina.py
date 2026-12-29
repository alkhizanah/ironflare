"""Mineral paint from the Alpine granite scan, keeping the painted rind on the upper shoulder."""

from pathlib import Path
import bpy
import numpy as np
from PIL import Image


def paint(key):
    snow = key == "Spindrift"
    w, h = (256, 256) if snow else (896, 384)
    rng = np.random.default_rng(919 + sum(map(ord, key)))
    v, u = np.mgrid[:h, :w].astype("f")
    u /= w
    v /= h

    def noise(scale, sy=None):
        ny = sy or scale
        nx = round(scale * w / h)
        field = rng.standard_normal((ny + 1, nx + 1), dtype="f")
        field[-1] = field[0]
        field[:, -1] = field[:, 0]
        x, y = nx * u, ny * v
        i, j = x.astype("i"), y.astype("i")
        x -= i
        y -= j
        return (field[j, i] * (1 - x) + field[j, i + 1] * x) * (1 - y) + (
            field[j + 1, i] * (1 - x) + field[j + 1, i + 1] * x
        ) * y

    grain = rng.standard_normal((h, w), dtype="f")
    weather = noise(4) * 0.51 + noise(8) * 0.38 + noise(16) * 0.26 + noise(32) * 0.16 + noise(64) * 0.095
    mica = noise(120) + 0.7 * grain
    if snow:
        rgb = (0.871 + 0.063 * weather + 0.066 * grain + 0.042 * noise(48))[:, :, None] * [
            0.972,
            0.99,
            1.038,
        ]
    else:
        atlas = Image.open(Path("src/client/assets/textures/alpine.jpg")).convert("L")
        granite = np.asarray(
            atlas.crop((18, 410, 998, 758)).resize((w, h), Image.Resampling.LANCZOS), dtype="f"
        )
        # Displace the scan along weathered fractures to break up long straight checks.
        x = (u * w + 25 * weather + 8 * noise(12) + 2 * noise(64)).astype("i") % w
        y = (v * h + 12 * weather + 3 * noise(21) + 1.1 * noise(64)).astype("i") % h
        tile = granite[y, x]
        detail = (tile - tile.mean()) / 255.0
        shade = {
            "Feldspar": [0.517, 0.49, 0.455],
            "Gneiss": [0.327, 0.309, 0.289],
            "Granodiorite": [0.394, 0.372, 0.35],
        }[key]
        # Inclusions and dark mica along broken foliation. Rust follows open checks.
        quartz = noise(48) + 0.44 * noise(130) + 0.47 * weather
        iron = np.clip(0.67 * noise(12) + 0.36 * noise(37) + 0.32 * mica + 1.9 * abs(detail) - 0.38, 0, 1)
        crack = noise(7, 5) + 0.23 * noise(18) + 0.11 * noise(38) + 0.06 * noise(88)
        veins = np.exp(-np.square(12 * crack)) * np.clip(weather + 0.34, 0, 1)
        contrast = 0.59 * detail + 0.057 * weather + 0.105 * mica + 0.025 * grain + 0.04 * noise(68)
        contrast += 0.117 * (quartz > 1.07) - 0.085 * (mica < -1.17) + 0.132 * veins
        rgb = np.array(shade) + contrast[:, :, None] + iron[:, :, None] * [0.096, 0.02, -0.064]
        lichen = np.clip(noise(17) + 0.62 * noise(30) + 0.3 * noise(81) - 1.63, 0, 1) * np.clip(
            mica + 0.57, 0, 1
        )
        rgb += lichen[:, :, None] * [0.089, 0.135, -0.032]
        edge = v + 0.04 * weather + 0.014 * mica
        rgb *= (0.9 + 0.1 * np.clip(edge * 4.8, 0, 1) + 0.08 * np.exp(-np.square(11 * (edge - 0.79))))[
            :, :, None
        ]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.032, 1)
    name = "Waymark • " + key
    img = bpy.data.images.new(name, w, h, alpha=False)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-370, 180)
    tex.image = img
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.87 if snow else 0.79
    return mat
