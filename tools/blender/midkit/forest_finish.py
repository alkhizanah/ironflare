"""Finish the non-tree Forest Camp kit after the material-layer and LOD exports.

Usage: python forest_finish.py original_model_directory output_model_directory texture_directory
Uses only the existing UV and vertex colour accessors, preserving the AO sidecars.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from surface_relief import shade as surface_relief
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / 'islandkit'))
from harbour import accessor, components
sys.path.insert(0, str(ROOT / 'tools/tracks/scan'))
from pack import write_etc
from forest_roofs import ATLAS_SIZE, add_roofs, roof_material, roof_uv
from forest_joinery import deck_strips, end_grain

SKIP = {'oak', 'pine', 'pines', 'maple', 'young', 'birch', 'flower', 'tent', 'walltent'}
TILES = ('cedar', 'silver', 'bark', 'end', 'shake', 'seam', 'granite', 'stone',
         'linen', 'olive', 'rust', 'pane', 'leaf', 'fern', 'neutral', 'boards')
TILE_SIZE = 128
PAD = 4
FINISHES = {
    'cedar': (169, 119, 82),
    'silver': (162, 141, 114),
    'bark': (119, 81, 59),
    'end': (196, 157, 104),
    'granite': (122, 127, 126),
    'stone': (115, 113, 105),
    'pane': (88, 119, 143),
}


def build_atlas(dest, *, hardware=False):
    sheet = Image.open(HERE / 'camp_surfaces.jpg').convert('RGB')
    atlas = Image.new('RGB', (512, 512))
    for i, name in enumerate(TILES):
        x, y = i % 4 * 256, i // 4 * 256
        patch = sheet.crop((x + 9, y + 9, x + 247, y + 247)).resize((120, 120), Image.Resampling.LANCZOS)
        if name == 'neutral':
            patch = Image.new('RGB', patch.size, 'white')
        elif name == 'boards':
            # Fit four locally weathered boards to the whole face, including
            # overlapping pieces in the base mesh and its simplified LOD.
            base = sheet.crop((265, 12, 503, 244))
            strips = []
            for row, offset in enumerate((14, 65, 34, 98)):
                board = base.crop((offset, 36*row, offset+127, 36*row+32)).resize((120, 30))
                grain = np.asarray(board).astype(float)
                grain[0] *= .73
                grain[1] *= 1.09
                strips.append(grain)
            patch = Image.fromarray(np.uint8(np.clip(np.vstack(strips), 0, 255)))
        if name in {"cedar", "silver", "end", "bark", "granite", "stone", "boards"}:
            patch = Image.fromarray(surface_relief(patch, depth=15, radius=4.0))
        if name in FINISHES:
            # Fit the average finish before edge padding. Keep the existing
            # grain and soften the mineral flecks that sparkle in distant mips.
            rgb = np.asarray(patch, dtype=float)
            relief = rgb - rgb.mean(axis=(0, 1))
            strength = .76 if name in ('granite', 'stone') else .92
            patch = Image.fromarray(np.uint8(np.clip(FINISHES[name] + strength * relief, 0, 255)))
        padded = np.pad(np.asarray(patch), ((PAD, PAD), (PAD, PAD), (0, 0)), mode='edge')
        atlas.paste(Image.fromarray(padded), (i % 4 * TILE_SIZE, i // 4 * TILE_SIZE))
    atlas = add_roofs(atlas, sheet)
    deck_strips(atlas, sheet)
    end_grain(atlas)
    if hardware:
        from forest_hardware import hardware_charts
        hardware_charts(atlas, sheet)
    atlas.save(dest / 'forest_camp.jpg', quality=92, subsampling=0, optimize=True)
    write_etc(dest / 'forest_camp.etc', atlas)


def surface(name, layer, rgb, pts, n):
    center = pts.mean(axis=0)
    if name == 'kiosk' and n[2] > .86 and center[2] > .09 and 1.0 < center[1] < 2.15:
        return 'boards'
    if layer == 11 or layer == 17:
        if name in ('dead', 'fallen', 'roots', 'firewood', 'cordwood', 'stump'):
            return 'bark'
        return 'silver' if name in ('dock', 'bridge', 'fence', 'rack') or rgb[0] < rgb[1]*1.06 else 'cedar'
    if layer == 23 and name == 'dome':
        return 'rust' if rgb[0] > rgb[1] else 'olive'
    if layer in (3, 15) and rgb[1] > rgb[0] and center[1] > 2.5 and abs(n[1]) > .35:
        return 'seam'
    if layer in (14, 24):
        return 'granite' if name in ('rock', 'spire', 'boulder', 'stone') else 'stone'
    return {10:'pane', 12:'end', 22:'shake', 23:'linen', 31:'rust',
            32:'fern' if name == 'fern' else 'leaf', 36:'leaf'}.get(layer, 'neutral')


def fit(values, length, seed):
    width = np.ptp(values)
    span = min(1, width / length)
    return (values - values.min()) * span / max(width, .00001) + (1-span)*seed


def chart(name, tile, p, n):
    x, h, z = p.T
    if tile == 'boards':
        return .5+x/1.5, (2.0-h)/.95
    if tile == 'neutral':
        return np.full(len(p), .5), np.full(len(p), .5)
    if tile in ('cedar', 'silver', 'bark'):
        axes = np.argsort(np.ptp(p,axis=0))
        a, b = p[:, axes[-1]], p[:, axes[-2]]
        scale = 2.4
    else:
        orientation = np.abs(n)
        # One planar chart per connected surface, including intact rock hulls.
        drop = np.argmax(orientation) if np.max(orientation) > .08 else np.argmin(np.ptp(p,axis=0))
        a, b = [(z,-h), (x,z), (x,-h)][drop]
        scale = {'shake':2.6, 'seam':3.8, 'granite':2.7, 'stone':2.3, 'leaf':.88, 'fern':.68,
                 'end':.34, 'pane':.4}.get(tile, 2.1)
    seed = abs(np.sin(p.mean(axis=0) @ [2.39,.73,.57]))
    return fit(a,scale,seed),fit(b,scale,1-seed)


def paint(source, destination):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from('<I',data,12)[0]
    doc = json.loads(data[20:20+length])
    prim = doc['meshes'][0]['primitives'][0]
    name = source.name.split('.')[0]
    if name in SKIP:
        return
    attrs = prim['attributes']
    pts, normals, colors, uv = [accessor(doc,data,28+length,attrs[k]) for k in ('POSITION','NORMAL','COLOR_0','TEXCOORD_0')]
    idx = accessor(doc,data,28+length,prim['indices'])
    for group in components(idx,len(pts)):
        rgb = colors[group,:3].astype(float)
        normal = normals[group].mean(0)
        normal /= max(np.linalg.norm(normal), .001)
        code = round(np.median(colors[group,3])*64/255)
        layer = code//2 if code%2 == 0 else 32+code//2
        tile = roof_material(name, layer, pts[group], normal)
        if tile:
            texels = roof_uv(name, tile, pts[group], normal)
        else:
            tile = surface(name, layer, rgb.mean(0), pts[group], normal)
            u,v = chart(name,tile,pts[group],normal)
            i = TILES.index(tile)
            texels = np.clip(np.column_stack((u,v)),0,1)*119+4.5+np.array([i%4,i//4])*128
        uv[group] = np.rint(texels * (65535/np.array(ATLAS_SIZE)))
        if tile != 'neutral':
            lum = rgb @ [.27,.6,.13]
            ref = {'pane':76, 'cedar':130, 'silver':126, 'bark':100, 'stone':135,
                   'granite':130, 'leaf':122, 'fern':135, 'shake':104}.get(tile,145)
            strength = .13 if tile in ('boards','pane') else .38
            shade = np.clip(.47 + .55*lum/ref,.35,1)
            colors[group,:3] = np.rint(np.clip(shade[:,None]*(1+strength*(rgb/np.maximum(1,lum[:,None])-1)),0,1)*255)
        if tile == 'boards':
            colors[group,:3] = 234
        colors[group,3] = 255
    destination.write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('originals','output','textures'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    build_atlas(args.textures)
    for original in sorted(args.originals.glob('*.glb')):
        paint(original,args.output/original.name)
