"""Procedural rack finish. U runs across a board and along a strap or rail.

The top sheet and running surface occupy adjacent panels. Each board has
its own history of stone strikes, scratches and packed granular snow.
"""

import bpy
import numpy as np
from PIL import Image

enamel = {"Lagoon": (0.228, 0.586, 0.671), "Poppy": (0.742, 0.205, 0.119), "Lake": (0.132, 0.335, 0.511)}


def paint(key):
    w, h = {
        "Steel": (1024, 128),
        "Strap": (512, 128),
        "Spring": (128, 128),
        "Snow": (256, 256),
        "Rubber": (192, 192),
        "Cuff": (128, 256),
        "Core": (64, 512),
    }.get(key, (384, 768))
    rng = np.random.default_rng(6083 + sum(map(ord, key)))
    v, u = np.mgrid[:h, :w].astype(np.float32)
    u = (u + 0.5) / w
    v = (v + 0.5) / h

    def noise(a, b=None):
        x = rng.standard_normal((b or a, a), dtype=np.float32)
        return np.array(Image.fromarray(x).resize((w, h), Image.Resampling.BILINEAR))

    def color(tint, value):
        return np.array(tint, np.float32) * value[..., None]

    grit = noise(w, h)
    frost = noise(w // 3, h // 3)
    cloud = noise(w // 16, h // 16)
    edge = np.minimum(v, 1 - v)
    if key in enamel:
        x = (u * 2) % 1
        d = np.minimum(np.minimum(x, 1 - x), 5 * edge)
        chip = 0.0035 * grit + 0.004 * cloud + 0.005 * frost + 0.004 * noise(75, 150)
        grain = noise(240, 25)
        rgb = color(enamel[key], 1 + cloud * 0.043 + 0.031 * grit + 0.032 * grain + 0.042 * noise(6, 19))
        mark = (u < 0.5) & (np.abs(x - 0.5) < 0.36) & (np.abs(v - 0.495 - (x - 0.5) * 0.109) < 0.027)
        rgb[mark] = color([0.899, 0.865, 0.788], 1 + cloud * 0.043 + 0.042 * grain)[mark]
        # Scratches are clustered near the tips and heels and expose the lighter primer.
        wear = np.clip(1 - d * 9, 0, 1)
        for _ in range(390):
            p, q = rng.integers(w), rng.integers(h)
            length = rng.integers(2, 65)
            slope = rng.uniform(-0.28, 0.28)
            line = np.arange(length)
            a = np.clip(q + line, 0, h - 1)
            b = np.clip((p + slope * line).astype(int), 0, w - 1)
            rgb[a, b] += rng.uniform(-0.15, 0.179)
        exposed = (d < 0.018 + chip + np.maximum(0, cloud - 1) * 0.031) | (
            grit + cloud + frost > 4.32 - 1.1 * wear
        )
        rgb[exposed] = color([0.754, 0.526, 0.292], 1 + 0.094 * grain + 0.095 * grit)[exposed]
        rgb[d < 0.006] *= 0.38
        rgb[(d > 0.021) & (d < 0.028)] *= 1.21
        # Scuffs from the two footbeds and old mounting screws.
        for center in (0.249, 0.674):
            shadow = np.exp(-(((x - 0.5) / 0.356) ** 6) - ((v - center) / 0.053) ** 6) * (u < 0.5)
            rgb *= 1 - 0.48 * shadow[..., None]
        ice = np.clip(
            (
                grit * 0.48
                + frost
                + noise(105, 218)
                + 0.51 * cloud
                - 2.68
                + 1.61 * np.exp(-edge * 19)
                + 0.62 * wear
            )
            * 1.4,
            0,
            1,
        )
        rgb = rgb * (1 - ice[..., None]) + color([0.88, 0.901, 0.951], ice)
    elif key == "Core":
        # Maple lamination between two stainless edges.
        t = np.minimum(u, 1 - u)
        rgb = color([0.747, 0.506, 0.266], 1 + 0.067 * noise(50, 5) + 0.061 * grit + 0.07 * cloud)
        rgb[t < 0.205] = [0.178, 0.157, 0.131]
        rgb[t < 0.116] = color([0.592, 0.584, 0.529], 1 + 0.124 * grit)[t < 0.116]
        rgb[np.abs(u - 0.5) < 0.048] *= 0.69
    elif key == "Steel":
        value = 0.232 + 0.032 * grit + 0.028 * frost + 0.039 * cloud + 0.016 * noise(12, 3)
        value += 0.114 * np.exp(-(((edge - 0.044) * 28) ** 2)) - 0.026 * np.exp(-edge * 12)
        rgb = color([0.97, 0.977, 1.023], value)
        oxide = grit * 0.63 + frost * 0.82 + cloud + 0.98 * noise(112, 18) > 2.795 - 1.68 * np.exp(-edge * 14)
        rgb[oxide] = color([0.536, 0.346, 0.209], 1 + 0.135 * grit + 0.17 * cloud)[oxide]
        rgb[np.abs(edge - 0.043 + 0.015 * frost) < 0.011] *= 1.42
        rgb[(grit + frost + 0.6 * cloud) > 2.977] = [0.718, 0.735, 0.734]
    elif key == "Snow":
        rgb = color([0.81, 0.86, 0.922], 1 + 0.032 * cloud + 0.032 * grit + 0.023 * noise(9))
    elif key == "Strap":
        grain = noise(7, 70)
        rgb = color([0.302, 0.187, 0.12], 1 + 0.085 * grain + 0.12 * grit + 0.092 * cloud)
        rgb[edge < 0.103] *= 0.44
        rgb[(edge < 0.172) & (edge > 0.122) & ((u * 51) % 1 < 0.66)] = [0.674, 0.536, 0.364]
        band = (u > 0.316) & (u < 0.724) & (edge > 0.238)
        rgb[band] = [0.095, 0.083, 0.076]
        teeth = band & (edge > 0.298) & ((u * 60) % 1 < 0.62)
        rgb[teeth] = color([0.789, 0.756, 0.679], 0.92 + 0.09 * grit)[teeth]
        rgb[(u > 0.588) & (u < 0.713) & (edge > 0.182)] = [0.082, 0.078, 0.066]
        rgb[(u > 0.598) & (u < 0.702) & (edge > 0.209) & ((u < 0.613) | (u > 0.687) | (edge < 0.288))] = [
            0.841,
            0.846,
            0.839,
        ]
    elif key == "Cuff":
        # Molded ribs, twin recessed vents and a scuffed raised rim.
        d = np.minimum(np.minimum(u, 1 - u), edge * 1.47)
        tone = 0.128 + 0.016 * grit + 0.013 * cloud + 0.122 * np.exp(-(((d - 0.086) * 43) ** 2))
        for side in (-1, 1):
            radius = np.hypot((u - 0.5 - (0.31 - 0.146 * v) * side) * 1.47, (v - 0.47) * 0.915)
            tone += 0.084 * np.exp(-(((radius - 0.217) * 52) ** 2))
            tone -= 0.097 * np.clip((0.2 - radius) * 55, 0, 1)
        tone += 0.087 * np.exp(-(((d - 0.112) * 21) ** 2)) * (grit + cloud > 1.63)
        rgb = color([0.943, 0.987, 1.067], tone)
    elif key == "Spring":
        rgb = color([0.676, 0.679, 0.651], 0.86 + 0.212 * np.sin(v * 14) + 0.034 * grit + 0.053 * cloud)
        rgb[(np.abs(u - 0.5) < 0.266) & (edge > 0.22)] = [0.139, 0.131, 0.129]
        rgb[(np.abs(u - 0.5) < 0.047) & (edge > 0.214)] = [0.747, 0.736, 0.694]
    else:
        d = np.minimum(edge, np.minimum(u, 1 - u))
        rgb = color([0.122, 0.117, 0.114], 1 + 0.079 * grit + 0.087 * cloud + 0.041 * frost)
        rgb += np.exp(-(((d - 0.048) * 39) ** 2))[..., None] * 0.116
        rgb[(d < 0.086) & (frost + grit > 2.3)] += 0.187
        for x, y in ((0.193, 0.223), (0.807, 0.223), (0.5, 0.787)):
            r = np.hypot(u - x, v - y)
            rgb[r < 0.047] *= 0.36
            rgb[r < 0.033] = [0.523, 0.482, 0.418]
            rgb[r < 0.018] = [0.099, 0.086, 0.07]
    assert np.isfinite(rgb).all()
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = np.clip(rgb, 0.004, 1)
    image = bpy.data.images.new("Rack " + key, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new("Rack " + key)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = {
        "Spring": 0.32,
        "Steel": 0.56,
        "Snow": 0.907,
        "Rubber": 0.64,
        "Strap": 0.702,
    }.get(key, 0.428)
    bsdf.inputs["Metallic"].default_value = {"Steel": 0.395, "Spring": 0.772, "Core": 0.224}.get(key, 0)
    return mat
