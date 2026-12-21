"""Detail a finished Forest Camp export in place in the material atlas.

Run with separate input and output GLB directories, and a texture directory.
Use the forest_joinery output as input. The three original users of the seam
swatch keep a narrow section of it. Four-pixel gutters isolate the new strips.
"""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image


def hardware_charts(atlas, sheet):
    def paste(x, y, rgb):
        padded = np.pad(np.uint8(np.clip(rgb, 0, 255)), ((4, 4), (4, 4), (0, 0)), mode='edge')
        atlas.paste(Image.fromarray(padded), (x, y))

    rng = np.random.default_rng(172)
    seam = atlas.crop((132, 132, 252, 252))
    paste(128, 224, seam.resize((120, 24), Image.Resampling.LANCZOS))

    # Recessed polymer moulding. Vertex colour supplies the resin pigment.
    y, x = np.mgrid[:48, :120] + .5
    def recess(cx, cy, w, h, r):
        a, b = abs(x-cx)-w/2+r, abs(y-cy)-h/2+r
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r
    edge = recess(60, 24, 107, 37, 5)
    height = np.clip(edge / 2, -1, 1)
    for cx in (17, 26, 94, 103):
        height += 1.6 * np.clip(-recess(cx, 24, 6, 32, 3) / 2, 0, 1)
    height += 1.1 * np.clip(-recess(60, 23, 42, 17, 3) / 2, 0, 1)
    dy, dx = np.gradient(height)
    level = 213 + 12*height + 41*dy - 29*dx + rng.normal(0, 3, x.shape)
    level -= 45*np.exp(-y/3) + 33*np.exp((y-48)/4)
    # Embossed mountain crest and a narrow keyline around the inset.
    crest = np.minimum(16 + abs(x-57)*.82, 19 + abs(x-65)*.8)
    level[(crest <= y) & (y < 27)] = 131
    level[(crest <= y) & (y < crest+1.65) & (y < 25)] = 250
    paste(128, 128, np.repeat(level[..., None], 3, axis=2))

    # One continuous grain run per slat. Galvanised fasteners seat in dark sockets.
    plank = np.asarray(sheet.crop((18, 58, 234, 87)).resize((120, 16)), float)
    plank += [164, 122, 88] - plank.mean((0, 1))
    y, x = np.mgrid[:16, :120] + .5
    plank *= np.interp(np.minimum(y, 16-y), [.5, 1.5, 3, 6], [.52, 1.19, .96, 1])[..., None]
    for cx in (9, 111):
        r = np.hypot(x-cx, y-8)
        plank *= (1-.62*np.exp(-r*r/5))[..., None]
        plank[r < 1.46] = (141, 143, 132)
        plank[(r < 1.46) & (y < 8)] = (208, 205, 185)
    paste(128, 184, plank)

    y, x = np.mgrid[:8, :120]
    steel = np.array([80, 212, 158, 149, 148, 137, 109, 73])[y] + rng.normal(0, 7, x.shape)
    for cx in (30, 90):
        r = np.hypot(x-cx, y-3.5)
        steel[r < 2.2] = 66
        steel[r < 1.5] = 206
    paste(128, 208, steel[..., None] * [1.04, 1, .94])


def finish(source, output):
    from forest_finish import accessor, components, ATLAS_SIZE
    name = source.name.split('.')[0]
    data = bytearray(source.read_bytes())
    length = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+length])
    prim, = doc['meshes'][0]['primitives']
    pos, normals, uv, color = (accessor(doc, data, 28+length, prim['attributes'][k])
                               for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'))
    indices = accessor(doc, data, 28+length, prim['indices'])
    tex = uv.astype(float) * ATLAS_SIZE / 65535
    u, v = tex.T.copy()
    seam = (u >= 128) & (u < 256) & (v >= 128) & (v < 256)
    if seam.any():
        assert name in ('lantern', 'lights', 'lookout')
        tex[seam, 1] = 228.5 + (v[seam]-132.5)*23/119
    for g in components(indices, len(pos)):
        pts = pos[g]
        x, y, z = pts.T
        dx, dy, dz = np.ptp(pts, axis=0)
        nx, ny, nz = normals[g].mean(0)
        if name == 'cooler':
            if dy > .25 and max(dx, dz) > .36 and abs(ny) < .35:
                across = x if dx > dz else z
                tex[g, 0] = 132.5 + 119 * (across-across.min()) / np.ptp(across)
                tex[g, 1] = 132.5 + 47 * (y.max()-y)/dy
                color[g, :3] = np.clip(color[g, :3]*[1.13, .85, .70], 0, 255)
            elif y.mean() > .397 and ny > -.6:
                color[g, :3] = np.clip(color[g, :3]*[.96, 1.05, 1.10], 0, 255)
        elif name == 'barrel':
            if (u[g] < 128).all() and (v[g] < 128).all() and dy > .24:
                # Follow each stave continuously from head to foot.
                across = x if dx > dz else z
                tex[g, 0] = 145.5 + 93*np.clip((y-.03)/1.06, 0, 1)
                tex[g, 1] = 188.5 + 15*(across-across.min())/max(np.ptp(across), .01)
            elif (v[g] >= 256).all() and dy > .01 and abs(ny) < .5:
                across = x if dx > dz else z
                tex[g, 0] = 132.5 + 119*(across-across.min())/max(np.ptp(across), .01)
                tex[g, 1] = 212.5 + 7*(y.max()-y)/dy
        elif name in ('bench', 'table', 'dock', 'rack'):
            if not ((u[g] < 256) & (v[g] < 128)).all():
                continue
            along, across = np.argsort(np.ptp(pts, axis=0))[-2:][::-1]
            a, b = pts[:, along], pts[:, across]
            if along == 1 or np.ptp(a) < .9 or not .085 < np.ptp(b) < .32:
                continue
            # Keep both triangles of each board in the same orientation.
            flip = int(np.rint((b.max()+b.min())*50))
            s = (a-a.min())/np.ptp(a)
            tex[g, 0] = 132.5 + 119 * (1-s if flip % 2 else s)
            tex[g, 1] = 188.5 + 15*(b.max()-b)/np.ptp(b)
            if (u[g] >= 128).all():
                color[g, :3] = np.clip(color[g, :3]*[.82, .97, 1.08], 0, 255)
    uv[:] = np.rint(tex * 65535 / ATLAS_SIZE)
    if data != source.read_bytes():
        output.write_bytes(data)


if __name__ == '__main__':
    from forest_finish import build_atlas
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('source', 'output', 'textures'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('Choose a separate output directory')
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    build_atlas(args.textures, hardware=True)
    for model in ('cooler', 'barrel', 'bench', 'table', 'dock', 'rack', 'lantern', 'lights', 'lookout'):
        for path in args.source.glob(model+'.*glb'):
            finish(path, args.output / path.name)
