"""UV finishes for the launch shelter, baked from the Alpine larch scans and procedural wear."""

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


palette.update(
    {
        "frame": ("542f21", "grain"),
        "post": ("664432", "grain"),
        "amber": ("fd9c29", "paint"),
        "gate": ("99292b", "paint"),
        "flag": ("eedfcd", "paint"),
        "door": ("a82d25", "grain"),
        "internal": ("243031", "boards"),
        "glass": ("28394f", "glass"),
        "plain": ("332822", "boards"),
        "steel": ("646562", "steel"),
        "rivet": ("c4c4be", "steel"),
        "hinge": ("514844", "steel"),
        "canvas": ("3a342b", "weave"),
        "foots": ("393331", "rock"),
        "dial": ("eee6db", "paint"),
        "launch": ("b5a698", "grain"),
        "weather": ("4c3629", "grain"),
    }
)
old_finish = finish_paint
old_texture = texture


def finish_paint(px, kind, key, u, v, clouds, noise, grit, R):
    old_finish(px, kind, key, u, v, clouds, noise, grit, R)
    rgb = px[:, :, :3]
    if kind == "grain" or kind == "paint":
        scratch = 0.31 * noise(6, 89) + 0.47 * grit + 0.38 * clouds
        mix = np.clip((scratch - 1.09) * 1.34, 0, 0.72)[:, :, None]
        rgb[:] = rgb * (1 - mix) + mix * [0.72, 0.521, 0.312]
    if key == "dial":
        x, y = (u - 0.5) * 2, (v - 0.5) * 2
        d = np.hypot(x, y)
        a = np.arctan2(y, x)
        ticks = (abs(np.sin(a * 6)) < 0.128) & (d > 0.745) & (d < 0.916)
        rgb[:] = (0.774 + 0.029 * clouds + 0.033 * grit - 0.32 * np.power(d, 7))[:, :, None] * [
            1,
            0.978,
            0.923,
        ]
        rgb[ticks] = [0.09, 0.08, 0.068]
    if kind == "steel":
        rgb *= np.maximum(0.42, 1 + 0.12 * grit + 0.073 * noise(11, 121) + 0.086 * clouds)[:, :, None]
        rust = np.clip((0.4 * grit + 0.73 * clouds - 1.03) * 2, 0, 0.8)[:, :, None]
        rgb[:] = rgb * (1 - rust) + rust * [0.31, 0.173, 0.106]
    if kind == "snow":
        rgb[:] = (1.038 + 0.054 * clouds + 0.071 * grit + 0.048 * noise(30, 34))[:, :, None] * [
            0.979,
            0.988,
            1.049,
        ]
    if key == "glass":
        rgb *= np.array([0.786, 0.696, 0.542])
        frost = np.clip(0.22 - v + 0.146 * clouds + 0.053 * grit, 0, 0.26)[:, :, None]
        rgb[:] += frost * [0.47, 0.55, 0.61]
    np.clip(rgb, 0.009, 1, out=rgb)


def texture(key):
    if key not in ("launch", "weather"):
        return old_texture(key)
    n = 9 if key == "launch" else 10
    w, h = 1024, n * 96
    f = Field(w, h, 516 + n)
    u, v = f.u, f.v
    lane = (v * n).astype("i")
    t = (v * n) % 1
    cloud = (
        0.59 * f.noise(6, 7) + 0.3 * f.noise(17, 18) + 0.21 * f.noise(46, 64) + 0.12 * f.noise(131, 164)
    )
    grit = f.grain
    strips = []
    for j in range(n):
        start = [804, 826, 852, 879, 905, 828, 840, 892, 918, 929][j]
        strip = f.scan((7, start, 1019, start + 25))[::n]
        if j % 2:
            strip = strip[:, ::-1]
        strips.append(strip / strip.mean())
    scan = np.vstack(strips)
    fibres = 0.047 * f.noise(29, 470) + 0.037 * f.noise(12, 206) + 0.034 * grit
    gap = np.minimum(t, 1 - t)
    check = (np.abs(np.sin(53 * t + 0.43 * cloud)) < 0.047) & (f.noise(6, 121) > 0.15)
    if key == "launch":
        # Wax, snow and gravel polish two ski paths over the transverse boards.
        ice = np.exp(-np.square((np.abs(u - 0.5) - 0.142) * 9.2))
        slashes = np.zeros_like(u)
        for i in range(38):
            x = 0.5 + f.rng.choice([-1, 1]) * f.rng.uniform(0.041, 0.33)
            path = u - x + v * f.rng.uniform(-0.05, 0.05) + 0.00068 * cloud
            slashes += np.exp(-np.square(path * f.rng.uniform(397, 964))) * f.rng.uniform(-0.265, 0.319)
        c = 0.625 * scan**0.33 + 0.039 * cloud + 0.85 * fibres - 0.079 * check
        c += 0.095 * ice + 0.046 * f.noise(297, 6) + 0.83 * slashes
        c *= 0.62 + 0.38 * np.clip(gap * 22, 0, 1)
        rgb = c[:, :, None] * [1.056, 0.935, 0.832] + 0.048
    else:
        chips = 0.76 * f.noise(8, 57) + 0.43 * f.noise(46, 220) + 0.29 * grit + 0.26 * cloud
        worn = np.clip((chips + 0.274 * scan - 0.6) * 1.63, 0, 1)
        c = (0.282 + 0.048 * cloud + 0.036 * grit + 0.84 * fibres - 0.118 * check) * scan**0.58
        rgb = c[:, :, None] * [0.987, 0.719, 0.581] + worn[:, :, None] * [0.286, 0.146, 0.057]
        rgb *= np.float32([0.98, 0.913, 1.07, 0.931, 1, 0.909, 1.013, 0.913, 1.061, 0.936])[lane, None]
        rgb *= (0.64 + 0.36 * np.minimum(1, 5 * (1 - t)))[:, :, None]
        rgb += 0.067 * np.exp(-np.square((t - 0.067) * 38))[:, :, None]
    px = np.ones((h, w, 4), dtype="f")
    px[:, :, :3] = np.clip(rgb, 0.018, 1)
    image = bpy.data.images.new("Starter • " + key, w, h, alpha=False)
    image.pixels.foreach_set(px.ravel())
    image.pack()
    mat = bpy.data.materials.new("Starter • " + key)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.81
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.location = (-340, 180)
    tex.image = image
    mat.node_tree.links.new(tex.outputs[0], bsdf.inputs["Base Color"])
    return mat
