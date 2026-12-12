"""Paint the three Construction freight containers after construction_finish.py."""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from construction_finish import accessor

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/blender/kit"))
from surface_relief import shade as surface_relief
sys.path.insert(0, str(ROOT / "tools/tracks/scan"))
from pack import write_etc

CARGO = (
    ("box_red", (149, 74, 58)),
    ("box_green", (76, 115, 99)),
    ("box_blue", (68, 103, 126)),
)


def surface(rgb, index):
    w, h = 504, 148
    rng = np.random.default_rng(105 + index)
    yy, xx = np.mgrid[:h, :w]
    # Pressed steel side flutes and shallower, wider door flutes.
    pitch = np.where(xx < 335, 24.0, 20.0)
    phase = ((xx - np.where(xx < 335, 3.0, 339.0)) / pitch) % 1
    pressed = np.interp(phase, [0, .14, .25, .47, .64, .76, 1],
                        [1, 1, .82, .87, 1.045, 1, 1])
    coating = (np.asarray(rgb)[None, None, :] * pressed[:, :, None])
    oxidized = rng.normal(0, 1.65, (h, w)) + 2.4*np.sin(xx*.037 + yy*.019)
    data = coating + oxidized[:, :, None]
    # Unequal drainage from the upper weld, and abrasion where the steel
    # sits in wet ground, follow gravity and the pressed channel valleys.
    valleys = np.exp(-((phase-.32)/.17)**2)
    drainage = (.08+.10*valleys)*np.exp(-yy/(8+12*valleys))
    sill = np.clip((yy-111+3*np.sin(xx*.042))/35, 0, 1)**2
    wear = drainage + sill*(.10+.28*valleys)
    data += (np.array([124, 96, 72])-data)*wear[:, :, None]
    for _ in range(105):
        x = rng.integers(2, w-2)
        start = rng.integers(3, 12) if rng.random() < .55 else rng.integers(h-24, h-4)
        run = min(h-start, rng.integers(4, 24))
        opacity = np.linspace(rng.uniform(.12, .42), 0, run)
        data[start:start+run, x] += (np.array([113, 77, 55])-data[start:start+run, x])*opacity[:, None]
    # Press form depth is independent of the enamel and its weathering.
    form = np.interp(phase, [0, .12, .25, .49, .64, .77, 1],
                     [.65, .65, .03, .03, .62, .65, .65])
    panel = Image.fromarray(surface_relief(data, depth=6, radius=4, height=form, strength=.86))
    draw = ImageDraw.Draw(panel)
    for x in (6, 165, 327, 340, 422, 498):
        # Raised butt weld with a heat-darkened toe and intermittent bead.
        for y in range(6, h-6, 3):
            draw.line((x,y,x,y+2), fill=tuple(int(v*.82) for v in rgb))
            draw.point((x+1,y), fill=tuple(min(255, int(v*1.13)) for v in rgb))
    for x in (5, 328, 343, 496):
        for y in (9, 42, 79, 116, 139):
            draw.ellipse((x-1,y-1,x+1,y+1),fill=(71,76,72))
            draw.point((x,y-1),fill=(146,145,127))
    return panel


def atlas(folder):
    sheet = Image.new("RGB", (512, 512), "white")
    for i, (_, rgb) in enumerate(CARGO):
        sheet.paste(surface(rgb, i), (4, i*160+5))
    sheet.save(folder / "cargo_steel.jpg", quality=91, subsampling=0)
    write_etc(folder / "cargo_steel.etc", sheet)


def map_cargo(source, out, row):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    p, n, color, uv = (accessor(doc, data, length+28, attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    c = color[:, :3].astype(float)
    wall = (color[:, 3] == 151) & (np.ptp(c, axis=1) > 10)
    side = wall & (np.abs(n[:, 2]) > 0.5) & (np.abs(p[:, 2]) > 1.1)
    end = wall & (np.abs(n[:, 0]) > 0.5) & (np.abs(p[:, 0]) > 2.94)
    uv[:] = [0.5, .97]
    u = np.clip(.5 + p[:, 0] * np.sign(n[:, 2]) / 6.06, 0, 1)
    uv[side, 0] = (4.5 + 330*u[side]) / 512
    u = np.clip(.5 - p[:, 2] * np.sign(n[:, 0]) / 2.44, 0, 1)
    uv[end, 0] = (343.5 + 161*u[end]) / 512
    face = side | end
    uv[face, 1] = (row*160 + 5.5 + 146*np.clip(1-p[face, 1]/2.59, 0, 1)) / 512
    light = c @ [.25, .62, .13]
    value = np.clip(128 + (light - 72)*.85, 72, 248)
    color[face, :3] = np.rint(np.minimum(value[face, None] * 1.37, 255))
    color[:, 3] = 255
    # The shared painted-metal layer samples world space, offsetting patina across instances.
    color[face, 3] = 120
    out.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("props", type=Path)
    parser.add_argument("textures", type=Path)
    args = parser.parse_args()
    atlas(args.textures)
    for i, (name, *_) in enumerate(CARGO):
        for path in args.props.glob(name + "*.glb"):
            map_cargo(path, path, i)
