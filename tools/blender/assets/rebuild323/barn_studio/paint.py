"""Portable paint, using the Alpine kit's existing CC0 plank and granite scans.

The four log strips are arranged along V. Keep the palette identical across
tiers so more expensive geometry can use the same image bytes.
"""

import math
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

atlas = Image.open(Path("src/client/assets/textures/alpine.jpg")).convert("RGB")


def crop(box, w, h):
    return (
        np.asarray(
            atlas.crop(tuple(i * 2 for i in box)).resize((w, h), Image.Resampling.LANCZOS), np.float32
        )[::-1]
        / 255.0
    )


def paint(key):
    w, h = {
        "Timber": (1024, 256),
        "Roundwood": (1536, 768),
        "Planks": (512, 512),
        "Stone": (1024, 512),
        "Glass": (384, 384),
        "Cut": (384, 384),
        "Snow": (512, 512),
        "Ice": (128, 128),
        "Iron": (128, 128),
    }[key]
    rng = np.random.default_rng(303 + sum(map(ord, key)))
    v, u = np.mgrid[:h, :w].astype(np.float32)
    u /= w
    v /= h

    def noise(nx, ny=None):
        ny = ny or nx
        cells = rng.standard_normal((ny + 1, nx + 1), dtype=np.float32)
        cells[-1] = cells[0]
        cells[:, -1] = cells[:, 0]
        x, y = nx * u, ny * v
        i, j = x.astype(np.int32), y.astype(np.int32)
        x -= i
        y -= j
        return (cells[j, i] * (1 - x) + cells[j, i + 1] * x) * (1 - y) + (
            cells[j + 1, i] * (1 - x) + cells[j + 1, i + 1] * x
        ) * y

    grit = rng.standard_normal(u.shape, dtype=np.float32)
    cloud = 0.47 * noise(6) + 0.3 * noise(12) + 0.21 * noise(24) + 0.18 * noise(47) + 0.13 * noise(94)
    if key == "Timber":
        # Keep long fibres uninterrupted. Old age-darkened timber, a little
        # grey on the sunny crowns with sharp checks in the weathering.
        strips = []
        for j, (y0, y1) in enumerate(((900, 956), (836, 860), (804, 828), (868, 892))):
            section = crop((6, y0, 1018, y1), w, h // 4)
            luma = section @ np.float32([0.25, 0.58, 0.17])
            tint = np.float32(
                [[0.396, 0.303, 0.239], [0.431, 0.338, 0.265], [0.377, 0.285, 0.228], [0.189, 0.137, 0.109]][
                    j
                ]
            )
            strips.append((luma / luma.mean())[:, :, None] ** 0.66 * tint)
        rgb = np.vstack(strips)
        phase = (v * 4) % 1
        streak = 0.042 * noise(16, 240) + 0.045 * noise(7, 95) + 0.026 * grit + 0.063 * cloud
        rgb *= (1 + streak - 0.26 * abs(phase - 0.5) ** 2)[:, :, None]
        dark = np.abs(np.sin(v * 158 + noise(3, 11) * 0.22)) < 0.029
        rgb *= 1 - 0.51 * (dark & (noise(8, 23) > 0.14))[:, :, None]
        # Tapered dark heart checks and occasional amber knot whorls.
        for i in range(13):
            x, y = u - rng.uniform(0.04, 0.96), v - rng.uniform(0.02, 0.98)
            r = np.hypot(x * 99, y * 66) + 0.09 * noise(17, 48)
            rgb *= (1 - 0.64 * np.exp(-3 * r * r) + 0.22 * np.sin(11 * r) * np.exp(-0.46 * r * r))[:, :, None]
    elif key == "Roundwood":
        # Circumferential UVs keep the checked crowns and shaded joints in
        # register on every log. The upper set compensates for deep gable shade.
        course = (v * 8).astype(np.int32)
        t = (v * 8) % 1 - 0.5
        fibre = noise(19, 341)
        warp = 0.016 * noise(28, 54) + 0.0041 * fibre
        # Tangled fibres flow around the knots, tapering off along each trunk.
        knots = np.zeros_like(t)
        for j in range(8):
            for i in range(2 + int(j % 3 == 1)):
                x = (u - (0.135 + 0.359 * i + rng.uniform(-0.114, 0.123))) * rng.uniform(55, 96)
                y = (t - rng.uniform(-0.102, 0.084)) * 22
                r2 = x * x + y * y
                near = course == j
                warp += near * 0.125 * y * np.exp(-0.38 * x * x - 0.134 * y * y)
                knots += near * (
                    0.68 * np.exp(-2.2 * r2) + 0.23 * np.cos(13 * np.sqrt(r2)) * np.exp(-0.28 * r2)
                )
        y = t + warp
        lines = np.sin(y * 124 + 0.22 * fibre + 1.8 * noise(5, 26))
        base = np.float32([0.379, 0.401, 0.362, 0.344, 0.446, 0.484, 0.438, 0.412])[course]
        grain = (
            0.143 * noise(21, 219)
            + 0.094 * noise(64, 261)
            + 0.152 * grit
            + 0.071 * lines
            + 0.079 * cloud
            + 0.1 * fibre
        )
        crown = np.exp(-(((t + 0.024) * 8.2) ** 2))
        check = np.abs(t + 0.004 + 0.46 * warp + 0.023 * noise(6, 14)) < 0.008 + 0.004 * fibre
        heart = np.clip(0.58 + noise(8, 18) * 0.57, 0, 1) * check
        sap = np.exp(-(((y + 0.028 + noise(7, 21) * 0.012) * 79) ** 2))
        fissure = (lines < -0.884) & (noise(28, 87) > 0.5)
        shade = 0.528 + 0.872 * crown - 0.116 * np.clip((np.abs(t) - 0.136) * 16, 0, 1)
        value = base * (
            shade
            + grain
            - 0.76 * heart
            - 0.441 * fissure
            - knots
            + 0.315 * sap * np.clip(0.073 + 0.97 * noise(11, 59), 0, 1.3)
        )
        silver = np.clip(noise(26, 232) * 0.125 + 0.072 * cloud + 0.064 * grit + 0.068, 0, 0.34)
        rgb = value[:, :, None] * [1.0, 0.767, 0.551]
        rgb[:, :, 1] += silver * 0.065 + sap * 0.018
        rgb[:, :, 2] += silver * 0.251 + 0.006 - sap * 0.028
    elif key == "Planks":
        # Six quarter-sawn door boards. Let old varnish remain in the grooves
        # beside each plank, with bare pale fibres along the exposed ridges.
        section = crop((6, 900, 1018, 956), h, w).mean(2).T
        side = (u * 6) % 1
        d = np.minimum(side, 1 - side)
        grain = 0.057 * noise(180, 8) + 0.029 * noise(74, 8) + 0.024 * cloud + 0.047 * grit
        strip = np.float32([0.462, 0.414, 0.447, 0.431, 0.484, 0.426])[(u * 6).astype(int)]
        c = strip - 0.034 + grain + 0.291 * (section - section.mean())
        c *= 0.526 + 0.474 * np.clip(d * 12, 0, 1)
        c += 0.117 * np.exp(-(((d - 0.079) * 28) ** 2))
        rgb = c[:, :, None] * [1, 0.84, 0.734]
        frozen = v < np.clip(0.016 + 0.029 * noise(21, 6) + 0.023 * grit, 0, 0.112)
        rgb[frozen] = np.array([0.79, 0.814, 0.878]) * (1 + 0.116 * grit[frozen, None])
    elif key == "Cut":
        dx = (u - 0.506) * 1.037
        dy = v - 0.484
        a = np.arctan2(dy, dx)
        r = np.hypot(dx, dy) + cloud * 0.006 + 0.009 * np.sin(a * 4)
        c = 1 + 0.205 * np.cos(r * 96) + 0.068 * np.sin(r * 115) + 0.38 * cloud + 0.223 * grit
        for i, angle in enumerate((0.13, 1.23, 2.87, 4.2, 5.54)):
            delta = abs(np.sin((a - angle) / 2))
            crack = delta < 0.041 + 0.018 * cloud + 0.035 * r
            c -= 0.72 * (crack & (r > [0.122, 0.346, 0.212, 0.31, 0.25][i]))
        c *= 1 - 0.39 * np.clip((r - 0.377) * 15, 0, 1)
        rgb = c[:, :, None] * [0.346, 0.264, 0.198]
    elif key == "Stone":
        # Jittered fieldstones with chipped rims, occluded joints and face grain.
        # Lower half of this sheet is uncut granite for stairs and relief blocks.
        rgb = crop((9, 205, 499, 379), w, h)
        grain = (rgb.mean(2) / 0.5) ** 0.64
        x = u * 18.0 + 0.128 * cloud + 0.032 * grit
        y = v * 5.85 + 0.127 * cloud + 0.024 * grit
        d0 = np.full_like(u, 99)
        d1 = d0.copy()
        tone = np.zeros_like(u)
        for j in range(2, 8):
            for i in range(-1, 20):
                cx = i + 0.49 * (j % 2) + 0.29 * math.sin((i % 18) * 13 + j * 127)
                cy = j + 0.182 * math.cos((i % 18) * 15 + j * 57)
                dx, dy = abs(x - cx), abs(y - cy)
                dist = np.hypot(dx, dy) * 0.46 + np.maximum(dx, dy) * 0.54
                choose = dist < d0
                d1 = np.minimum(d1, np.maximum(d0, dist))
                d0 = np.minimum(d0, dist)
                tone[choose] = 0.101 * math.cos((i % 18) * 16 + j * 88)
        edge = d1 - d0
        bevel = np.clip(edge * 5.4, 0, 1)
        gy, gx = np.gradient(bevel)
        grad = 1.14 * gy - 0.32 * gx
        # Pale upward-facing stone shoulders and cool occlusion under the
        # broken arrises give individual blocks a distinct catch light.
        shoulder = np.exp(-((edge - 0.147) * 9) ** 2)
        c = (0.423 + tone + 0.147 * grit + 0.118 * cloud) * grain
        c *= 0.358 + 0.642 * bevel - 0.85 * grad + 0.051 * shoulder
        c[edge < 0.046] *= 0.77
        c[v < 0.47] = ((0.454 + 0.128 * cloud + 0.112 * grit) * grain)[v < 0.47]
        rgb = c[:, :, None] * [1.055, 1.0, 0.944]
        rgb[:, :, 0] += tone * 0.174
        rgb[:, :, 2] -= tone * 0.291
    elif key == "Glass":
        sky = 0.112 + 0.306 * v + 0.082 * cloud + 0.024 * noise(8, 29)
        for i in range(16):
            x, height = rng.uniform(0.01, 0.99), rng.uniform(0.17, 0.97)
            stem = np.abs(u - x) < 0.003
            crown = (np.abs(u - x) < (height - v) * (0.148 + 0.08 * noise(11, 77))) & (v < height)
            sky[(stem & (v < height)) | crown] *= rng.uniform(0.35, 0.57)
        sky += np.exp(-(((v - u * 0.42 - 0.48) * 13) ** 2)) * 0.045
        rgb = sky[:, :, None] * [0.71, 0.838, 1.0]
    elif key == "Snow":
        rgb = (
            crop((268, 391, 625, 514), w, h)
            * (1.043 + 0.145 * cloud + 0.092 * grit)[:, :, None]
            * [0.951, 1.023, 1.207]
        )
    elif key == "Ice":
        rgb = (0.854 + 0.123 * noise(24, 4) + 0.08 * cloud)[:, :, None] * [0.875, 0.933, 1.12]
    else:
        rgb = (0.166 + 0.023 * cloud + 0.028 * grit)[:, :, None] * [0.98, 1, 1.05]
    assert np.isfinite(rgb).all()
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = np.clip(rgb, 0.006, 1)
    img = bpy.data.images.new("Barn " + key, w, h, alpha=False)
    img.pixels.foreach_set(pixels.ravel())
    img.pack()
    material = bpy.data.materials.new("Barn " + key)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = img
    texture.location = (-360, 200)
    material.node_tree.links.new(texture.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = {
        "Iron": 0.42,
        "Glass": 0.23,
        "Ice": 0.28,
        "Roundwood": 0.784,
        "Planks": 0.818,
        "Timber": 0.72,
    }.get(key, 0.846)
    bsdf.inputs["Metallic"].default_value = 0.42 if key == "Iron" else 0
    return material
