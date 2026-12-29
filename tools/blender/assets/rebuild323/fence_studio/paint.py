"""Sawn fir upright atlas, split rails, winter coating and oxidized fittings.

Each upright has its own strip. Warm heartwood wears to silver along the
exposed fibres. The occasional long check follows the grain past the knots.
"""

import bpy
import numpy as np
from PIL import Image

heights = (1.509, 1.498, 1.494, 1.481, 1.461, 1.447, 1.454, 1.432, 1.454, 1.464, 1.456)
bottoms = tuple(0.054 + 0.013 * np.sin(i * 11.622) for i in range(11))


def paint(key):
    w, h = {
        "Pales": (1024, 768),
        "Rails": (1024, 192),
        "Cut": (128, 128),
        "Iron": (128, 128),
        "Snow": (256, 256),
    }[key]
    rng = np.random.default_rng(1403 + sum(map(ord, key)))
    v, u = np.mgrid[:h, :w].astype(np.float32)
    u = (u + 0.5) / w
    v = (v + 0.5) / h

    def noise(a, b=None):
        field = rng.standard_normal((b or a, a), dtype=np.float32)
        return np.asarray(Image.fromarray(field).resize((w, h), Image.Resampling.BICUBIC))

    def color(c, value):
        return np.float32(c) * value[:, :, None]

    grit = noise(w, h)
    cloud = noise(w // 25, h // 25)
    if key == "Pales":
        lane = (16 * u).astype(int)
        x = u * 16 - lane
        edge = np.minimum(x, 1 - x)
        # Sweep fibres around knot centres before cutting the darker checks.
        y = v - (0.479 + 0.296 * np.sin(lane * 11.311))
        a = x - (0.42 + 0.177 * np.sin(lane * 12.32))
        radius = np.hypot(a * 7, y * 78)
        fibre = x + 0.084 * a * np.exp(-(radius**2) * 0.14) + 0.011 * noise(42, 12) + 0.028 * noise(19, 4)
        knot = np.exp(-(radius**2) * 0.68) * (0.226 + 0.136 * np.sin(radius * 15))
        age = noise(85, 6)
        shade = np.float32(
            [
                0.41,
                0.409,
                0.375,
                0.364,
                0.397,
                0.38,
                0.387,
                0.378,
                0.382,
                0.372,
                0.391,
                0.373,
                0.378,
                0.374,
                0.387,
                0.426,
            ]
        )[lane]
        shade += np.where(lane >= 13, 0.079, np.where(lane < 2, -0.035, -0.023))
        raw = 0.049 * noise(536, 63) + 0.042 * noise(176, 14) + 0.028 * cloud + 0.064 * grit
        raw += 0.029 * np.sin(fibre * 110 + noise(13, 12))
        crack = np.abs(fibre - (0.5 + 0.34 * np.cos(lane * 8.23)))
        raw -= 0.223 * (crack < 0.027 + 0.011 * age) * np.clip(0.58 + noise(22, 7), 0, 1)
        raw += 0.085 * np.exp(-(((crack - 0.037) * 64) ** 2))
        c = shade + raw - knot - 0.058 * np.exp(-v * 8)
        c *= 1 - 0.286 * np.exp(-edge * 24)
        c += 0.134 * np.exp(-(((edge - 0.076) * 28) ** 2))
        c -= 0.061 * np.exp(-(1 - v) * 92)
        rgb = color([1.035, 0.912, 0.799], c)
        gray = color([0.993, 0.967, 0.957], c + 0.014)
        silver = np.clip(0.560 + 0.208 * age + 0.184 * noise(215, 27) + 0.055 * grit, 0.038, 0.924)
        silver[lane >= 13] *= 0.12
        silver[lane < 2] = np.clip(silver[lane < 2] + 0.128, 0, 1)
        rgb = rgb + (gray - rgb) * silver[:, :, None]
        rgb[lane >= 13] *= [1.069, 0.951, 0.828]
        rgb[:, :, 2] -= 0.010
        # Residual frost breaks the edge under the two thicker post caps.
        lip = 0.987 + 0.005 * noise(56, 31) + 0.003 * grit + 0.002 * cloud
        dust = np.clip((v - lip) * 212, 0, 1) * (lane < 2)
        rgb += (np.array([0.87, 0.89, 0.94]) - rgb) * dust[:, :, None]
        # Nail shanks peened through the back. Their front counterparts are
        # concealed by the rails, which have raised dark iron heads.
        picket = np.clip(lane - 2, 0, 10)
        plank_h = np.array(heights)[picket]
        bottom = np.array(bottoms)[picket]
        z = (v - 0.006) / 0.988 * (plank_h - bottom) + bottom
        for target in (0.5993, 1.1193):
            r = np.hypot((x - 0.5) * 0.099, z - target)
            on = (lane >= 2) & (lane < 13)
            rgb[on] *= 1 - 0.52 * np.exp(-((r[on] / 0.012) ** 2))[:, None]
            rgb[on & (r < 0.0055)] = [0.208, 0.176, 0.15]
            rgb[on & (r < 0.0032)] = [0.448, 0.429, 0.389]
    elif key == "Rails":
        t = (v * 2) % 1
        edge = np.minimum(t, 1 - t)
        radius = np.hypot((u - 0.628 + 0.334 * (v > 0.5)) * 57, (t - 0.619) * 5)
        warp = t + 0.31 * (t - 0.619) * np.exp(-radius * 1.49) + 0.021 * noise(5, 6)
        c = 0.425 + 0.066 * grit + 0.085 * noise(11, 99) + 0.037 * noise(24, 182) + 0.033 * cloud
        c += 0.031 * np.sin(warp * 84 + 0.492 * noise(12, 29))
        c -= np.exp(-(radius**2) * 0.8) * (0.225 + 0.105 * np.sin(radius * 13))
        c *= 0.722 + 0.278 * np.clip(edge * 13, 0, 1)
        c += 0.065 * np.exp(-(((edge - 0.107) * 38) ** 2))
        c -= 0.188 * ((abs(warp - 0.27) < 0.013) & (noise(9, 5) > 0.4))
        # Iron tannate staining blooms directly below the nail heads.
        for pos in [-0.931, 0.931] + [(i - 5) * 0.152 for i in range(11)]:
            scale = 0.021 if abs(pos) < 0.9 else 0.04
            d = np.hypot((u - 0.5) * 2.00242 - pos, (t - 0.51) * 0.129) / scale
            c *= 1 - 0.57 * np.exp(-d * d)
        rgb = color([1, 0.621, 0.176], c)
        rgb += color([0.32, 0.61, 0.89], np.maximum(0, noise(8, 104) * 0.033))
    elif key == "Iron":
        r = np.hypot(u - 0.5, v - 0.5) * 2
        c = 0.271 + 0.029 * cloud + 0.059 * grit
        c += 0.241 * np.exp(-(((r - 0.734) * 16) ** 2)) + 0.193 * np.exp(-(((r - 0.34) * 5) ** 2))
        c -= 0.24 * np.exp(-(((r - 0.617) * 22) ** 2))
        c[r > 0.861] *= 0.421
        c += 0.232 * (v - 0.5)
        rgb = color([0.988, 0.952, 0.887], c)
        rust = (noise(24, 21) + 0.382 * cloud > 1.478) & (r > 0.43)
        rgb[rust] *= [0.91, 0.701, 0.418]
    elif key == "Cut":
        r = np.hypot(u - 0.102, v - 0.476) + 0.027 * cloud
        c = 0.372 + 0.062 * np.sin(r * 79) + 0.036 * grit + 0.046 * cloud
        rgb = color([1.062, 0.934, 0.798], c)
    else:
        c = 1.028 + 0.059 * noise(46) + 0.054 * cloud + 0.062 * grit
        rgb = color([0.98, 1.014, 1.07], c)
    assert np.isfinite(rgb).all()
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = np.clip(rgb, 0.004, 1)
    image = bpy.data.images.new("Fence " + key, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new("Fence " + key)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = {"Iron": 0.567, "Snow": 0.907, "Rails": 0.728}.get(key, 0.791)
    bsdf.inputs["Metallic"].default_value = 0.509 if key == "Iron" else 0
    return mat
