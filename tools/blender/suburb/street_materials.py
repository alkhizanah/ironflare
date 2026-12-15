"""Finish a copy of the street kit after street_finish and shop_detail, before packing.

Run once on the previous kit. Keep tree bakes separate. Preserve all index,
normal, AO and position streams, including the low-detail variants.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np
from finish import accessor, shop_uv, signage

WOOD = {"barrow", "bench", "compost", "crate", "firewood", "grill"}
FIXTURES = {"ac", "bikerack", "bin", "cone", "drum", "guardrail", "lamp",
            "meter", "mirror", "pole", "postbox", "signal", "wheelie"}
GARDEN = {"bed", "bush", "olive", "planter", "potted"}
CLOTH = {"awning", "laundry", "lantern"}
MASONRY = {"rock", "blockwall", "stonefence"}


def finish(path, out):
    name = path.name.split(".")[0]
    if name not in WOOD | FIXTURES | GARDEN | CLOTH | MASONRY | {"vending", "shutter", "toolshed"}:
        return
    data = bytearray(path.read_bytes())
    size, = struct.unpack_from("<I", data, 12)
    doc = json.loads(data[20:20+size])
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            def get(key):
                return accessor(doc, data, size+28, prim["attributes"][key])
            if "COLOR_0" not in prim["attributes"]:
                continue
            p = get("POSITION")
            n = get("NORMAL").astype(float)
            if abs(n).max() > 2:
                n /= 127
            x, y, z = p.astype(float).T
            uv = get("TEXCOORD_0") if "TEXCOORD_0" in prim["attributes"] else None
            color = get("COLOR_0")
            mx = np.iinfo(color.dtype).max
            layer = np.rint(color[:,3].astype(float)*64/mx).astype(int)
            rgb = color[:,:3].astype(float)/mx
            faces = accessor(doc, data, size+28, prim["indices"]).reshape(-1,3)
            up = np.maximum(n[:,1],0)
            under = np.maximum(-n[:,1],0)
            height = (y-y.min())/max(.01,np.ptp(y))
            toe = np.clip(1-height*6,0,1)
            if name == "vending":
                if uv is None or uv.dtype.kind != "f":
                    continue
                shop_uv(name, p, n, uv, rgb)
                # Never pull a white front panel across intervening charts
                # when the simplified export merges a label and its shelf.
                mask = (uv[:,0] > .72) & (uv[:,1] > .7)
                bad = faces[mask[faces].any(1) & ~mask[faces].all(1)]
                if len(bad):
                    uv[np.unique(bad)] = (.008,.008)
                rgb[(z > .39) & (y < 1.34) & (np.mod(y-.89,.2) < .04)] *= (.67,.75,.78)
            elif name in WOOD:
                timber = layer == 8
                if uv is not None and uv.dtype.kind == "f":
                    ends = (abs(n[:,2]) > .96) & timber & (name == "firewood")
                    codes = np.where(ends,24,np.where(timber,22,layer))
                    # Only remap complete chart islands. Preserve seam codes.
                    for _ in range(6):
                        mixed = (np.ptp(codes[faces],axis=1)>0) & (np.ptp(layer[faces],axis=1)==0)
                        if not mixed.any():
                            break
                        codes[faces[mixed]] = 22
                    ends = codes == 24
                    color[timber,3] = np.rint(codes[timber]*mx/64)
                    uv[ends] = np.column_stack((x,y))[ends] * 1.84
                    side = timber & ~ends
                    along = z if name in ("firewood","barrow") else x
                    across = np.where(abs(n[:,1])>.65, x if name in ("firewood","barrow") else z, y)
                    uv[side] = np.round(np.column_stack((along*.67,across*1.52))[side]*512)/512
                    rgb[ends] = rgb[ends]*(1.14,1.08,.95)
                    if name == "firewood":
                        rgb[side] *= (.70,.63,.58)
                offset = np.floor((y+.021)*9)
                rgb[timber] *= (1+.072*np.sin(3.77*offset)+.052*up-.18*under-.14*toe)[timber,None]
            elif name in FIXTURES:
                # Paint at an exposed rolled edge catches a thin sky highlight.
                metal = layer == 30
                lip = (up*.11 - under*.17 - toe*.18)
                if name == "ac":
                    # Fan cavity and outer casing receive different amounts of light.
                    fan = (z > .115) & (np.hypot(x+.105,y-.30)<.237)
                    lip -= .24*fan*(np.clip((.194-z)/.045,0,1))
                elif name in {"bin","wheelie","postbox","meter"}:
                    lip -= .13*((n[:,1]<-.22) & (height>.45))
                    lip += .06*((height>.83) & (up>.1))
                elif name in {"cone","guardrail","drum"}:
                    lip -= .09*(height<.17)
                    lip += .07*(rgb.mean(1)>.64)
                elif name in {"mirror","signal","lamp"}:
                    lip -= .13*(under>0)*(height>.7)
                rgb[metal] *= (1+lip[metal,None])
                rgb[metal] += (.028*toe[metal,None])*(1,.72,.43)
            elif name in GARDEN:
                green = layer == 1
                rim = np.clip(1.7*np.abs(x)/max(np.ptp(x),.01),0,1)
                sun = np.clip(.72*height+.2*rim+.12*up,0,1)
                rgb[green] *= (.69+.41*sun[green,None])*(.97,1.0,.92)
                rgb[green] += np.maximum(sun[green,None]-.71,0)*(.22,.10,.01)
                rgb[~green] *= (1+.065*up-.13*under-.13*toe)[~green,None]
            elif name in MASONRY:
                # Moss collects on the shaded portions of the seam at grade.
                base = np.clip(1-3.5*height+.18*np.cos(4*x+3*z),0,1)
                rgb *= 1-base[:,None]*(.21,.09,.24)
                rgb *= (1+.065*up-.15*under)[:,None]
                if name == "rock" and uv is not None and uv.dtype.kind == "f":
                    uv[:] = np.rint(uv*1.85*1024)/1024
            elif name in CLOTH:
                fold = np.cos((z if name=="laundry" else x)*22 + .31*y)
                gain = .077*fold - .13*under + .045*up
                if name=="lantern":
                    gain = .051*np.cos(y*92)-.22*(np.abs(height-.50)>.40)
                rgb *= (1+gain[:,None])
            else:
                rgb *= (1-.20*toe-.13*under+.08*up)[:,None]
                rgb += toe[:,None]*(.036,.021,.009)
            color[:,:3] = np.rint(np.clip(rgb,0,1)*255)*(mx//255)
    (out/path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source","output","textures"):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    if args.source.resolve()==args.output.resolve():
        parser.error("use a separate output directory")
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    for src in sorted(args.source.glob("*.glb")):
        if ".impostor." not in src.name:
            finish(src,args.output)
    signage(args.textures)
