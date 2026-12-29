"""Evergreen shoot cutouts painted in branch coordinates, with eight variants.

Each pendulous comb has an exposed woody spine along its upper edge. The
lighter fans spread over the branch fork, carrying narrow ridges of snow.
"""

from math import cos, pi, sin
from random import Random

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BARK, LEAF = materials = ("Spruce bark", "Spruce sprays")
PW, PH = 384, 192
NX, NY = 2, 4


def feather(index):
    comb = index % 4 < 2
    loaded = index >= 4
    random = Random(811976 + index * 919)
    rr = random.uniform
    n = 2
    img = Image.new("RGBA", (n * PW, n * PH))
    draw = ImageDraw.Draw(img)
    dust = Image.new("L", img.size)
    snow = ImageDraw.Draw(dust)

    def color(base, value):
        return tuple(min(255, max(0, round(c * value))) for c in base) + (255,)

    def line(a, b, w, col):
        draw.line((a.real * n, a.imag * n, b.real * n, b.imag * n), fill=col, width=max(1, round(w * n)))

    def fleck(p, r):
        snow.ellipse(
            ((p.real - r) * n, (p.imag - r * 0.81) * n, (p.real + r) * n, (p.imag + r * 0.81) * n), fill=255
        )

    def accumulation(a, b, w, run):
        for j in range(31):
            t = j / 30
            q = a + (b - a) * t * run
            fleck(q, w * (0.64 + 0.35 * cos(pi * t * 0.81)) * rr(0.77, 1.23))

    def needles(a, b, light, scale):
        d = b - a
        heading = d / abs(d)
        stem = (85, 60, 37)
        green = ((75, 87, 64), (83, 94, 76), (96, 103, 74), (90, 93, 77))[index % 4]
        line(a, b, 4.3 * scale, color(stem, light * 0.81))
        count = max(11, round(abs(d) * 0.87))
        for i in range(count):
            t = (i + 0.24) / count
            c = a + t * d
            for sign in (-1, 1):
                tilt = rr(0.36, 1.40) * sign
                side = complex(cos(tilt), sin(tilt))
                reach = rr(5.8, 11.3) * scale * (1 - 0.27 * t)
                v = heading * side * reach
                hue = light * rr(0.72, 1.23) * (0.8 + 0.31 * t)
                line(c, c + v * 0.55, 2.93 * scale, color(green, hue * 0.71))
                line(c + v * 0.52, c + v, 1.86 * scale, color(green, hue * 1.28))
        line(b, b + heading * rr(2, 5), 3, color((118, 89, 44), light))

    def shoot(a, b, tone):
        # A recurved tip with small side forks, much denser near the end.
        d = b - a
        line(a, b, 5.1, color((69, 54, 37), tone))
        for i in range(5):
            t = (i + rr(0.12, 0.45)) / 6
            c = a + t * d
            tip = c + d * complex(rr(0.176, 0.355), (-1) ** i * rr(0.12, 0.205))
            needles(c, tip, rr(0.86, 1.16) * tone, rr(0.83, 1.15))
        needles(a + d * 0.46, b, tone * 1.17, 1.04)

    height = 141 if comb else 96
    phase = rr(0, 6.28)

    def spine(t):
        return complex(4 + 359 * t, height + 6 * sin(t * pi) * sin(t * 7 + phase))

    for k in range(24):
        line(spine(k / 24), spine((k + 1) / 24), 9 - 6 * k / 24, color((78, 58, 41), rr(0.85, 1.14)))
    count = 11 if comb else 15
    for k in range(count):
        t = 0.087 + (k + rr(-0.21, 0.19)) * 0.77 / count
        a = spine(t)
        if comb:
            down = rr(79, 136) * (1 - 0.29 * t)
            b = a + complex(rr(16, 51), -down)
            tone = rr(0.73, 1.01)
            if k % 2 == 0:
                needles(a, a + complex(rr(24, 47), rr(10, 26)), 1.09, 0.86)
        else:
            sign = (-1) ** k
            b = a + complex(rr(48, 114), sign * rr(47, 87) * (1 - 0.17 * t))
            tone = rr(0.81, 1.09)
        b = complex(min(361, b.real), max(22, min(170, b.imag)))
        shoot(a, b, tone)
        if loaded and k % 5 != 1:
            accumulation(a + 6j, b, rr(7, 12), rr(0.055, 0.23) if comb else rr(0.218, 0.706))
    needles(spine(0.78), spine(0.993), 1.23, 1.11)
    if loaded:
        for t in [0.096, 0.29, 0.504, 0.649]:
            if rr(0, 1) > 0.84:
                continue
            accumulation(spine(t) + 7j, spine(t + rr(0.15, 0.3)) + 5j, rr(10, 16), 1)
        px = np.asarray(img).copy()
        rng = np.random.default_rng(363 + index)

        def blur(r):
            return np.asarray(dust.filter(ImageFilter.GaussianBlur(r * n)), np.float32) / 255

        body = blur(8)
        d = blur(1.63) + rng.normal(0, 0.106, body.shape)
        py = np.gradient(body, axis=0)
        light = 0.911 + 0.24 * body - 5 * py + 0.041 * rng.normal(size=body.shape)
        mask = (d > 0.44) & (body > 0.2)
        px[mask, :3] = np.clip(light[mask, None] * [238, 244, 255], 30, 255)
        px[mask, 3] = 255
        img = Image.fromarray(px)
    return img.resize((PW, PH), Image.Resampling.LANCZOS)


