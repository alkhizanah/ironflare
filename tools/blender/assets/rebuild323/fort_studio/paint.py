"""Snow albedos in display RGB. All relief is generated locally.

The face atlas has eight independent patches of tamped snow and their broken
contact lines. The packed floor and freshly shovelled crowns have no joints.
"""

import bpy
import numpy as np
from PIL import Image


def paint(name):
    w, h = {"Tamped": (1024, 1024), "Powder": (512, 512), "Bank": (384, 384), "Floor": (384, 384)}[name]
    rng = np.random.default_rng(1811 + sum(map(ord, name)))
    v, u = np.mgrid[:h, :w].astype(np.float32)
    v = (v + 0.5) / h
    u = (u + 0.5) / w

    def noise(unit, stretch=1):
        nx, ny = max(2, round(w / unit / stretch)), max(2, round(h / unit))
        patch = rng.standard_normal((ny, nx), dtype=np.float32)
        return np.asarray(Image.fromarray(patch).resize((w, h), Image.Resampling.BICUBIC))

    far = noise(75)
    clumps = noise(19)
    rubble = noise(6)
    granules = noise(2)
    grit = noise(1)
    # Model packed ice with shallow depressions, loose raised clumps and
    # granular contact shading. Scrapes cut through the fine top layer.
    a = 0.86 * clumps + 0.69 * rubble + 0.53 * granules + 0.46 * far
    ice = np.clip((a - 0.427) * 1.21, 0, 1)
    height = 1.69 * clumps + 0.677 * rubble + 0.341 * granules + ice * 1.21
    dy, dx = np.gradient(height)
    rel = np.clip(-0.103 * dx + 0.137 * dy, -0.27, 0.29)
    broken = 0.067 * grit + 0.026 * rubble + 0.017 * clumps + 0.018 * far
    if name == "Tamped":
        x, y = (u * 2) % 1, (v * 4) % 1
        worn = 0.004 * granules + 0.007 * rubble + 0.016 * clumps + 0.011 * far
        side = np.minimum(x, 1 - x) + worn
        lower = y + 0.019 * rubble + 0.009 * granules + 0.023 * clumps
        top = 1 - y + 0.019 * rubble - 0.013 * clumps
        joint = np.exp(-np.maximum(side - 0.009, 0) * 29)
        foot = np.exp(-np.maximum(lower - 0.018, 0) * 9)
        lip = np.exp(-np.maximum(top - 0.005, 0) * 18)
        # A broken line of snow granules is pressed into the deeper seams.
        packed = 0.053 * joint + 0.081 * foot - 0.029 * lip
        chips = np.clip((1.12 * rubble + 0.732 * granules + 0.3 * clumps - 1.28), 0, 1)
        scrape = noise(5, 7)
        value = (
            # Two variants each of cut ends, exposed outer faces, bright
            # powder packed around the sill, and shaded interior blocks.
            np.float32([0.48, 0.513, 0.567, 0.581, 0.65, 0.672, 0.566, 0.576])[
                (4 * v).astype(int) * 2 + (u >= 0.5)
            ]
            + 0.55 * broken
            + 0.862 * rel
            + 0.014 * scrape
            + 0.021 * ice
            - packed * 1.86
            + 0.135 * chips * (joint + foot + 0.48 * lip)
            + 0.052 * y
        )
        rgb = value[:, :, None] * [0.917, 0.962, 1.048]
        rgb[:, :, 0] -= 0.018 * joint + 0.015 * foot
        rgb[:, :, 2] += 0.028 * foot
    else:
        tone = {"Bank": 0.778, "Powder": 0.881, "Floor": 0.714}[name]
        relief = {"Bank": 0.75, "Powder": 0.93, "Floor": 0.65}[name]
        value = tone + (broken + rel) * relief + 0.022 * ice
        if name == "Powder":
            d = np.minimum(u, 1 - u) + 0.008 * clumps + 0.006 * rubble
            value -= 0.104 * np.exp(-np.maximum(0, d - 0.011) * 44)
        if name == "Floor":
            value += 0.043 * noise(14, 4) - 0.026 * noise(62)
        rgb = value[:, :, None] * [0.906, 0.967, 1.086]
    assert np.isfinite(rgb).all()
    pixels = np.ones((h, w, 4), np.float32)
    pixels[:, :, :3] = np.clip(rgb, 0.004, 1)
    image = bpy.data.images.new("Fort " + name, w, h, alpha=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new("Fort " + name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-340, 260)
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = {"Tamped": 0.818, "Powder": 0.94, "Bank": 0.908, "Floor": 0.736}[
        name
    ]
    return mat
