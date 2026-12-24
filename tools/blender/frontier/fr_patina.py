"""Bake the final Frontier props into an independent populated staging directory.

Run after street.py, fr_landforms.py, and fr_drylands.py. Pass two asset
roots, the untouched export and a separate destination. This updates only
colours and UVs. Index order and AO sidecars are preserved throughout.
Requires NumPy, Pillow, etcpak and Noto Serif Condensed ExtraBold.
"""

import argparse
import json
import os
from pathlib import Path
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from finish import RECT, accessor, atlas, components, etc_mips


# The first three boards use their actual long, shallow proportions. The
# recovered chart beneath them carries a continuous weathered bark strip.
SIGNS = {
    "house_0": ("MINERS BANK", (52, 51, 44), (235, 218, 170)),
    "house_1": ("GENERAL STORE", (58, 90, 81), (252, 230, 177)),
    "house_3": ("SALOON", (122, 52, 38), (247, 220, 159)),
    "house_4": ("JAIL", (66, 65, 58), (228, 208, 153)),
    "house_6": ("BARBER", (201, 187, 148), (90, 49, 33)),
    "house_7": ("POST OFFICE", (46, 75, 89), (243, 219, 171)),
    "house_10": ("FEED & GRAIN", (126, 81, 43), (252, 224, 162)),
}
BARK = (0, 832, 768, 64)
SHORT = ("house_0", "house_1", "house_3")


def chart(image, rect, value, gutter=6):
    x, y, w, h = rect
    inner = Image.fromarray(np.uint8(np.clip(value, 0, 255))).resize((w-2*gutter, h-2*gutter), Image.Resampling.LANCZOS)
    padded = np.pad(np.asarray(inner), ((gutter, gutter), (gutter, gutter), (0, 0)), mode="edge")
    image.paste(Image.fromarray(padded), (x, y))


