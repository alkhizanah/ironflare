"""Bake campus cladding, equipment doors and floor finishes onto existing UV charts.

Run with the pre-finish Lab GLB directory and the destination GLB directory.
The JPG and its ETC2 mip chain are shared by all four academic wings.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from surface_relief import shade as surface_relief
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components, etc_mips

WINGS = {
    "lab_big": (184, 192, 187),
    "lab_mid": (151, 132, 111),
    "lab_low": (196, 182, 148),
    "lab_tall": (153, 168, 178),
}
EQUIPMENT = {"bsc", "hood", "freezer", "lockers", "island", "wallbench", "desk", "fridge", "shelf",
             "reactor", "ctower", "otower", "glass", "gmod", "dome", "genset", "hvac", "tank", "kiosk"}
LANDSCAPE = {"tree", "tree2", "shrub", "hedge", "pit"}
TILES = ["enamel", "metal", "access", "glass", "floor", "brick", "louvre", "plain",
         *WINGS, "thermal", "stripe", "cladding", "threshold"]
SIZE = 120


def surface(name, rng):
    y, x = np.mgrid[:SIZE, :SIZE]
    grain = rng.normal(0, 1.6, (SIZE, SIZE))
    substrate = 234 + grain - 9 * (y / SIZE) ** 4
    color = np.repeat(substrate[:, :, None], 3, axis=2)
    if name == "glass":
        reflection = 27 * np.exp(-((y - 58 + x * .27) / 15) ** 2)
        color = np.array([90, 133, 153]) + (24 - y * .55 + reflection + grain*.4)[:, :, None]
    im = Image.fromarray(np.uint8(np.clip(color, 0, 255)))
    d = ImageDraw.Draw(im)
    if name in WINGS:
        relief = grain * 0.6 + 3 * np.cos(x / SIZE * np.pi) - 7 * (y / SIZE) ** 3
        im = Image.fromarray(np.uint8(np.clip(np.array(WINGS[name]) + relief[:, :, None], 0, 255)))
        d = ImageDraw.Draw(im)
        pigment = np.array(WINGS[name])
        for px in (39, 79):
            d.line((px, 0, px, 119), fill=tuple((pigment - 24).tolist()))
            d.line((px + 1, 0, px + 1, 119), fill=tuple((pigment + 8).tolist()))
    if name in ("enamel", "cladding", "access", "metal"):
        d.line((1, 1, 118, 1, 118, 118), fill="#9ca6a7")
        d.line((2, 3, 116, 3), fill="#f4f2e9")
        if name in ("enamel","cladding"):
            d.line((60, 0, 60, 119), fill="#acb2b1", width=2)
            for px in (5, 55, 65, 114):
                d.point((px, 8), fill="#8d9695")
        if name == "cladding":
            for h in (39, 79):
                d.line((0,h,119,h), fill="#a6afad")
        if name == "access":
            d.rounded_rectangle((9, 9, 110, 112), radius=3, outline="#828c8b", width=2)
            for h in range(21, 45, 5):
                d.line((20,h,73,h), fill="#7d8a8c", width=2)
            d.rectangle((92,58,97,74), fill="#687a7c")
    if name == "enamel":
        for px in (24,48,72,96):
            d.line((px,0,px,119),fill="#b0b5ac")
        d.rectangle((0,83,119,112),fill="#9cb4ac")
        d.rectangle((0,113,119,119),fill="#727f79")
        d.rectangle((0,78,119,80),fill="#b18d57")
        for px in (7,13):
            d.rectangle((px,18,px+2,28),fill="#99a5a1")
    if name == "thermal":
        for px in (0,58,117):
            d.line((px,0,px,119),fill="#a7b3b1",width=2)
        for h in (35,82):
            d.rectangle((0,h,119,h+3),fill="#98a3a1")
            d.line((0,h+4,119,h+4),fill="#faf8ee")
    if name == "stripe":
        d.rectangle((0,73,119,88),fill="#b48b46")
        d.line((0,70,119,70),fill="#818d87")
    if name == "brick":
        for h in range(0, SIZE, 15):
            d.line((0,h,119,h), fill="#bdc2b6",width=2)
            for px in range(-16 + (h//15%2)*16, 120, 32):
                d.line((px,h,px,h+15), fill="#bdc2b6",width=2)
    if name == "floor":
        for h in (2,60,118):
            d.line((0,h,119,h),fill="#b3bab6")
            d.line((h,0,h,119),fill="#b3bab6")
    if name == "louvre":
        for h in range(3,118,8):
            d.rectangle((4,h,115,h+3), fill="#798586")
            d.line((4,h+4,115,h+4), fill="#e2e3d8")
    if name == "threshold":
        # One continuous floor chart per storey, including the circulation aisle.
        for px in range(0,120,6):
            d.line((px,0,px,119),fill="#b0b5ad")
        for py in range(0,120,12):
            d.line((0,py,119,py),fill="#a5ada6")
        for py in (50,69):
            d.line((0,py,119,py),fill="#94a99d",width=2)
    if name == "plain":
        im = Image.new("RGB",(SIZE,SIZE),"white")
    return im


def ground(out):
    # A repeat covers 2.38 metres. All four fields wrap at the tile boundaries.
    rng = np.random.default_rng(1208)
    y,x = np.mgrid[:256,:256]
    f = np.fft.fftfreq(256) * 2 * np.pi

    def field(sx,sy):
        filt = np.exp(-.5*((f[None,:]*sx)**2+(f[:,None]*sy)**2))
        signal = np.fft.ifft2(np.fft.fft2(rng.normal(size=x.shape))*filt).real
        return signal / signal.std()

    sand = 128 + 9*field(1,1) + 6*field(6,6)
    soil = 128 + 14*field(.8,.8) + 9*field(3,5)
    # Turf blades overlap in several directions. One-axis noise reads as long
    # parallel strokes when projected onto the ground at a grazing angle.
    grass = 126 + 9 * field(.55, .55) + 8 * field(2.5, 2.5) + 4 * field(12, 12)
    blades = Image.fromarray(np.uint8(np.clip(grass, 0, 255))).resize((512, 512))
    pen = ImageDraw.Draw(blades)
    tufts = np.random.default_rng(4417)
    for _ in range(7500):
        px, py = tufts.uniform(0, 512, 2)
        direction = tufts.uniform(0, 2 * np.pi)
        length = tufts.uniform(3.5, 11)
        tip = np.array([np.cos(direction), np.sin(direction)]) * length
        value = int(tufts.choice([76, 103, 155, 184]))
        for dx in ((0, 512) if px < 12 else ((0, -512) if px > 500 else (0,))):
            for dy in ((0, 512) if py < 12 else ((0, -512) if py > 500 else (0,))):
                x0, y0 = px + dx, py + dy
                pen.line((x0, y0, x0 + tip[0], y0 + tip[1]), fill=value, width=2)
    grass = np.asarray(blades.resize((256, 256), Image.Resampling.LANCZOS))
    # Half-bond precast pavers, chamfer catching light along one side.
    px = (x + 64*((y//64)%2)) % 128
    py = y % 64
    seam = np.minimum(np.minimum(px,127-px),np.minimum(py,63-py))
    slabs = rng.uniform(-13, 13, size=(4, 2))
    tint = slabs[y // 64, ((x + 64 * ((y // 64) % 2)) // 128) % 2]
    pavers = 139 + tint + 7 * field(1.4, 1.1) + 5 * field(8, 9)
    pavers -= 41 * np.exp(-.5 * (seam / 1.8) ** 2)
    bevel = np.minimum(px, py)
    pavers += 16 * np.exp(-.5 * ((bevel - 3) / 1.25) ** 2)
    detail = Image.fromarray(np.uint8(np.clip(np.stack([grass,soil,sand,pavers],axis=2),0,255)))
    detail.save(out/"lab_ground.png",optimize=True)
    etc_mips(out/"lab_ground.etc",detail,True)


def atlas(out):
    result = Image.new("RGB",(512,512))
    rng = np.random.default_rng(2309)
    for i,name in enumerate(TILES):
        tile = np.asarray(surface(name, rng))
        if name in WINGS or name in {"access", "brick", "louvre", "thermal", "cladding", "threshold"}:
            tile = surface_relief(tile, depth=17, radius=4.0)
        result.paste(Image.fromarray(np.pad(tile,((4,4),(4,4),(0,0)),mode="edge")),
                     ((i%4)*128,(i//4)*128))
    result.save(out/"lab_surfaces.jpg", quality=92, subsampling=0, optimize=True)
    etc_mips(out/"lab_surfaces.etc", result)


def paint(path, out):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+length])
    p = doc["meshes"][0]["primitives"][0]
    get = lambda key: accessor(doc,data,28+length,p["attributes"][key])
    pos, norm, rgba, uv = [get(k) for k in ("POSITION","NORMAL","COLOR_0","TEXCOORD_0")]
    node = next(n for n in doc["nodes"] if "mesh" in n)
    pos = pos.astype(float)*node.get("scale",[1,1,1])+node.get("translation",[0,0,0])
    top = np.iinfo(rgba.dtype).max
    name = path.name.split(".")[0]
    if name in LANDSCAPE:
        # Shade and species pigmentation on the shared leaf-layer vertices.
        # Height and position domains are identical at every LOD.
        leaf = rgba[:,3] == 4
        x,y,z = pos[leaf].T
        h = np.clip(y / {"tree":8.5, "tree2":5.9, "hedge":1, "shrub":3.1, "pit":8}[name],0,1)
        old = rgba[leaf,:3].astype(float)
        pigment = .5 + .5*np.sin(x*1.05+z*.78+y*.6)
        shade = np.array([.87,.94,1.15])
        sun = np.array([1.09,.98,.90]) if name in ("tree","hedge") else np.array([1.15,.99,.92])
        t = np.clip(h*.7+pigment*.3,0,1)
        rgba[leaf,:3] = np.uint8(np.clip(old*(shade+(sun-shade)*t[:,None]) +
                                        (t*(4+4*pigment))[:,None],0,255))
        (out/path.name).write_bytes(data)
        return

    for group in components(accessor(doc,data,28+length,p["indices"]),len(pos)):
        pts = pos[group]
        axis = np.argmax(np.abs(norm[group].mean(axis=0)))
        u,v = ((-pts[:,2],-pts[:,1]), (pts[:,0],pts[:,2]), (pts[:,0],-pts[:,1]))[axis]
        if axis != 1 and norm[group,axis].mean() < 0:
            u = -u
        dx,dy = np.ptp(u),np.ptp(v)
        x,y,z = pts.mean(axis=0)
        code = round(np.median(rgba[group,3])*64/top)
        layer = code//2 if code%2==0 else 32+code//2
        tile = "plain"
        if layer in (8,9,10):
            tile = "glass"
        elif axis == 1 and layer != 32:
            tile = "threshold" if y<.4 and min(dx,dy)>1.5 and min(dx,dy)<3 else "floor"
        elif layer in (3,15):
            tile = "access" if name in EQUIPMENT and min(dx,dy)>.45 else "metal"
        elif layer == 6:
            tile = "louvre"
        elif layer in (1,5,13,16,19,30):
            tile = {16:"brick",19:"cladding",30:"enamel"}.get(layer,"cladding")
            if name in WINGS and axis!=1 and dx>3.7 and dx<5.4 and 2<dy<4.3 and y<4 and (abs(z)>7.95 or abs(x)>11.95):
                tile = name if x*z>0 else "access"
        if name in WINGS and axis==1 and norm[group,1].mean()>0 and max(dx,dy)>11 and y>0:
            tile = "threshold"
            rgba[group,:3] = np.rint(np.minimum(top, rgba[group,:3].astype(float)*1.17 + .085*top))
        if name in WINGS and axis!=1 and layer==30 and dx>1.8 and dy>2.5:
            tile = "enamel"
            rgba[group,:3] = np.rint(np.minimum(top, rgba[group,:3].astype(float)*1.04 + .04*top))
        if name in ("reactor", "otower", "ctower", "tank", "genset", "hvac") and axis!=1 and min(dx,dy)>.75:
            if layer in (1,5,13,15):
                tile = "stripe" if dx > 2 and dy > 1.2 and y<4 and axis==2 else "thermal"
        if tile in WINGS or tile == "glass":
            value = rgba[group,:3].astype(float).mean(axis=1)/top
            rgba[group,:3] = np.rint(np.clip((.55+.46*value)[:,None],0,1)*top)
        idx=TILES.index(tile)
        for channel,coords,origin in ((0,u,idx%4),(1,v,idx//4)):
            relative=(coords-coords.min())/max(np.ptp(coords),.001)
            uv[group,channel]=np.rint((origin*128+4.5+119*relative)*65535/512)
        # Broad stretches of floor and walls carry a second scale of finish
        # through the existing layered-material branch and its original taps.
        relief = {"threshold":1, "floor":1, "enamel":15, "cladding":15,
                  "metal":15, "access":15, "brick":1}
        rgba[group,3] = round(2*relief[tile]*top/64) if tile in relief and layer!=32 else top
    (out/path.name).write_bytes(data)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    atlas(ROOT/"src/client/assets/textures")
    ground(ROOT/"src/client/assets/textures")
    for path in sorted(args.originals.glob("*.glb")):
        if path.name.split(".")[0] in WINGS.keys() | EQUIPMENT | LANDSCAPE:
            paint(path,args.output)
