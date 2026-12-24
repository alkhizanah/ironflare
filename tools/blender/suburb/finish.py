"""Finish the original Suburb exports after the LOD/material-layer bake.

Run with an untouched kit directory, an output kit directory and the textures
directory. Only existing colour and UV streams are written. Four small shop
props share a mipmapped sheet, all other props keep their material layers.
"""
import argparse
import json
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from surface_relief import shade as surface_relief
from signpainting import paint as paint_signs
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor
sys.path.insert(0, str(ROOT / "tools/tracks/scan"))
from pack import write_etc

SHOPS = {"board", "kanji", "noren", "vending"}
# Street elevations are ordered by storefront type. Colour is applied to
# existing wall materials only, keeping window frames and services separate.
WALL = {
    "shop2": (1.15, 1.02, .82), "shop3": (.75, 1.10, 1.06),
    "corner": (1.20, .91, .83), "parlour": (.83, .96, 1.15),
    "apartment": (1.10, 1.04, .85), "wide": (.86, 1.06, .99),
    "barhut": (1.14, .95, .79), "tower": (.88, 1.01, 1.09),
    "konbini": (.87, 1.08, 1.03),
}
WOOD = {"shed", "ramen", "bench", "firewood", "compost", "crate", "fence"}
LEAVES = {"cherry", "maple", "tree", "bush", "potted", "olive", "bed", "planter"}
STONE = {"rock", "blockwall", "stonefence"}
BOXES = {"board": (8, 10, 114, 119), "kanji": (127, 9, 177, 246),
         "noren": (7, 136, 115, 245), "vending": (188, 9, 247, 245)}


def signage(directory, *, service=False):
    sheet = Image.new("RGB", (256, 256), "white")
    rng = np.random.default_rng(418)
    for name, (x0, y0, x1, y1) in BOXES.items():
        width, height = x1-x0+1, y1-y0+1
        y, x = np.indices((height, width))
        grain = rng.normal(0, 1, (height, width))
        if name == "kanji":
            # Sugi planks and worn end grain on the projecting timber board.
            pigment = (134, 107, 79)
            grain = 2*grain + 5*np.sin(x*.63+.82*np.sin(y*.07)) + 4*np.sin(x*.2+y*.008)
            grain -= 16*np.exp(-np.minimum(x%17,17-x%17)**2*.9)
        elif name == "board":
            pigment = (66, 76, 70)
            grain = 1.8*grain + 2.2*np.sin(y*.19+.7*np.sin(x*.08))
        elif name == "noren":
            pigment = (61, 78, 104)
            grain = grain + 2*np.sin(y*2.3) + 3*np.sin(x*2.8) + 6*np.cos(x*.23)
        else:
            pigment = (153, 81, 67)
            grain = 1.5*grain + 4*np.cos(x/width*np.pi)
        pixels = np.array(pigment) + grain[:, :, None]
        if name == "kanji":
            joint = np.minimum(x % 17, 17 - x % 17)
            heightfield = 0.54 * (1 - np.exp(-(joint / 1.7) ** 2))
            pixels = surface_relief(pixels, depth=10, radius=4, height=heightfield)
        elif name == "noren":
            fold = .17 * np.cos(x * .23) + .05 * np.cos(y * .1 + x * .18)
            pixels = surface_relief(pixels, depth=8, radius=4, height=fold)
        tile = Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))
        sheet.paste(tile, (x0,y0))
    paint_signs(sheet)
    if service:
        from signpainting import service_panel
        service_panel(sheet)
    sheet.save(directory / "japan_shopfront.jpg", quality=90, subsampling=0)
    write_etc(directory / "japan_shopfront.etc", sheet)


def shop_uv(name, xyz, normal, uv, rgb):
    x, h, z = xyz.T
    front = np.abs(normal[:, 2]) > .56
    if name == "board":
        u, v = .5 + np.sign(normal[:, 2])*x/.58, (.92-h)/.63
        face = front & (np.abs(x)<.30) & (h>.29) & (h<.95)
    elif name == "kanji":
        u, v = .5 + np.sign(normal[:, 2])*(x+.08)/.44, (2.32-h)/2.24
        face = front & (x>-.31) & (x<.15) & (h>.06) & (h<2.34)
    elif name == "noren":
        u, v = .5 + np.sign(normal[:, 2])*x/1.31, (.66-h)/.66
        face = front & (h<.68)
    else:
        u, v = .5 - np.sign(normal[:, 0])*z/.7, (1.82-h)/1.74
        face = (np.abs(normal[:, 0])>.65) & (h>=.075) & (h<=1.83)
    x0, y0, x1, y1 = BOXES[name]
    uv[:] = (.008, .008)
    uv[face, 0] = (x0 + 1 + np.clip(u[face], 0, 1)*(x1-x0-2))/256
    uv[face, 1] = (y0 + 1 + np.clip(v[face], 0, 1)*(y1-y0-2))/256
    if name == "vending":
        uv[face, 1] = (10 + np.clip(v[face], 0, 1)*162)/256
        # Bottle facings occupy seven columns on each of three shelves.
        col = np.rint(x/.12)
        row = np.rint((h-.948)/.2)
        local_y = h - .948 - row*.2
        # At the top edge the nearest shelf is the next one up.
        label = (normal[:, 2] > .95) & (z > .391) & (np.minimum(abs(local_y),abs(local_y+.07)) < .002)
        row = np.rint((h-1.013)/.2)
        u = np.clip(.5 + (x - .12*col)/.085, 0, 1)
        v = np.clip((1.078 + row*.2 - h)/.13, 0, 1)
        uv[label, 0] = (189 + 31*((row[label]+col[label])%2) + 26*u[label])/256
        uv[label, 1] = (184 + 60*v[label])/256
    rgb[face] = .90


