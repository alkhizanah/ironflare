"""Small painted atlas for the Alpine weather station. No external image inputs."""

import bpy
import numpy as np
from PIL import Image

surfaces = (
    ("Leg", "Zinc", "Brace", "Black", "White", "Panel", "Door", "Cup"),
    ("Snow", "Stake", "Timber", "Sleeve", "Vane", "Ceramic", "Dark", "Iron"),
)
materials = ("Galvanized", "Paint and porcelain")
regions = {name: (i, j % 4, j // 4) for i, row in enumerate(surfaces) for j, name in enumerate(row)}
tones = {
    "Leg": (86, 87, 85),
    "Zinc": (113, 115, 113),
    "Brace": (45, 61, 43),
    "Black": (22, 20, 19),
    "White": (185, 173, 153),
    "Panel": (86, 154, 196),
    "Door": (139, 143, 144),
    "Cup": (47, 48, 48),
    "Snow": (224, 225, 239),
    "Stake": (68, 95, 67),
    "Timber": (56, 50, 45),
    "Sleeve": (227, 217, 196),
    "Vane": (180, 65, 2),
    "Ceramic": (234, 223, 206),
    "Dark": (28, 25, 22),
    "Iron": (77, 74, 70),
}
size = 144
border = 8


def tile(key):
    rng = np.random.default_rng(sum(map(ord, key)) + 2311)
    v, u = (np.mgrid[:size, :size].astype(np.float32) + 0.5) / size

    def noise(w, h=None):
        field = rng.standard_normal((h or w, w), dtype=np.float32)
        return np.asarray(Image.fromarray(field).resize((size, size), Image.Resampling.BICUBIC))

    def patina(rgb, tint, mask):
        rgb[mask] = tint

    grain = noise(size)
    cloud = noise(13)
    pits = noise(57)
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    scale = {"Snow": 0.33, "Ceramic": 0.35, "Vane": 0.35, "Panel": 0.39}.get(key, 1)
    intensity = 1 + (grain * 0.084 + cloud * 0.092 + pits * 0.079) * scale
    if key in ("Cup", "Leg", "Brace", "Zinc", "Black", "Iron"):
        intensity += noise(24, 5) * 0.056
        intensity += 0.51 * (pits + 0.41 * cloud > 2.01)
    if key == "Timber":
        warp = v + noise(6, 5) * 0.019
        intensity += noise(9, 78) * 0.27 + noise(6, 19) * 0.12 + 0.085 * np.sin(warp * 120)
        intensity -= 0.46 * (np.abs(u - 0.52 + 0.002 * grain) < 0.008)
        intensity -= 0.28 * (v < 0.148 + 0.041 * cloud)
        intensity -= 0.51 * ((np.abs(warp - 0.29) < 0.012) & (cloud > 0.28))
    rgb = intensity[:, :, None] * np.float32(tones[key])
    if key == "Stake":
        band = ((v > 0.5 / 1.3) & (v < 0.68 / 1.3)) | ((v > 0.9 / 1.3) & (v < 1.08 / 1.3))
        rgb[band] *= [0.172, 0.164, 0.19]
        rgb += noise(17, 4)[:, :, None] * 4
    if key == "Sleeve":
        # Narrow black heat-shrink cuffs and the joint along the split wrap.
        rgb[(v < 0.108) | (v > 0.876)] *= 0.19
        rgb *= (1 - 0.66 * np.cos(2 * np.pi * u) ** 10)[:, :, None]
    if key == "Ceramic":
        rgb *= np.clip(0.09 + v * 3.48 + 0.077 * cloud, 0.27, 1)[:, :, None]
        rgb[cloud + pits > 0.98] *= 0.923
    if key in ("Panel", "Door", "Vane", "Ceramic"):
        wear = edge < 0.014 + noise(33) * 0.010
        rgb[wear] *= 0.67
        patina(rgb, (74, 52, 37), (pits + 0.5 * cloud > 1.97) & (edge < 0.106))
        patina(rgb, (229, 220, 203), (pits - 0.5 * cloud > 1.99) & (edge < 0.116))
    if key in ("Panel", "Door"):
        if key == "Door":
            rgb[(edge > 0.043) & (edge < 0.065)] *= 0.45
            rgb[(edge > 0.065) & (edge < 0.079)] *= 1.28
            for z in (0.58, 0.71, 0.84):
                rgb[(abs(v - z) < 0.046) & (abs(u - 0.5) < 0.366)] *= 0.174
        else:
            rgb[(edge < 0.042) & (cloud + pits * 0.53 > 1.23)] *= [0.70, 0.51, 0.37]
        for x in (0.087, 0.913):
            for z in (0.062, 0.938):
                d = np.hypot((u - x) * 0.74, v - z)
                stain = (np.abs(u - x) < 0.009) & (v < z) & (v > z - 0.105)
                rgb[stain] *= [0.82, 0.69, 0.56]
                rgb[d < 0.027] *= 0.426
                rgb[d < 0.018] = [56, 48, 41]
                rgb[(d < 0.014) & (v > z)] = [245, 226, 197]
    return np.pad(np.clip(rgb / 255, 0.006, 1), ((border, border), (border, border), (0, 0)), mode="edge")


def paint(name):
    tiles = [tile(k) for k in surfaces[materials.index(name)]]
    rgb = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
    h, w = rgb.shape[:2]
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = rgb
    image = bpy.data.images.new("Mast " + name, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new("Mast " + name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    steel = name == materials[0]
    bsdf.inputs["Roughness"].default_value = 0.525 if steel else 0.752
    bsdf.inputs["Metallic"].default_value = 0.398 if steel else 0.012
    return mat