def board(page, name, font):
    caption, ground, paint = SIGNS[name]
    left, top, width, height = RECT["fascia_" + name]
    rect = (left, top, width, 64 if name in SHORT else height)
    base = page.crop((left+7, top+7, left+width-7, top+height-7)).convert("L")
    w, h = 740, 160 if name in SHORT else 224
    grain = np.asarray(base.resize((w, h)), float)
    grain -= grain.mean()
    mask = Image.new("L", (w, h))
    pen = ImageDraw.Draw(mask)
    # A rubbed double rule and lozenges flank the brush lettering.
    for inset in (10, 19):
        pen.rectangle((inset, inset, w-1-inset, h-1-inset), outline=186, width=4 if inset == 10 else 2)
    for x in [51, w-52]:
        pen.polygon([(x-17, h//2), (x, h//2-18), (x+17, h//2), (x, h//2+18)], fill=226)
    bounds = font.getbbox(caption)
    letters = Image.new("L", (bounds[2]-bounds[0], bounds[3]-bounds[1]))
    ImageDraw.Draw(letters).text((-bounds[0], -bounds[1]), caption, font=font, fill=255)
    lettering = letters.resize((w-184, int(h*.52)), Image.Resampling.LANCZOS)
    mask.paste(lettering, (92, (h-lettering.height)//2))
    pigment = np.asarray(mask, float)/255
    wear = np.clip(.93 + .009 * grain, .46, 1)
    strength = (pigment * wear)[:, :, None]
    keyline = np.roll(pigment, (5, 3), axis=(0, 1))
    surface = ground + (1.42*grain - keyline*38)[:, :, None]
    result = surface * (1-strength) + (paint + .68*grain[:, :, None])*strength
    chart(page, rect, result)


def bark():
    # Long channels open and rejoin along the grain. Bundles split into
    # smaller plates. Fine checks are quieter than the primary furrows.
    rng = np.random.default_rng(603)
    y, x = np.mgrid[0:208, 0:2268]

    def field(nx, ny):
        seed = Image.fromarray(rng.standard_normal((ny, nx)).astype("f"))
        return np.asarray(seed.resize((x.shape[1], x.shape[0]), Image.Resampling.BICUBIC))

    t = y + 3.4 * field(11, 6) + 1.8 * field(35, 12) + .78 * field(120, 22)
    fissure = np.zeros(x.shape)
    for row in range(-2, 15):
        centre = 16*row + 5.8*np.sin(x*.011 + row*5.43) + 2.2*np.sin(.037*x + row)
        dist = t - centre
        split = np.clip(.58 + .50*np.sin(.015*x + row*3.47) + .23*np.cos(.041*x), .16, 1)
        fissure += split * (24*np.exp(-((dist-4)/2.8)**2) - 83*np.exp(-(dist/2.35)**2))
    grain = field(60, 145)*9 + field(34, 29)*15 + field(200, 70)*6 + field(10, 7)*11
    weather = np.clip(field(18, 9), -.5, 1.7)
    return ([142, 109, 82] + (grain + fissure)[:, :, None]
            + weather[:, :, None]*[2, 9, 14])


def town_sheet(textures):
    page = atlas(textures)
    font = ImageFont.truetype(os.environ.get("FRONTIER_FONT", "NotoSerif-CondensedExtraBold.ttf"), 158)
    for name in SIGNS:
        board(page, name, font)
    chart(page, BARK, bark())

    # Light at the skyward edge of the existing glass, with a shaded
    # jamb and a quieter folded curtain behind the lower pane.
    for rect in ("pane", "ashlar", "tin", "strata", "wood", "pigmented_wood", "ribs", "pear"):
        left, top, width, height = RECT[rect]
        source = page.crop((left+6, top+6, left+width-6, top+height-6))
        rgb = np.asarray(source, float)
        h, w = rgb.shape[:2]
        y, x = np.mgrid[0:h, 0:w]
        u = x/(w-1)
        v = y/(h-1)
        if rect == "pane":
            reveal = np.minimum.reduce([u, v, 1-u, 1-v])
            light = np.clip((.77-v)/.47, 0, 1) * np.clip(reveal/.11, 0, 1)
            rgb += (light * (.68 + .28*np.cos(u*4.7)))[:, :, None]*[16, 29, 38]
            rgb += (np.sin(41*u + v*.63)*np.clip(3*v-1.4, 0, 1))[:, :, None]*[7, 6, 4]
            rgb *= (.72 + .28*np.clip(reveal/.041, 0, 1))[:, :, None]
        elif rect == "ashlar":
            # The old chip contrast repeated the same white divot on every block.
            edge = np.minimum.reduce((x, y, w-1-x, h-1-y))
            rgb = 208 + (rgb-208)*(.9-.41*np.clip((edge-3)/7, 0, 1))[:, :, None]
        elif rect == "tin":
            # Disturbed zinc coating and a dark turned edge around the nail heads.
            for sy in (12, h-14):
                for sx in range(12, w-3, 36):
                    r = np.hypot(x-sx, y-sy)
                    rgb += (np.clip(2.9-r, 0, 1)*-53 + np.clip(1.8-np.hypot(x-sx+.6,y-sy+.65),0,1)*60)[:, :, None]
        elif rect == "strata":
            # Iron-rich sandstone with narrow eroded beds and cross joints.
            seam = v*10.1 + .095*np.sin(u*11) + .036*np.cos(u*37) + .33*u
            shade = 11*np.sin(seam*2.7) - 44*np.clip((np.cos(6.283*seam)-.86)*7, 0, 1)
            shade += 13*np.clip((np.cos(6.283*seam+.58)-.88)*9, 0, 1)
            shade -= 24*np.clip((np.cos(74*u + .78*np.sin(v*9) + 2*v)-.975)*40, 0, 1)*np.clip(np.sin(seam*1.5),0,1)
            rgb = rgb*[.95, .88, .84] + shade[:, :, None]
        else:
            detail = rgb - np.asarray(source.filter(ImageFilter.GaussianBlur(2.4)), float)
            rgb += detail * (.16 if rect in ("wood", "pigmented_wood") else .29)
        chart(page, RECT[rect], rgb)
    page.save(textures/"frontier.jpg", quality=90, optimize=True, subsampling=0)
    etc_mips(textures/"frontier.etc", page)
    return page


def read(source):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20+length])
    primitive, = doc["meshes"][0]["primitives"]
    offset = length+28
    fields = {k: accessor(doc, data, offset, i) for k, i in primitive["attributes"].items()}
    indices = accessor(doc, data, offset, primitive["indices"]).reshape(-1, 3)
    return data, fields, indices


def town_rock(name, p, normals, c, uv, triangles):
    # Use the dominant plane for exposed caps. Projection along the vertical
    # alone previously collapsed the top triangles into striped lines.
    mesa = name.startswith("mesa_") or name == "pillar"
    root = p.min(0)
    extent = np.ptp(p, axis=0).clip(.001)
    x, y, z = ((p-root)/extent).T
    for ids in components(triangles, len(p)):
        normal = np.abs(normals[ids].mean(0))
        axis = int(np.argmax(normal))
        if mesa and axis != 1:
            continue
        if name == "gravel" and uv[ids,0].mean() > 870:
            continue
        a, b = ((z, 1-y), (x, z), (x, 1-y))[axis]
        u = .07+.85*a[ids] + .032*b[ids]
        v = .08+.82*b[ids] - .044*a[ids]
        if name == "gravel":
            # Spread the existing small stones across the mineral chart.
            u = (u + .68*(u - u.mean())).clip(.01,.99)
            v = (v + .68*(v - v.mean())).clip(.01,.99)
        uv[ids] = np.column_stack((262.5+243*u, 390.5+179*v))
    bed = np.sin(18*y + 1.24*x - .72*z)
    stain = np.sin(20*x + 1.8*y) * np.cos(13*z + 2.4*y)
    up = normals[:,1].clip(0,1)
    gain = .95 + .067*bed + .07*stain + .08*up - .16*np.clip(1-5*y,0,1)
    c *= gain[:, None]
    if not mesa:
        c *= [1, .94, .90]


def town_mesh(name, p, normal, c, uv, t):
    x, y, z = p.T
    if name in SHORT:
        left, top, width, height = RECT["fascia_"+name]
        match = (uv[:,0]>left) & (uv[:,0]<left+width) & (uv[:,1]>top) & (uv[:,1]<top+height)
        uv[match,1] = top+6.5 + (uv[match,1]-top-6.5)*51/115
    if name in ("deadtree", "sage"):
        # Follow the transported cross sections authored by fr_drylands.
        for i, ids in enumerate(components(t, len(p))):
            if uv[ids,0].mean() > 256:
                continue
            longitudinal = np.clip((uv[ids,0]/1024-.016)/.216, 0, 1)
            across = np.clip((uv[ids,1]/1024-.025)/.134, 0, 1)
            length = np.linalg.norm(np.ptp(p[ids], axis=0))
            span = np.clip(length*.26, .14, 1.)
            offset = (.382*i % 1.)*(1-span)
            if name == "deadtree":
                # Every ring shares its final edge. Fold across the strip
                # between neighbouring sides instead of pinching the UVs at
                # the front and back of the stem. Odd rings close at midspan.
                sides = int(np.count_nonzero(longitudinal < .001))
                corner = np.arange(len(ids)) % sides
                across = np.where(corner % 2, .97, .03)
                if sides % 2:
                    across[corner == sides-1] = .50
                longitudinal = .54*longitudinal + .25 + .16*np.sin(corner*1.5+i)
                c[ids] *= (1.12 + .05*np.cos(2.2*corner))[:, None]
            uv[ids] = np.column_stack((7+754*(offset+span*longitudinal), 839+50*across))
            c[ids] *= (.83+.17*np.clip(y[ids]*1.2,0,1))[:,None]
        return
    if name.startswith(("rock_", "mesa_")) or name in ("pillar","gravel"):
        town_rock(name, p, normal, c, uv, t)
        return
    # Crossgrain shades the ends, seams darken below the supporting members.
    # Preserve every painted trim, paper tag and the colour of the lamp glass.
    wood = ((uv[:,0]<256) & (uv[:,1]<192)) | ((uv[:,0]>768) & (uv[:,1]>768) & (uv[:,1]<896))
    foot = np.clip((.29-y)/.40,0,1)
    underside = np.clip(-normal[:,1],0,1)
    if name == "walk":
        # The plank ends meet the lengthwise stringers at z = ±0.5.
        foot = .76*np.clip((np.abs(z)-.29)*4.7,0,1)
    shade = 1 + .04*np.sin(5.7*x+2.3*z+1.7*y) - .20*foot - .10*underside
    if name == "barrel":
        shade -= .14*np.exp(-((y-.13)/.043)**2) + .14*np.exp(-((y-.65)/.043)**2)
    c[wood] *= shade[wood,None]
    if name in ("cactus","saguaro","pear"):
        skin = ((uv[:,1]>384) & (uv[:,1]<576) & (uv[:,0]>768)) | ((uv[:,1]>576) & (uv[:,1]<768) & (uv[:,0]<256))
        factor = .92 + .07*np.sin(y*5 + x*4) - foot*.16
        c[skin] *= factor[skin,None]
    if name == "chest":
        # Brass hardware was a single square of flat colour.
        brass = (uv[:,0]>880) & (uv[:,0]<912) & (uv[:,1]>930)
        c[brass] *= (.83+.16*np.cos(51*y[brass] + 3*x[brass])+.03*normal[brass,1])[:,None]


def race_mesh(name, p, normal, c, uv):
    x, y, z = p.T
    if name == "quiver_tree":
        # Long ochre bark ridges and a darker fork on the untextured trunk.
        wood = c[:,0] > c[:,1]*1.12
        axis = np.arctan2(normal[:,2],normal[:,0])
        vein = np.sin(4.1*axis+y*2.4) + .7*np.sin(6*axis-y*.7)
        tone = .94+.137*vein - .22*np.exp(-((y-1.98)/.23)**2) - .17*np.clip(1-3*y,0,1)
        c[wood] *= tone[wood,None]*[1, .97, .93]
    elif name == "debris":
        # The source is an overhead photograph of gravel. Keep the paired
        # colour and normal textures in register across the reduced triangles.
        extent = np.ptp(p,axis=0).clip(.0001)
        uv[:] = (.012+.976*((p-p.min(0))/extent)[:,[0,2]])*1024
    else:
        # Mineral bands retain a common elevation on both sides of the bend.
        bed = y + .064*x + .032*z
        crust = np.clip(np.cos(9*bed+.24*np.sin(3*x))*.78+.28,0,1)
        oxide = .5+.5*np.cos(2.38*x-.81*y+2.12*z)
        exposure = np.clip(normal[:,1],-.72,1)
        tone = .98 + .09*exposure -.134*crust + .056*oxide
        c *= tone[:,None]
        c[:,2] *= .91+.12*oxide


def bake(source, output):
    textures = output/"textures"
    textures.mkdir(parents=True, exist_ok=True)
    town_sheet(textures)
    targets = {
        "frontier": set(SHORT) | {"deadtree","sage","barrel","chest","box","crate","bench","fence","walk","pole",
                                 "watertower","headframe","orebin","windmill","cactus","saguaro","pear","pillar","gravel"},
        "frontier_ph": {"quiver_tree","blocks","shard","slab","spire","talus"},
        "frontier_bend": {"bend_block", "bend_cliff", "bend_shelf"},
        "frontier_sections": {"debris"},
    }
    for kit, names in targets.items():
        folder = output/"props"/kit
        folder.mkdir(parents=True, exist_ok=True)
        for path in sorted((source/"props"/kit).glob("*.glb")):
            name = path.name.split(".")[0]
            if kit != "frontier" and name not in names:
                continue
            data, attrs, tri = read(path)
            p, n, rgba = (attrs[k] for k in ("POSITION","NORMAL","COLOR_0"))
            colour = rgba[:,:3].astype(float)
            tex = attrs.get("TEXCOORD_0")
            scale = 1024/(65535 if tex is not None and tex.dtype==np.uint16 else 1)
            uv = tex.astype(float)*scale if tex is not None else None
            if kit == "frontier":
                if name in names or name.startswith(("mesa_", "rock_")):
                    town_mesh(name, p, n, colour, uv, tri)
                # Snap coordinates by at most 1/16 of a texel to make
                # repeated board and stone edges compress together.
                uv = np.rint(uv*8)/8
            else:
                race_mesh(name, p, n, colour, uv)
            # A small stable palette keeps flat timber and mineral seams
            # compact when packed, leaving the grain in the existing sheet.
            step = {"frontier": 4, "frontier_sections": 1}.get(kit, 6)
            rgba[:,:3] = np.clip(np.rint(colour/step)*step, 0, 255)
            if tex is not None:
                tex[:] = np.rint(uv/scale) if tex.dtype == np.uint16 else uv/scale
            (folder/path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Keep the separate original export for future regeneration.")
    bake(args.source, args.output)