def cutouts():
    atlas = Image.new("RGBA", (PW * NX, PH * NY))
    for index in range(NX * NY):
        atlas.paste(feather(index), (index % NX * PW, index // NX * PH))
    rgba = np.array(atlas, dtype=np.float32) / 255

    rgb = rgba[:, :, :3]
    # Colour dilation keeps transparent edges green after mip filtering.
    for i in range(3):
        valid = rgb.max(axis=2) > 0.02
        for axis in (0, 1):
            for k in (-1, 1):
                blank = (~valid) & np.roll(valid, k, axis=axis)
                rgb[blank] = np.roll(rgb, k, axis=axis)[blank]
    rgb[rgb.max(axis=2) < 0.02] = [0.327, 0.362, 0.278]
    return rgba


def lenticels():
    """Split scaly cambium with grey faces, irregular russet underbark and fine checking."""
    width, height = 256, 512
    v, u = np.mgrid[:height, :width]
    u = u / width
    v = v / height
    rng = np.random.default_rng(241)

    def noise(w, h):
        g = rng.standard_normal((h, w))
        x = u * w
        y = v * h
        i = x.astype(int)
        j = y.astype(int)
        x -= i
        y -= j
        return ((1 - x) * g[j, i] + x * g[j, (i + 1) % w]) * (1 - y) + (
            (1 - x) * g[(j + 1) % h, i] + x * g[(j + 1) % h, (i + 1) % w]
        ) * y

    grit = rng.standard_normal(u.shape)
    coarse = noise(5, 6) * 0.47 + noise(14, 15) * 0.38 + noise(46, 53) * 0.26 + noise(118, 163) * 0.17

    # Irregular cell boundaries describe overlapping bark plates.
    def cracks(du, dv):
        x = du * (u + 0.022 * coarse + 0.009 * noise(49, 86))
        y = dv * (v + 0.008 * coarse + 0.003 * noise(62, 89))
        i = np.floor(x).astype(int)
        j = np.floor(y).astype(int)
        seed = rng.uniform(0.06, 0.94, (dv, du, 3))
        first = np.ones_like(u) * 100
        second = first.copy()
        tone = np.zeros_like(u)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                a = i + di
                b = j + dj
                off = seed[b % dv, a % du]
                dist = (x - a - off[:, :, 0]) ** 2 + (y - b - off[:, :, 1]) ** 2
                tone = np.where(dist < first, off[:, :, 2], tone)
                second = np.minimum(second, np.maximum(first, dist))
                first = np.minimum(dist, first)
        return np.sqrt(second) - np.sqrt(first), tone

    d, t = cracks(13, 11)
    fine, _ = cracks(36, 28)
    k = 0.99 + 0.22 * coarse + 0.12 * grit + 0.22 * (t - 0.5) + 0.113 * noise(87, 39)
    rgb = k[:, :, None] * [0.311, 0.263, 0.206]

    def blend(col, mask):
        a = np.clip(mask, 0, 1)[:, :, None]
        rgb[:] = rgb * (1 - a) + a * col

    blend([0.511, 0.294, 0.153], np.clip(0.68 - t, 0, 0.7) * 1.33)
    blend([0.555, 0.523, 0.475], (grit + coarse > 0.27) * 0.49)
    blend([0.831, 0.711, 0.588], np.exp(-(((d - 0.128) / 0.038) ** 2)) * 0.45)
    blend([0.15, 0.092, 0.058], np.clip((0.159 - d) * 8, 0, 0.89))
    blend([0.201, 0.18, 0.169], (fine < 0.044) * 0.39)
    rgba = np.ones((height, width, 4), np.float32)
    rgba[:, :, :3] = np.clip(rgb * [0.773, 0.866, 0.879], 0, 1)
    return rgba


def paint(key):
    leaves = key == LEAF
    pixels = cutouts() if leaves else lenticels()
    height, width = pixels.shape[:2]
    image = bpy.data.images.new(key, width, height, alpha=leaves)
    image.alpha_mode = "STRAIGHT"
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    mat = bpy.data.materials.new(key)
    mat.use_nodes = True
    mat.use_backface_culling = False
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bs = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-590, 190)
    links.new(tex.outputs[0], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.89
    if leaves:
        clip = nodes.new("ShaderNodeMath")
        clip.operation = "GREATER_THAN"
        clip.inputs[1].default_value = 0.397
        clip.location = (-288, -171)
        links.new(tex.outputs[1], clip.inputs[0])
        links.new(clip.outputs[0], bs.inputs["Alpha"])
        bs.inputs["Specular IOR Level"].default_value = 0.115
    return mat
