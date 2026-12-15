"""Finish existing Forest GLBs in a staging directory. Keep AO order and all alpha masks.

Pass the pre-finish props/forest directory and a separate destination. The embedded
PNG is the last view in these exports. Android sidecars use the existing ETCgen
recipes, which must be refreshed from the newly exported GLBs before packaging.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from forest_sprays import race_sprays
from gltf import png_bytes
TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / 'blender/islandkit'))
from harbour import accessor
import etcgen

TREES = ('pine_hp', 'pine', 'pines', 'oak', 'birch', 'young', 'bush', 'maple')
# Evergreen, larch, and fresh deciduous foliage have different needle/leaf values.
# The final number is the median green of the completed, shaded distant crown.
TONES = {'pine_hp': (0.78, 0.47, 86), 'pines': (.74, .47, 78), 'pine': (.86, .50, 86),
         'young': (.78, .35, 83), 'oak': (.78, .39, 83), 'birch': (.83, .39, 98),
         'bush': (.81, .36, 91), 'maple': (1.12, .27, 147)}


def blur(values, radius):
    data = np.uint8(np.clip(values, 0, 255))
    return np.asarray(Image.fromarray(data).filter(ImageFilter.GaussianBlur(radius)), np.float32)


def with_mask(rgb, original, pad):
    # Keep a colour apron around the cutout. The rest of the fully clear space
    # needs only the mean edge colour, which packs more tightly on both targets.
    a = original[..., 3]
    rgb = np.clip(rgb, 0, 255)
    rgb[blur(a, pad) < 1] = rgb[a > 114].mean(axis=0)
    return Image.fromarray(np.dstack([np.uint8(rgb + .5), a]))


def needles(name, src, fir):
    data = np.asarray(src)
    alpha = data[..., 3].astype(float)
    if name == 'pine_hp':
        # Borrow only the spruce spray's colour. Keeping the imported cutout
        # exactly retains coverage at each mip, even on the mobile distant card.
        spray = np.asarray(etcgen.dilate(race_sprays(fir)))
        rgb = np.array(spray[..., :3], float)
        rgb[:178] = data[:178, :, :3]
        relief = (data[..., 1].astype(float) - 46) * .54
    else:
        rgb = np.array(data[..., :3], float)
        relief = (rgb[..., 1] - blur(rgb[..., 1], 3)) * .18
    # Sparse exposed tips and tight, darker branch cores are visible even
    # after individual needles have merged in the distance.
    outer = 1 - blur(alpha, 24) / 255
    tone = rgb[..., 1]
    light = tone * (dict(pine_hp=.90, pine=.82, pines=1.05)[name] + .37 * outer) + relief
    r, b, _ = TONES[name]
    fresh = np.clip((light-70)/90, 0, 1)
    tint = np.stack([(r + .11*fresh)*light - 4, light, (b - .10*fresh)*light + 5], axis=2)
    wood = rgb[..., 0] > rgb[..., 1]*1.04
    tint[wood] = rgb[wood] * [.92, .94, .96]
    return with_mask(tint, data, 2)


def far_crown(name, src):
    data = np.asarray(src)
    rgb = data[..., :3].astype(float)
    r, g, b = rgb.transpose(2, 0, 1)
    a = data[..., 3].astype(float)
    red, blue, target = TONES[name]
    # Preserve the original trunks. The autumn tree is gold rather than green.
    leaf = (g > r*.89) & (g > b*1.37) if name != 'maple' else (g > 70) & (b < g*.55)
    ref = np.median(g[leaf & (a > 114)])
    # Masked low-pass fields describe the exposed shell and smaller leaf
    # clusters. A local difference adds depth inside the silhouette, without
    # baking a sun direction into the rotated instances.
    size = src.height / 256
    wide = blur(a, size*9) / 255
    small = blur(a, size*2) / 255
    local = blur(g*a/255, size*3) / np.maximum(.06, blur(a, size*3)/255)
    y = np.arange(src.height)[:, None]/src.height
    contour = np.clip(1.1 - .35*wide + .42*(wide-small) + .29*(.6-y), .56, 1.42)
    tone = (g / max(1,ref)) ** .82 * target
    power = .45 if name == 'maple' else 1.25
    value = np.clip((tone + power*(g-local))*contour, 12, 230)
    tip = np.clip((value-60)/100,0,1)
    tint = np.stack([(red+.13*tip)*value-5, value, (blue-.08*tip)*value+5], axis=-1)
    tint[~leaf] = rgb[~leaf]*[.94,.98,1.05]
    return with_mask(tint, data, 2)


def crown_colors(name, pos, colors):
    p = pos.astype(float)
    x, y, z = p.T
    h = (y-y.min()) / max(np.ptp(y), .01)
    rad = np.hypot(x,z)
    cone = name in ('pine', 'pine_hp', 'pines')
    radius = np.quantile(rad,.94) * (1.04 - .59*h if cone else 1)
    exterior = np.clip(rad / radius, 0, 1)
    # World-space branch groups survive the mesh simplification chain.
    mass = np.sin(2.9*x+2.1*z+4.1*y) * np.cos(1.7*z-3.3*y)
    light = .75 + .23*exterior + .13*h + .12*mass
    rgb = colors[:, :3].astype(float)
    if cone:
        rgb *= {'pine_hp':1.03, 'pine':1.15, 'pines':1.30}[name]
    elif name != 'maple':
        r, b, _ = TONES[name]
        g = rgb[:, 1]*dict(bush=1.44, young=1.63, oak=1.59, birch=1.14)[name]
        rgb = .25*rgb + .75*np.column_stack(((r + .11*exterior)*g, g, b*g+6))
        if name == 'birch':
            # Keep backlit birch leaves green beside the Forest Camp grid.
            rgb[:,0] *= .89
            rgb *= (1 - .15*np.clip((rgb[:,1]-90)/40,0,1))[:,None]
    colors[:, :3] = np.uint8(np.clip(rgb*light[:,None]+.5,0,255))


def save(out, doc, blob, replacement=None):
    if replacement is not None:
        view = doc['bufferViews'][doc['images'][-1]['bufferView']]
        start = view['byteOffset']
        assert 0 <= len(blob)-start-view['byteLength'] < 4
        packed = png_bytes(replacement)
        blob = blob[:start] + packed
        view['byteLength'] = len(packed)
        doc['buffers'][0]['byteLength'] = len(blob)
        blob += b'\0'*(-len(blob)%4)
    header = json.dumps(doc,separators=(',',':')).encode()
    header += b' '*(-len(header)%4)
    out.write_bytes(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(blob), len(header), b'JSON')
                    + header + struct.pack('<I4s',len(blob), b'BIN\0') + blob)


def finish(source, dest):
    assert source.resolve() != dest.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    fir = etcgen.glb_image(source/'pines.glb',2)
    for name in TREES:
        for suffix in ('', '.lod1', '.lod2', '.impostor'):
            path = source/f'{name}{suffix}.glb'
            doc, binary = etcgen.read_glb(path)
            blob = bytearray(binary)
            image = None
            if suffix == '.impostor':
                image = far_crown(name, etcgen.glb_image(path,0))
            else:
                part = next(p for p in doc['meshes'][0]['primitives'] if p['material']==1)
                attrs = part['attributes']
                crown_colors(name, *(accessor(doc,blob,0,attrs[k]) for k in ('POSITION','COLOR_0')))
                if not suffix and name in ('pine_hp','pine','pines'):
                    image = needles(name, etcgen.glb_image(path,len(doc['images'])-1), fir)
            save(dest/path.name, doc, blob, image)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('dest',type=Path)
    args = parser.parse_args()
    finish(args.source, args.dest)