def blossom_pigment(rgb):
    """Separate shaded rose from pale blossom tips without changing the mesh."""
    value = rgb @ [.2126, .7152, .0722]
    petal = np.clip((value - .19) / .48, 0, 1)
    base = np.array([.57, .40, .45])
    tip = np.array([1.01, .90, .83])
    color = base + (tip - base) * petal[:, None]
    # Preserve the per-cluster lightness from the sculpt's original paint.
    return .32 * rgb + .68 * color * (.68 + .32 * petal[:, None])


def paint(source, dest):
    name = source.name.split(".")[0]
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+length])
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            attrs = primitive["attributes"]
            def stream(key):
                return accessor(doc, data, 28+length, attrs[key])
            color = stream("COLOR_0")
            maximum = np.iinfo(color.dtype).max
            rgb = color[:, :3].astype(float)/maximum
            xyz, normal = stream("POSITION"), stream("NORMAL")
            x, h, z = xyz.T
            layer = np.rint(color[:, 3].astype(float)*64/maximum).astype(int)
            if name in SHOPS:
                if "TEXCOORD_0" in attrs:
                    shop_uv(name, xyz, normal, stream("TEXCOORD_0"), rgb)
                    color[:, 3] = maximum
            if name in WALL:
                plaster = (layer == 2) | (layer == 4)
                if not np.any(plaster):
                    plaster = (rgb.max(1)-rgb.min(1)<.12) & (rgb.mean(1)>.42)
                rgb[plaster] *= WALL[name]
                # Recessed bottom storeys catch road grime. Sills and the
                # higher exterior walls retain their original lightness.
                rgb[plaster] *= (1-.19*np.exp(-h[plaster]/.75))[:, None]
                pane = layer == 20
                rgb[pane] = rgb[pane]*[.66,.84,1.10] + [.005,.025,.035]
                roof = layer == 12
                rgb[roof] *= [.80,.91,1.07]
                timber = layer == 8
                rgb[timber] *= [1.16,.96,.79]
            if name in WOOD:
                # Sun-bleached top edges above darker wet feet.
                rgb *= [1.16,1.01,.82]
                rgb *= (.82+.17*np.clip(h/.65,0,1) + .07*np.maximum(normal[:,1],0))[:,None]
            if name in STONE:
                damp = np.clip(1-h/(.53+.12*np.sin(3*x+z)),0,1)
                rgb *= 1-damp[:,None]*[.28,.17,.31]
            if name in LEAVES:
                leaves = layer == 1
                if not np.any(leaves):
                    leaves = h > (.32 if name in {"bush","bed","planter","potted"} else h.max()*.34)
                cluster = np.sin(2.7*x + 1.1*h)*np.cos(2.1*z-.7*h)
                lit = np.clip(.15+.45*(h/max(h.max(),.1))+.4*normal[:,1]+.27*cluster,0,1)
                base, tip = {
                    "cherry": ((.89,.61,.70),(1.12,1.09,1.04)),
                    "maple": ((.86,.66,.65),(1.20,.97,.74)),
                }.get(name, ((.65,.79,.76),(1.05,1.16,.82)))
                rgb[leaves] *= np.array(base)+(np.array(tip)-base)*lit[leaves,None]
                if name == "cherry":
                    rgb[leaves] = blossom_pigment(rgb[leaves])
            # raylib uploads a byte per channel. Quantise here so the exported
            # 16-bit legacy streams compress efficiently in the prop pack.
            color[:,:3] = np.rint(np.clip(rgb,0,1)*255)*(maximum//255)
    dest.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("originals", "output", "textures"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    signage(args.textures)
    for name in sorted(set(WALL) | WOOD | STONE | LEAVES | SHOPS):
        for source in sorted(args.originals.glob(name + ".*glb")):
            paint(source, args.output/source.name)


if __name__ == "__main__":
    main()
