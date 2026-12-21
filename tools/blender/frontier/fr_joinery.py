"""Fit weathered timber and forged straps after fr_patina.py.

Pass the patinated asset root (0092b726) and a separate staging root. Only
the shared atlas and affected Frontier meshes are emitted. Keep AO sidecars.
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from fr_patina import RECT, bark, chart, components, etc_mips, read, town_sheet

BARK = (0, 832, 512, 64)
TIMBER = (512, 832, 160, 32)
STRAP = (512, 864, 160, 32)
DECK = (672, 832, 96, 64)
STREET = {"barrel", "bench", "box", "chest", "crate", "fence", "headframe",
          "lantern", "orebin", "pole", "walk", "watertower", "windmill"}


def strip(page, metal):
    # At this scale the cut edge, oxidised seat and polished rivet crown
    # should survive the first two mip levels, without a black outline.
    source = "iron" if metal else "wood"
    left, top, _, _ = RECT[source]
    tile = page.crop((left+6, top+64, left+250, top+100)).resize((244, 20))
    rgb = np.asarray(tile, float)
    y, x = np.mgrid[:20, :244]
    edge = np.minimum(y, 19-y)
    end = np.minimum(x, 243-x)
    if metal:
        rgb = rgb * .66 + [21, 25, 29]
        rgb += (55*np.exp(-((y-1.6)/1.1)**2) - 28*np.exp(-((y-18)/1.7)**2))[..., None]
    else:
        grain = rgb @ [.24, .63, .13]
        tone = 182 + 1.18*(grain-grain.mean()) - 37*np.exp(-end/6)
        tone += 24*np.exp(-((y-2)/1.4)**2) - 45*np.exp(-edge/1.35)
        rgb = tone[..., None] * [1.045, .99, .91]
        # Checking runs in from the sawn ends, parallel to the fibres.
        for start, width in ((6, 37), (14, 23)):
            d = y-start-.62*np.sin(x*.22)
            rgb -= (76*np.exp(-(d/.79)**2)*np.clip(1-end/width, 0, 1))[..., None]
    for cx in (12, 231):
        r = np.hypot(x-cx, y-9.5)
        stain = np.exp(-(r/5)**2)
        rgb -= stain[..., None]*[18, 33, 38]
        rim = np.clip((3.8 if metal else 2.9)-r, 0, 1)
        cap = 102*np.exp(-((x-cx+.6)**2+(y-8.6)**2)/2.1)
        rgb += rim[..., None]*([47, 44, 41]+cap[..., None]-rgb)
    return rgb


def deck_board(page):
    # Broad faces get a denser chart. The two rows of nails sit above
    # the supporting joists of the boardwalk, recessed in the sawn face.
    wood = page.crop((88, 75, 172, 127)).convert("L")
    y, x = np.mgrid[:52, :84]
    grain = np.asarray(wood, float)
    tone = 180 + 1.16*(grain-grain.mean())
    tone -= 42*np.exp(-np.minimum(x, 83-x)/3.4)
    tone -= 38*np.exp(-np.minimum(y, 51-y)/1.45)
    tone += 27*np.exp(-((y-2.6)/1.4)**2)
    for cx, cy in ((6, 10), (6, 42), (77, 11), (77, 40)):
        r = np.hypot(x-cx, (y-cy)*.72)
        tone -= 52*np.exp(-(r/2.45)**2) + 81*np.clip(1.5-r, 0, 1)
        tone += 46*np.exp(-((x-cx+.4)**2+(y-cy+.9)**2))
    return tone[..., None]*[1.045, .99, .91]


def finish_sheet(directory):
    page = town_sheet(directory)
    chart(page, BARK, bark())
    chart(page, TIMBER, strip(page, False))
    chart(page, STRAP, strip(page, True))
    chart(page, DECK, deck_board(page))
    # Keep the whole pane in cell 13 for the building material selector.
    # The sky is visible only above the existing lace curtain and behind
    # the recessed frame. Keep the strongest light off the top jamb.
    glass = np.asarray(page.crop((262, 582, 506, 762)), float)
    sky = Path(__file__).resolve().parents[3]/"src/client/assets/sky/humid_cirrus.jpg"
    with Image.open(sky) as image:
        cloud = image.crop((1180, 295, 2140, 822)).resize((244, 180)).convert("L")
    y, x = np.mgrid[:180, :244]
    light = np.asarray(cloud.filter(ImageFilter.GaussianBlur(1.2)), float)
    mask = np.clip((126-y)/52, 0, 1)*np.clip(np.minimum(x, 243-x)/18, 0, 1)
    mask *= np.clip(y/31, 0, 1)
    glass += (mask*(25+.40*(light-light.mean())))[..., None]*[.84, 1., 1.08]
    chart(page, RECT["pane"], glass)
    page.save(directory/"frontier.jpg", quality=90, optimize=True, subsampling=0)
    etc_mips(directory/"frontier.etc", page)


def board_axes(points):
    # Independent quad corners can arrive in any order after simplification.
    # Reject tapered, sheared or collapsed faces and keep their original UVs.
    edges = points[1:]-points[0]
    lengths = np.linalg.norm(edges, axis=1)
    short, long, diagonal = np.argsort(lengths)
    width, length = lengths[short], lengths[long]
    if width < .036 or length < .13 or length/width < 2.3 or length/width > 18:
        return
    if np.linalg.norm(edges[short]+edges[long]-edges[diagonal]) > .012:
        return
    if abs(edges[short] @ edges[long]) > .11*width*length:
        return
    corners = np.zeros((4, 2))
    corners[[1+long, 1+diagonal], 0] = 1
    corners[[1+short, 1+diagonal], 1] = 1
    # Orient the bevel consistently even if LOD reorders the face.
    if edges[short, 1] > 0:
        corners[:, 1] = 1-corners[:, 1]
    return corners, length / width, width


def fit_strip(corners, ratio, rect):
    left, top, w, h = rect
    # Use just one fixing on short rails to keep the rivet heads round.
    if rect != DECK and ratio < 5:
        corners[:, 0] *= round(ratio*19)/(w-13)
    return [left+6.5, top+6.5] + corners*[w-13, h-13]


def finish_model(path, out):
    name = path.name.split(".")[0]
    if name not in STREET | {"sage", "deadtree"} and not name.startswith("house_"):
        return
    data, attrs, triangles = read(path)
    pos, color, tex = (attrs[key] for key in ("POSITION", "COLOR_0", "TEXCOORD_0"))
    scale = 1024/(65535 if tex.dtype == np.uint16 else 1)
    uv = tex.astype(float)*scale
    if name in ("sage", "deadtree"):
        mask = (uv[:, 0]<768) & (uv[:, 1]>832) & (uv[:, 1]<896)
        uv[mask, 0] = 7 + (uv[mask, 0]-7)*498/754
    else:
        for ids in components(triangles, len(uv)):
            if len(ids) != 4:
                continue
            points = pos[ids]
            u, v = uv[ids[0]]
            # Project one continuous lime roof across the bank and jail.
            # Preserve the subtle colour difference between adjacent runs.
            roof = {"house_0": 6.14, "house_4": 4.14}.get(name)
            if roof and np.max(abs(points[:, 1]-roof)) < .01 and np.ptp(points[:, 2]) > 8:
                uv[ids] = [128, 288] + points[:, [0, 2]]*[26, 15]
                continue
            raw = u < 256 and v < 192
            painted = u > 768 and 768 < v < 896
            metal = u > 768 and 576 < v < 768
            if not (raw or painted or metal):
                continue
            # The original barrel facets sampled the same few fibres on
            # every stave. Carry one section of grain from head to foot,
            # picking a new cut at each angular joint.
            if painted and name in ("barrel", "watertower") and np.ptp(points[:, 1]) > .12:
                barrel = name == "barrel"
                angle = np.arctan2(points[:, 2].mean(), points[:, 0].mean())
                width = points[:, 2]*np.cos(angle) - points[:, 0]*np.sin(angle)
                phase = (round(angle*(6 if barrel else 7)/np.pi)*23) % 61
                uv[ids, 0] = 1014 - (points[:, 1]-(0 if barrel else 6.56))*(295 if barrel else 85)
                uv[ids, 1] = 800 + phase + width*(263 if barrel else 70)
                continue
            axes = board_axes(points)
            if axes is None:
                continue
            corners, ratio, width = axes
            if width > .39:
                continue
            rect = STRAP if metal else DECK if ratio < 4.3 else TIMBER
            if round(points[:, 0].mean()*7.5) % 2:
                corners[:, 0] = 1-corners[:, 0]
            uv[ids] = fit_strip(corners, ratio, rect)
            # Preserve the original albedo and existing per-vertex occlusion.
            gain = [1., .97, .89] if metal else ([.81, .72, .67] if raw else [1.12, 1.18, 1.27])
            color[ids, :3] = np.clip(np.rint(color[ids, :3]*gain/4)*4, 0, 255)
    tex[:] = np.rint(uv/scale) if tex.dtype == np.uint16 else uv/scale
    if data != path.read_bytes():
        (out/path.name).write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate staging directory.")
    # The old bark strip occupied the whole row. A second pass would
    # shrink those UVs again and misinterpret the new timber as bark.
    _, walk, _ = read(args.source/"props/frontier/walk.glb")
    u, v = walk["TEXCOORD_0"].astype(float).T*(1024/65535)
    if np.any((u > 512) & (u < 768) & (v > 832) & (v < 896)):
        parser.error("The source already has fitted boards. Use the patinated export.")
    folder = args.output/"props/frontier"
    folder.mkdir(parents=True, exist_ok=True)
    textures = args.output/"textures"
    textures.mkdir(parents=True, exist_ok=True)
    finish_sheet(textures)
    for path in sorted((args.source/"props/frontier").glob("*.glb")):
        finish_model(path, folder)
