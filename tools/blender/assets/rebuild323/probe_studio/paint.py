"""Original snow-crust relief and a second atlas of aged rescue equipment."""

import bpy
import numpy as np
from PIL import Image

names = ("Aluminum", "Grip", "Orange", "Collar", "Steel", "Blade", "Fitting", "Bolt")
materials = ("Snow", "Rescue tools")
size, border = 160, 8
regions = {k: (1, i % 4, i // 4) for i, k in enumerate(names)}


def tile(key, n):
    rng = np.random.default_rng(228 + sum(map(ord, key)))
    v, u = (np.mgrid[:n, :n].astype(np.float32) + 0.5) / n

    def noise(w, h=None):
        return np.array(
            Image.fromarray(rng.standard_normal((h or w, w), dtype=np.float32)).resize(
                (n, n), Image.Resampling.BICUBIC
            )
        )

    grain = noise(n)
    weather = noise(19)
    flakes = noise(73)
    if key == "Snow":
        # Light raking across granular fragments with finer crushed crystals in
        # the depressions. The lower strip shades the fragments at ground contact.
        # Rounded granules nested inside fractured clumps. The broader
        # forms cast a cool shadow into the fissures between deposits.
        field = noise(19, 24) + 0.58 * noise(43, 58) + 0.29 * noise(89, 116)
        crust = np.abs(field) + 0.16 * noise(166)
        gy, gx = np.gradient(crust)
        light = np.clip((gy - 0.68 * gx) * 1.64, -0.83, 0.62)
        c = 0.926 + 0.066 * weather + 0.099 * grain + 0.056 * flakes + 0.31 * light
        c += 0.079 * np.tanh(field * 1.72) + 0.079 * (grain > 1.04)
        c -= 0.155 * np.maximum(0.0, 0.95 - crust)
        # Smooth dense snow inside a scoop has shallower crystal shadows.
        c = np.where(v > 0.753, 0.71 * c + 0.29 * 0.851, c)
        # Upper atlas strip: a chilled face shaded at the foot, with a bright
        # friable rim. Orient this band vertically to avoid stretched crystals.
        x = (u - 0.39) / 0.92
        z = (v - 0.759) / 0.59
        cavity = np.exp(-(((x - 0.071) / 0.287) ** 4))
        cut = 1 - cavity * (0.345 + 0.067 * np.exp(-((z - 0.056) / 0.060)**2))
        cut += 0.18 * np.clip((z - 0.21 + 0.009 * field) / 0.092, 0, 1)
        # Flat plan projection for the bank and the floor inside the notch.
        x = (u - 0.5) * 1.50
        t = (v - 0.427) / 0.49
        toe = np.exp(-(((x - 0.093) / 0.251) ** 4) - ((t + 0.278) / 0.127) ** 4)
        bank = 1 - 0.277 * toe - 0.15 * np.clip((t - 0.112) * 6.1, 0, 1)
        bank -= 0.133 * np.exp(-(((x - 0.275) / 0.15) ** 2) - ((t + 0.127) / 0.078) ** 2)
        c *= np.where(v > 0.753, cut, bank)
        c[v < 0.112] *= np.clip(0.62 + v[v < 0.112] * 5.5, 0.57, 1.08)
        return np.clip(c[:, :, None] * np.float32([0.940, 0.984, 1.078]), 0.136, 1)
    tones = {
        "Aluminum": [170, 165, 159],
        "Grip": [192, 72, 3],
        "Orange": [188, 77, 2],
        "Collar": [192, 56, 5],
        "Steel": [65, 66, 68],
        "Blade": [41, 39, 41],
        "Fitting": [26, 24, 24],
        "Bolt": [149, 145, 132],
    }
    c = 1 + 0.097 * weather + 0.128 * grain + 0.063 * flakes
    if key in ("Aluminum", "Orange", "Grip"):
        c += noise(24, 5) * 0.105
        c -= 0.49 * (weather + flakes > 2.39)
    if key == "Grip":
        t = (v * 7) % 1
        c += 0.18 * np.cos(t * 6.283) - 0.365 * (t > 0.844)
    if key == "Collar":
        c -= 0.55 * (v < 0.095)
        c += 0.13 * (v > 0.919)
    rgb = c[:, :, None] * np.float32(tones[key])
    if key in ("Aluminum", "Blade", "Steel", "Fitting", "Bolt"):
        rgb[grain + flakes * 0.54 > 1.77] *= 1.61
        rgb[(flakes + weather * 0.9 > 2.44)] *= [0.72, 0.48, 0.31]
    if key in ("Grip", "Collar", "Orange"):
        rgb[(grain + weather + flakes > 4.03)] = [242, 215, 183]
    if key == "Blade":
        edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
        rgb[edge < 0.018 + 0.005 * grain] *= 2.52
        rgb[edge < 0.006] *= 0.48
        for pos in (0.265, 0.735):
            d = abs(u - pos)
            rgb[(d < 0.023) & (v < 0.742)] *= 0.59
            rgb[(d < 0.013) & (v < 0.731)] *= 2.47
        # Small, sparse remnants of icy snow stuck to the pressing.
        mask = (
            flakes * 0.43 + 0.28 * grain + 0.52 * weather + 4.40 * (0.53 - v) + np.maximum(0, 0.22 - edge) * 3
        )
        rgb[mask > 1.89] = [189, 201, 211]
        rgb[mask > 2.28] = [237, 239, 242]
    return np.pad(np.clip(rgb / 255, 0.005, 1), ((border, border), (border, border), (0, 0)), mode="edge")


def paint(name):
    if name == "Snow":
        rgb = tile("Snow", 512)
    else:
        tiles = [tile(k, size) for k in names]
        rgb = np.vstack([np.hstack(tiles[:4]), np.hstack(tiles[4:])])
    h, w = rgb.shape[:2]
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = rgb
    image = bpy.data.images.new("Probe " + name, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new("Probe " + name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.92 if name == "Snow" else 0.536
    bsdf.inputs["Metallic"].default_value = 0.01 if name == "Snow" else 0.35
    return mat
