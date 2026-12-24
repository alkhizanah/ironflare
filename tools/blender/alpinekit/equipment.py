"""Final Alpine pass after the cabin and foliage bakes, including authored LODs.

The lift base and patrol station originally used identical wood swatches.
Share their UV space to fit equipment finishes without growing the atlas.
Input is the existing finished prop directory, output is a separate overlay.
"""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

BOARD = ('bench', 'picnic', 'chair', 'fence', 'skirack', 'toboggan')
LOGS = ('logs', 'cordwood', 'cabin', 'logcabin', 'barn', 'firepit', 'trough', 'starthut')


def equipment_charts(atlas):
    def paste(y, values):
        texels = np.uint8(np.clip(values, 0, 255))
        atlas.paste(Image.fromarray(np.pad(texels, ((6, 6), (6, 6), (0, 0)), mode='edge')), (768, y))

    # Painted cylindrical tank. Zinc mottling under the enamel, dark water
    # tracks below the two clamp bands, a riveted maker's plate and sight gauge.
    y, x = np.mgrid[:140, :244] + .5
    zinc = np.asarray(atlas.crop((833, 204, 923, 366)).resize((244, 140)), float)
    noise = zinc.mean(2) - zinc.mean()
    rng = np.random.default_rng(9912)
    level = 199 + noise*1.25 + rng.normal(0, 4, x.shape)
    for cx in (5, 78, 166, 239):
        dist = abs(x-cx)
        level -= 55*np.exp(-dist/10) + 35*np.exp(-dist/4)*np.clip((y-58)/55, 0, 1)
    rgb = level[..., None]*[.43, .66, .55]
    metal = (abs(x-122) < 25) & (abs(y-70) < 15)
    rgb[(abs(x-122) < 27) & (abs(y-71) < 16)] *= .42
    rgb[metal] = [173, 174, 154] + .7*noise[metal, None]
    rgb[metal & (y < 62)] = [198, 124, 41]
    for line, width in [(65, 34), (69, 29), (73, 18), (78, 26)]:
        rgb[(x > 105) & (x < 105+width) & (abs(y-line) < 1)] *= .43
    for cx in (100, 144):
        for cy in (58, 82):
            rgb[np.hypot(x-cx, y-cy) < 1.6] = [67, 69, 66]
    for h in range(37, 110, 6):
        rgb[(x > 28) & (x < (46 if h % 18 == 1 else 38)) & (abs(y-h) < 1)] = [201, 202, 168]
    paste(768, rgb)

    # Three separately cut slats, including a bevel and paired coach bolts.
    for row, start in enumerate((23, 77, 126)):
        grain = np.asarray(atlas.crop((6, start, 250, start+22)).resize((244, 20)), float)
        y, x = np.mgrid[:20, :244] + .5
        grain += [162, 121, 90] - grain.mean((0, 1))
        grain *= np.interp(np.minimum(y, 20-y), [.5, 1.5, 3, 6], [.54, 1.2, .93, 1])[..., None]
        for cx in (18, 226):
            r = np.hypot(x-cx, y-10)
            grain *= (1-.7*np.exp(-r*r/14))[..., None]
            grain[r < 2.2] = [83, 86, 82]
            grain[(r < 2.2) & (y < 10)] = [173, 179, 178]
        paste(920+32*row, grain)
    # Continue the edge of the last slat through the unused bottom eight rows.
    atlas.paste(atlas.crop((768, 1015, 1024, 1016)).resize((256, 8)), (768, 1016))


def finish(source, target):
    from finish import accessor, components
    data = bytearray(source.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+size])
    prim, = doc['meshes'][0]['primitives']
    pos, norm, uv, col = (accessor(doc, data, 28+size, prim['attributes'][k])
                          for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'))
    points = pos * np.array(doc['nodes'][0]['scale'])
    tex = uv.astype(float) * 1024/65535
    name = source.name.split('.')[0]
    base = (tex[:, 0] > 768) & (tex[:, 1] > 768)
    if base.any():
        assert name == 'base'
        tex[base, 0] -= 256
    for g in components(accessor(doc, data, 28+size, prim['indices']), len(pos)):
        pts = points[g]
        x, y, z = pts.T
        u, v = tex[g].T
        dx, dy, dz = np.ptp(pts, axis=0)
        if name in LOGS and ((u > 512) & (u < 768) & (v < 192)).all():
            if min(dx, dz) > .035 or dy < .05:
                continue
            # Keep both cuts of a log aligned. Quantised physical centres
            # make the same cut repeat across LODs, independent of face order.
            side = x if dx > dz else z
            along = round((side.min()+side.max())*5)
            height = round((y.min()+y.max())*5)
            seed = (along*131 + height*29 + along*height*7) % 97
            offset = (tex[g]-[640, 96]) / [121.5, 89.5]
            if seed & 1:
                offset[:, 0] *= -1
            if seed & 2:
                offset[:, 1] *= -1
            if seed & 4:
                offset = offset[:, ::-1]
            tex[g] = [640, 96] + offset * [121.5, 89.5] * (1-.006*(seed % 5))
            tint = np.array([1., .975, .94]) if seed % 3 else np.array([.92, .98, 1.])
            col[g, :3] = np.clip(col[g, :3] * tint * (.88+.025*(seed % 8)), 0, 255)
        elif name == 'drum' and ((u < 256) & (v > 576) & (v < 768)).all():
            if dx > .88:
                tex[g, 0] = 774.5 + 243*np.clip(.5+x/.94, 0, 1)
                tex[g, 1] = 774.5 + 139*np.clip(.5-(y-.60)/.66, 0, 1)
                col[g, :3] = np.clip(col[g, 1:2].astype(float)*1.86, 0, 255)
            elif .04 < dx < .07 and y.max() < .98 and np.max(np.hypot(y-.6, z)) > .34:
                # Rolled steel clamp faces carry the darker zinc swatch.
                tex[g] = [836, 216] + [86, 148]*np.column_stack((u/256, (v-576)/192))
                col[g, :3] = np.clip(col[g, 1:2].astype(float)*2.3, 0, 255)
        elif name in BOARD and ((u < 256) & (v < 192)).all():
            a, b = np.argsort(np.ptp(pts, axis=0))[-2:][::-1]
            length, width = pts[:, a], pts[:, b]
            if np.ptp(length) < .70 or not .045 < np.ptp(width) < .27:
                continue
            row = round((width.max()+width.min())*15) % 3
            tex[g, 0] = 774.5 + 243*(length-length.min())/np.ptp(length)
            tex[g, 1] = 926.5 + 32*row + 19*(width.max()-width)/np.ptp(width)
    uv[:] = np.rint(tex * 65535/1024)
    if data != source.read_bytes():
        target.write_bytes(data)


if __name__ == '__main__':
    from finish import make_atlas
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source', 'output', 'textures'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('Choose a separate output directory')
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    make_atlas(args.textures, props_only=True, equipment=True)
    for family in ('base', 'drum', *BOARD, *LOGS):
        for path in args.source.glob(family+'.*glb'):
            finish(path, args.output/path.name)
