"""Bake Construction cargo, site hoarding and safety barriers after construction_finish.

Can also repack the existing painted kit. Rebuild all six families including
their LODs together whenever changing the atlas layout.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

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
                        [1, 1, .74, .82, 1.13, 1, 1])
    coating = (np.asarray(rgb)[None, None, :] * pressed[:, :, None])
    oxidized = rng.normal(0, 1.0, (h, w)) + 2.4*np.sin(xx*.037 + yy*.019)
    data = coating + oxidized[:, :, None]
    # Unequal drainage from the upper weld, and abrasion where the steel
    # sits in wet ground, follow gravity and the pressed channel valleys.
    valleys = np.exp(-((phase-.32)/.17)**2)
    drainage = (.08+.10*valleys)*np.exp(-yy/(8+12*valleys))
    sill = np.clip((yy-111+3*np.sin(xx*.042))/35, 0, 1)**2
    wear = drainage + sill*(.23+.39*valleys)
    data += (np.array([130, 85, 52])-data)*wear[:, :, None]
    # The upper and lower rails sit 140 / 160 mm in from the supplied
    # 2.59 m box. Put the soft weld contact inside the pressed panels.
    edge = np.minimum(yy - 8, h - 10 - yy)
    contact = np.exp(-np.maximum(0, edge) / 4.5)
    data *= (1 - .29 * contact)[:, :, None]
    # Heavier wear on the exposed shoulders of each stamped rib.
    scrape = np.exp(-((phase - .64) / .064)**2)
    chipped = rng.random((h, w)) < scrape * (.16 + .52 * contact)
    data[chipped] = .36 * data[chipped] + .64 * np.array([163, 143, 119])
    for _ in range(105):
        x = rng.integers(2, w-2)
        start = rng.integers(3, 12) if rng.random() < .55 else rng.integers(h-24, h-4)
        run = min(h-start, rng.integers(4, 24))
        opacity = np.linspace(rng.uniform(.24, .64), 0, run)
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
    # Raised end-panel gasket behind the modelled locking rods.
    for x, gain in ((417, .66), (418, .39), (419, .38), (420, 1.24)):
        draw.line((x, 10, x, h-12), fill=tuple(int(v * gain) for v in rgb))
    for x in (15, 311, 350, 482):
        for y in (15, h - 20):
            draw.rectangle((x, y, x+6, y+3), fill=tuple(int(v*.66) for v in rgb))
            draw.line((x, y, x+6, y), fill=tuple(int(v*1.23) for v in rgb))
    # Markings sit on the pressed sheet, so they follow the same relief.
    ink = Image.new("L", panel.size)
    label = ImageDraw.Draw(ink)
    label.text((204, 19), ("IFLU 142805", "IFLU 263934", "IFLU 687230")[index],
               font=ImageFont.load_default(size=14), fill=224)
    label.text((247, 36), "22G1", font=ImageFont.load_default(size=11), fill=190)
    label.text((429, 22), "22G1", font=ImageFont.load_default(size=11), fill=222)
    paint = np.asarray(ink) / 255 * rng.uniform(.77, 1, (h, w))
    steel = np.asarray(panel).astype(float)
    steel += (pressed[:, :, None] * [220, 217, 196] - steel) * paint[:, :, None]
    panel = Image.fromarray(np.clip(steel, 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(panel)
    for x in (16, 298):
        # Recessed breather grilles and paired lifting marks.
        draw.rectangle((x, 17, x+15, 26), fill=tuple(int(v*.64) for v in rgb))
        for y in (18, 21, 24):
            draw.line((x+1, y, x+14, y), fill=tuple(int(v*1.32) for v in rgb))
        for i in (0, 8, 16):
            draw.polygon([(x+i, 127), (x+i+4, 127), (x+i+8, 120), (x+i+4, 120)], fill=(222, 170, 58))
    return panel


# The bottom quarter of the existing atlas holds neutral relief multiplied
# by the kit's coloured plastic and plywood. Keep a white area for hardware.
WHITE_UV = (448 / 512, 500 / 512)
SITE = ("hoarding", "barrier", "pedbar")


def site_panels(sheet):
    rng = np.random.default_rng(822)

    def put(x, pigment, height, depth):
        rgb = np.repeat(pigment[:, :, None], 3, axis=2)
        tile = surface_relief(rgb, depth=depth, radius=3, height=height)
        sheet.paste(Image.fromarray(np.pad(tile, ((5, 5), (5, 5), (0, 0)), mode="edge")), (x, 384))

    # Four separate sheets of exterior ply. The knots bend veneer fibres,
    # while rain tracks run down from fasteners and pool above the skirting.
    y, x = np.mgrid[:118, :230]
    grain = x.astype(float)
    knots = np.zeros_like(grain)
    for _ in range(13):
        dx, dy = x - rng.integers(230), y - rng.integers(118)
        r = np.hypot(dx * 1.85, dy)
        grain += 1.8 * dx * np.exp(-r / 6)
        knots += (1.1 + np.cos(r*2)) * np.exp(-r / 3.2)
    fibre = np.sin(grain*2.7 + .8*np.sin(y*.13 + x*.05))
    seam = np.minimum(x % 57.5, 57.5 - x % 57.5)
    edge = np.exp(-seam / 2.1) + .7*np.exp(-y / 4) + .8*np.exp(-(117-y) / 7)
    stain = np.zeros_like(grain)
    for i in range(4):
        for dx in (5, 52):
            for start in (6, 76, 110):
                run = y - start
                stain += np.exp(-((x-57.5*i-dx)/1.35)**2 - np.abs(run)/rng.uniform(5, 20)) * (run >= 0)
    wood = 236 + fibre*9 - knots*43 - edge*58 - stain*64 + rng.normal(0, 5, x.shape)
    put(0, wood, .45 + fibre*.1 - knots*.24 - edge*.3, 1.6)

    # Moulded HDPE, recessed reflector seat, two stiffening ribs and
    # fork pockets. Dimensions correspond to barrier() in construction_site.
    y, x = np.mgrid[:118, :118]
    u, v = (x - 58.5) / 117, 1 - y / 117

    def recess(cx, cy, w, h, radius):
        qx = np.abs(u-cx) - w/2 + radius
        qy = np.abs(v-cy) - h/2 + radius
        dist = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
        return np.clip((radius-dist)*58 + .5, 0, 1)

    form = .8 - .35 * recess(0, .7, .83, .245, .04)
    for side in (-1, 1):
        form -= .6 * recess(side*.23, .13, .29, .17, .036)
        form -= .5 * recess(side*.214, .47, .36, .115, .046)
        form -= .42 * recess(side*.41, .91, .045, .045, .022)
    lip = np.abs(np.gradient(form, axis=0)) + np.abs(np.gradient(form, axis=1))
    dirt = (1-v)**8 * (32 + rng.uniform(0, 50, x.shape))
    shell = 249 - (1-form)*35 - lip*90 - dirt + rng.normal(0, 3, x.shape)
    put(240, shell, form, 6)

    # Reflective strip on the pedestrian barrier. UVs run continuously
    # across both the ivory backing and individual orange diagonal overlays.
    y, x = np.mgrid[:32, :134]
    rim = np.minimum.reduce([x, 133-x, y, 31-y])
    tape = 244 - 72*np.exp(-rim/1.3) + 5*np.cos((x+y)*2) + rng.normal(0, 4, x.shape)
    for cx in (4, 129):
        for cy in (5, 26):
            r = np.hypot(x-cx, y-cy)
            tape -= 140*np.exp(-r*r/2.8)
            tape[cy-1, cx] = 254
    put(368, tape, np.clip(rim/2, 0, 1), 3)

    # The roof corrugations cross several separate meshes. Project one
    # continuous weathering field across them and the sheet underneath.
    y, x = np.mgrid[:48, :134]
    span = np.minimum(y, 47-y)
    q = (x / 133 - .5)*5.86
    phase = abs((q+.06+.385) % .77 - .385)
    crease = np.exp(-np.square((phase-.21)/.045))
    rain = rng.uniform(.2, 1, (1, 134))*np.exp(-span/7)
    wear = 216 - 55*rain - 24*crease - 40*np.exp(-span/2.5)
    wear += rng.normal(0, 7, wear.shape)
    pigment = wear[..., None] * [1.02, 1., .97] + rain[..., None]*[22, -1, -8]
    roof = surface_relief(pigment, height=np.clip((.22-phase)*16, 0, 1), depth=2.8, radius=3)
    sheet.paste(Image.fromarray(np.pad(roof, ((5, 5), (5, 5), (0, 0)), mode="edge")), (368, 426))


def map_site(path):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]
    p, uv = (accessor(doc, data, length+28, attrs[k]) for k in ("POSITION", "TEXCOORD_0"))
    tri = accessor(doc, data, length+28, prim["indices"]).reshape(-1, 3)
    x, y, z = p.T
    uv[:] = WHITE_UV
    # Select whole broad faces on both LODs. Small attached parts must
    # stay on white so the texture doesn't smear across caps or fasteners.
    span = np.ptp(p[tri], axis=1)
    name = path.name.split(".")[0]
    if name == "hoarding":
        pick = (span[:, 0] > .75) & (span[:, 1] > .7)
        u = 5.5 + (x+2)/4 * 229
        v = 389.5 + (2.29-y)/2.05 * 117
    elif name == "barrier":
        pick = (span[:, 0] > .65) & (span[:, 1] > .05)
        u = 245.5 + (x % 1) * 117
        v = 389.5 + np.clip(1-y, 0, 1) * 117
    else:
        pick = (span[:, 0] > .15) & (span[:, 1] > .34)
        u = 373.5 + (x+.94)/1.88 * 133
        v = 389.5 + (.98-y)/.36 * 31
    ids = np.unique(tri[pick])
    assert len(ids) and not np.intersect1d(ids, tri[~pick]).size, path
    uv[ids] = np.column_stack((u[ids], v[ids])) / 512
    path.write_bytes(data)


def atlas(folder):
    sheet = Image.new("RGB", (512, 512), "white")
    for i, (_, rgb) in enumerate(CARGO):
        panel = np.asarray(surface(rgb, i).resize((504, 118), Image.Resampling.LANCZOS))
        sheet.paste(Image.fromarray(np.pad(panel, ((5, 5), (4, 4), (0, 0)), mode="edge")), (0, i*128))
    site_panels(sheet)
    sheet.save(folder / "cargo_steel.jpg", quality=86, subsampling=0, optimize=True)
    write_etc(folder / "cargo_steel.etc", sheet)


def map_cargo(source, out, row):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    p, n, color, uv = (accessor(doc, data, length+28, attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"))
    c = color[:, :3].astype(float)
    wall = (color[:, 3] == 151) & (np.ptp(c, axis=1) > 10)
    mapped = np.any(color[:, 3] == 255)
    if mapped:
        wall = color[:, 3] == 120
    side = wall & (np.abs(n[:, 2]) > 0.5) & (np.abs(p[:, 2]) > 1.1)
    end = wall & (np.abs(n[:, 0]) > 0.5) & (np.abs(p[:, 0]) > 2.94)
    uv[:] = WHITE_UV
    u = np.clip(.5 + p[:, 0] * np.sign(n[:, 2]) / 6.06, 0, 1)
    uv[side, 0] = (4.5 + 330*u[side]) / 512
    u = np.clip(.5 - p[:, 2] * np.sign(n[:, 0]) / 2.44, 0, 1)
    uv[end, 0] = (343.5 + 161*u[end]) / 512
    face = side | end
    uv[face, 1] = (row*128 + 5.5 + 117*np.clip(1-p[face, 1]/2.59, 0, 1)) / 512
    if not mapped:
        light = c @ [.25, .62, .13]
        value = np.clip(128 + (light - 72)*.85, 72, 248)
        color[face, :3] = np.rint(np.minimum(value[face, None] * 1.37, 255))
        color[:, 3] = 255
        color[face, 3] = 120

    # Bevels and corner casting holes can straddle the old wall threshold.
    # Keep those connected faces on solid hardware tint so interpolation
    # never crosses unrelated atlas rows within a triangle.
    indices = doc["meshes"][0]["primitives"][0]["indices"]
    tri = accessor(doc, data, length+28, indices).reshape(-1, 3)
    while True:
        partial = face[tri].any(axis=1) & ~face[tri].all(axis=1)
        if not partial.any():
            break
        ids = np.unique(tri[partial])
        ids = ids[face[ids]]
        color[ids, :3] = np.rint(color[ids, :3] * np.array(CARGO[row][1]) / 255)
        color[ids, 3] = 255
        uv[ids] = WHITE_UV
        face[ids] = False

    roof = (p[tri, 1].min(axis=1) > 2.50) & (n[tri, 1].min(axis=1) > .9)
    roof &= (np.ptp(p[tri, 2], axis=1) > 2.0) & (np.ptp(p[tri, 0], axis=1) > .2)
    ids = np.unique(tri[roof])
    assert len(ids) and not np.intersect1d(ids, tri[~roof]).size, source
    uv[ids, 0] = (373.5 + 133*np.clip(.5 + p[ids, 0]/5.86, 0, 1))/512
    uv[ids, 1] = (431.5 + 47*np.clip(.5 + p[ids, 2]/2.24, 0, 1))/512
    raised = np.clip((p[ids, 1] - 2.54)/.03, 0, 1)
    color[ids, :3] = np.rint(np.array(CARGO[row][1]) * (1.10 + .09*raised[:, None]))
    out.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("props", type=Path)
    parser.add_argument("textures", type=Path)
    parser.add_argument("--atlas-only", action="store_true", help="Preserve an existing cargo UV bake")
    args = parser.parse_args()
    atlas(args.textures)
    if args.atlas_only:
        sys.exit(0)
    for i, (name, *_) in enumerate(CARGO):
        for path in args.props.glob(name + "*.glb"):
            map_cargo(path, path, i)
    for name in SITE:
        for path in args.props.glob(name + "*.glb"):
            map_site(path)
