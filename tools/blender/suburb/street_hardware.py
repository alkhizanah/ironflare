"""Bake the Japan kit after street_materials.py into separate prop and texture directories.

Keep the existing geometry, AO order and paint layers. Reuse the condenser, glass and
access door charts from matlib.shopglass and repack just the vending column of signage.
"""
import argparse
import json
from pathlib import Path
import struct

import numpy as np

from finish import accessor, signage
from harbour import components


def vending(p, uv, rgb, islands):
    # Remap the original print and cans. Simplified seams which crossed into
    # unrelated lettering are painted enamel, as are the unprinted returns.
    for ids in islands:
        x, y, z = p[ids].T
        u, v = uv[ids].T * 256
        w, h, depth = np.ptp(p[ids], axis=0)
        if z.max() < -.3 and h > 1.4 and w > .85:
            uv[ids, 0] = (218 - 60*x) / 256
            uv[ids, 1] = (112 + 88*np.clip((1.79-y)/1.68, 0, 1)) / 256
        elif (v >= 180).all():
            uv[ids, 1] = (204 + (v-180)*48/70) / 256
        elif (u >= 186).all() and (v <= 175).all() and abs(x.mean()) > .49:
            uv[ids, 1] = (4 + (v-7)*104/168) / 256
        elif abs(z.mean()-.3535) < .001 and depth < .001 and w > .55 and .38 < h < .42:
            # Fresh-air intake below the display, inside the moulded frame.
            uv[ids] = np.column_stack((218 + 78*(x+.17), 166 + 68*(.7577-y))) / 256
        else:
            uv[ids] = (.008, .008)
        if z.min() > .375 and y.max() < .25 and w > .6:
            rgb[ids] = (70, 83, 88) + (y[:, None]-.13)*(650, 630, 615)


def hardware(name, p, n, uv, rgb, layer, islands):
    for ids in islands:
        x, y, z = p[ids].T
        w, h, d = np.ptp(p[ids], axis=0)
        face = n[ids, 2].mean()

        def panel(across, height):
            layer[ids] = 16
            uv[ids] = np.column_stack((6+116*across, 250-140*height)) / 256

        if name == 'ac':
            # Narrow corrugated fins run vertically behind the three rear stays.
            if face < -.9 and z.max() < -.17 and w > .6 and h > .3:
                layer[ids] = 38
                uv[ids] = np.column_stack(((x+.37)*4/.72, (y-.1277)/.38))
                rgb[ids] = (92, 108, 113) * (.86 + .45*y[:, None])
            elif face > .95 and np.all(abs(z-.157) < .001) and x.max() < .04:
                layer[ids] = 16
                uv[ids] = np.column_stack((160+128*(x+.14), 225-128*(y-.3177))) / 256
                rgb[ids] = (122, 130, 130)
            elif face > .95 and np.all(abs(z-.147) < .001) and w > .18:
                panel((x-.18)/.20, (y-.1377)/.38)
            elif face > .95 and np.all(abs(z-.157) < .001) and x.min() > .18:
                rgb[ids] = (54, 64, 68) if w > .10 else (50, 119, 144)
        elif name == 'meter':
            if face > .95 and np.all(abs(z-.134) < .001) and w > .35:
                panel((x+.19)/.38, (y-.11)/.46)
            elif face > .95 and np.all(abs(z-.149) < .001) and w > .20:
                layer[ids] = 16
                uv[ids] = np.column_stack((128+730*x, 6+570*(.50-y))) / 256
                rgb[ids] = (89, 121, 137)
            elif face > .95 and np.all(abs(z-.17) < .001):
                rgb[ids] = (184, 57, 25)
            elif face > .95 and np.all(abs(z-.14) < .001):
                rgb[ids] = (70, 81, 84)
        elif name == 'wheelie':
            # Rolled rim, moulded rear recess and darker contrasting lid.
            if face < -.65 and z.max() < -.23 and h > .72 and w > .4:
                panel(np.clip(.5-x/.51, 0, 1), np.clip((y-.111)/.848, 0, 1))
            if y.min() >= 1.0 or (z.min() > .31 and y.min() > .96):
                rgb[ids] *= (.45, .67, .75)
            elif y.min() > .09 and y.max() < 1.01 and w > .35:
                rgb[ids] *= (.78, .98, .93)
        elif name == 'shutter':
            # Only the curtain rolls. The hood, guide tracks and sill are
            # continuous painted steel. Phase the fine seams to the 60 mm ribs.
            if (h > .6 and w < .3) or y.min() > 2.14 or y.max() < .12:
                layer[ids] = 30
            elif w > 3.5 and abs(face) > .8 and y.max() <= 2.17:
                uv[ids, 1] = y/.72
                rgb[ids] = (171, 178, 177) * (
                    .80 + .17*np.clip(y/.52, 0, 1) + .055*(z > .05)
                )[:, None]
            elif face > .9 and .18 < w < .22 and y.min() > 1.9:
                rgb[ids] = (58, 64, 65)


def bake(path, output):
    data = bytearray(path.read_bytes())
    size, = struct.unpack_from('<I', data, 12)
    doc = json.loads(data[20:20+size])
    part, = doc['meshes'][0]['primitives']

    def stream(index):
        return accessor(doc, data, size+28, index)

    p, n, c, uv = [stream(part['attributes'][k]) for k in
                   ('POSITION', 'NORMAL', 'COLOR_0', 'TEXCOORD_0')]
    faces = stream(part['indices']).reshape(-1, 3)
    islands = components(faces, len(p))
    scale = np.iinfo(c.dtype).max
    rgb = c[:, :3].astype(float)*255/scale
    layer = np.rint(c[:, 3].astype(float)*64/scale).astype(int)
    original = layer.copy()
    name = path.name.split('.')[0]
    if name == 'vending':
        vending(p, uv, rgb, islands)
    else:
        hardware(name, p, n, uv, rgb, layer, islands)
    changed = layer != original
    c[changed, 3] = np.rint(layer[changed]*scale/64)
    c[:, :3] = np.rint(np.clip(rgb, 0, 255))*(scale//255)
    assert np.isfinite(uv).all()
    assert not np.any((np.ptp(layer[faces], axis=1) > 0) & changed[faces].any(1))
    (output/path.name).write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'output', 'textures'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('Use a separate output directory.')
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    for name in ('ac', 'meter', 'shutter', 'wheelie', 'vending'):
        for path in sorted(args.source.glob(name+'.*glb')):
            bake(path, args.output)
    signage(args.textures, service=True)
