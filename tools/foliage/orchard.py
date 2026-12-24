"""Bake a strip of bark and the terminal shoots into a single tree cutout.

The strip runs the full height so that grain can wind along the branches.
The colour change across a fissure is baked from its relief. The game's
existing vertex normals handle the much larger flutes and branch collars.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

from foliage import dilate


def bark(width, species):
    rng = np.random.default_rng({"cherry": 412, "tree": 118, "maple": 902}[species])
    y, x = np.mgrid[0:256, 0:width].astype(float)

    def cloud(dx, dy):
        # Filtered noise periodic along the trunk. Include a full period of
        # padding at the ends before resampling to avoid a line at the join.
        h, w = max(2, round(256/dy)), max(2, round(width/dx))
        grid = rng.standard_normal((h, w)).astype(np.float32)
        field = Image.fromarray(np.tile(grid, (3, 1))).resize((width, 768), Image.Resampling.BICUBIC)
        return np.asarray(field)[256:512]

    age = cloud(17, 30)
    fleck = cloud(2, 2)
    grain = cloud(1, 1)
    flow = x + 2.1*cloud(14, 29) + .82*cloud(6, 9) + .28*fleck
    height = .09*cloud(5, 17) + .11*cloud(2, 10) + .07*fleck
    # Fissures break up into separate plates. Keep a lighter, lifted lip
    # alongside each dark split instead of drawing evenly spaced stripes.
    cleft = np.zeros_like(y)
    for i in range(-1, width//4+2):
        centre = i*4.0 + rng.uniform(-1.6, 1.6)
        depth = np.clip(.44 + cloud(13, 26)*.56 + .06*grain, 0, 1)
        dx = (flow - centre + .7*cloud(9, 14)) / rng.uniform(.48, 1.18)
        cleft = np.maximum(cleft, np.exp(-dx*dx)*depth)
    cleft *= 1.25 if species == 'tree' else .78
    height -= cleft
    # Torn transverse lenticels are most conspicuous on the cherry.
    scar = np.zeros_like(y)
    lip = np.zeros_like(y)
    for i in range(round(width * (2.6 if species == 'cherry' else .94))):
        cx, cy = rng.uniform(0, width), rng.uniform(0, 256)
        length = rng.uniform(1.2, 6.4)
        dx = (x - cx) / length
        distance = (y - cy + 128) % 256 - 128 - dx*rng.uniform(-.85,.85) + .19*fleck
        taper = np.maximum(0, 1 - dx*dx) * rng.uniform(.35, 1)
        scar = np.maximum(scar, taper*np.exp(-(distance/.69)**2))
        lip = np.maximum(lip, taper*np.exp(-((distance-1.05)/.89)**2))
    height += .56*lip - .69*scar
    relief = height - .63*np.roll(height, 1, 0) - .37*np.roll(height, 1, 1)
    lichen = np.clip(.84*cloud(5, 7) + .53*fleck + .16*grain - .97, 0, 1)
    light = 172 + 13*age + 8*cloud(4, 13) + 9*grain + 14*fleck
    light += 78*relief - 86*cleft - 67*scar + 39*lip + 30*lichen
    rgb = light[:, :, None] * [1.03, .997, .96]
    rgb += lichen[:, :, None] * [-22, 16, 5] + age[:, :, None] * [3, -2, -3]
    return Image.fromarray(np.uint8(np.clip(rgb, 29, 255))).convert('RGBA')


def shoot(seed, maple):
    """Broad oval leaves or deeply lobed maple leaves on short petioles."""
    rng = random.Random(1357 + seed)
    out = Image.new('RGBA', (128, 256))
    pen = ImageDraw.Draw(out)
    lean = rng.uniform(-11, 11)

    def point(t):
        return (64 + t*lean + 4*math.sin(t*6), 254 - 212*t)

    pen.line([point(i/22) for i in range(23)], (102, 79, 55), 4)
    for j in range(13):
        t = .09 + .075*j
        a = point(t)
        side = (-1)**(j+seed)
        b = (64 + side*rng.uniform(21, 44)*(1-.67*t**4), a[1]-rng.uniform(18, 36))
        pen.line([a,b], (128, 93, 56), 3)
        for k in range(3):
            x, y = (np.array(a)*(2-k) + np.array(b)*k) * .5
            angle = (k-1)*.76 + rng.uniform(-.42,.42) + side*.64
            u,v = math.sin(angle),-math.cos(angle)
            length = rng.uniform(20, 38)
            width = length * (.54 if maple else .37)
            def coords(s,h):
                return x + u*length*h - v*width*s, y + v*length*h + u*width*s
            edge = ([(0,0),(.88,.12),(.52,.25),(1,.68),(.31,.5),(0,1)] if maple
                    else [(0,0),(.58,.10),(.93,.32),(1,.51),(.65,.78),(0,1)])
            level = (.74 + .20*t)*rng.uniform(.67,1.08)
            base = np.array((253, 139, 45) if maple else (126,158,81))
            for sign in (-1,1):
                colour = tuple(np.clip(base * level*(1+.085*sign),0,255).astype(int))
                pen.polygon([coords(s*sign,h) for s,h in edge], colour)
            pen.line([coords(0,0),coords(0,.87)],(228,184,93) if maple else (153,176,86),1)
    return out.resize((32,128),Image.Resampling.LANCZOS)


def atlas(name, blossom):
    cherry = name == 'cherry'
    width = 256 if cherry else 128
    start, cell = (112, 48) if cherry else (64, 32)
    image = Image.new('RGBA', (width, 256))
    image.paste(bark(start, name))
    for i in range(6 if cherry else 4):
        if cherry:
            tile = blossom(i).resize((cell, 128), Image.Resampling.LANCZOS)
        else:
            tile = shoot(i, name == 'maple')
        image.paste(tile, (start + cell*(i % (3 if cherry else 2)), 128*(i//(3 if cherry else 2))))
    rgba = np.array(dilate(image))
    # Keep ETC input and the embedded desktop copy in sync.
    rgba[:, :, :3] = np.rint(rgba[:, :, :3].astype(float) / 5) * 5
    return Image.fromarray(rgba)
