"""Repaint the cloth of the ridge tent and the wall tent at four times the resolution.

Usage: python forest_cloth.py source_directory output_directory
Reads the committed GLB files, never its own output. The embedded grey cloth picture keeps its layout,
the cloth colours lose their turquoise and orange cast, everything else stays as it is.
"""
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'islandkit')]

from forest_canvas import pack, read
from forest_plates import cloud, crisp, noise, step
from forest_surfaces import drape

LUMA = np.array([.27, .6, .13])
CANVAS = {'tent': (np.array([1.02, 1.04, .80]), .78), 'walltent': (np.array([1.09, 1.0, .82]), .62)}


def stitched(level, at, vertical=True, fell=9):
    line = level if vertical else level.T
    x = np.arange(line.shape[1]) - at
    y = np.arange(line.shape[0])
    lap = np.exp(-((x + .5) / 1.1) ** 2) * -.46 + np.exp(-((x - 2.4) / 1.4) ** 2) * .13 - np.exp(-((x - fell) / 1.0) ** 2) * .30 + np.exp(-((x - fell + 2.5) / 1.6) ** 2) * .07
    line *= 1 + lap
    holes = (y % 6 < 4)[:, None] * .12 - (y % 6 == 5)[:, None] * .34

    for row in (2.6, fell - 2.6):
        line *= 1 + holes * np.exp(-((x - row) / .8) ** 2)

    pucker = np.sin(y * 2 * np.pi / 19 + 1.3 * np.sin(y / 31))[:, None]
    line *= 1 + .07 * pucker * np.exp(-np.abs(x) / 9)


def panel(shape, folds, seed, slack, seams, hems=(), base=196):
    h, w = shape
    level = drape(shape, folds, seed, slack)
    fine = drape(shape, [(a + .013, b, c + .05, d, e * .35) for a, b, c, d, e in folds], seed + 40)
    level *= 1 + (fine / fine.mean() - 1) * .6

    for at in seams:
        stitched(level, int(at * (w - 1)))

    for at in hems:
        stitched(level, int(at * (h - 1)), False)

    y, x = np.mgrid[:h, :w]
    weft = .022 * np.sin(x * np.pi * .8) + .022 * np.sin(y * np.pi * .8)
    slub = noise(shape, (w // 2, h // 20), seed + 3) + noise(shape, (w // 20, h // 2), seed + 4) - 1
    level *= 1 + weft + .08 * slub
    level *= .86 + .28 * cloud(shape, (6, 5), seed + 6, 4)
    tide = cloud(shape, (5, 4), seed + 8, 4)
    level *= 1 - .10 * step(.54, .60, tide) - .10 * np.exp(-((tide - .56) / .008) ** 2)
    up = 1 - (y + .5) / h
    splash = np.clip(np.exp(-up / .13) * (.45 + 1.2 * cloud(shape, (16, 14), seed + 12, 4)), 0, 1)
    level *= 1 - .52 * splash
    level *= .94 + .12 * (up)

    return np.rint(np.clip(crisp(np.repeat(level[..., None], 3, 2), .4)[..., 0] * base, 22, 252) / 6) * 6


def window(level):
    top, left, high, wide = 80, 196, 72, 120
    y, x = np.mgrid[:high, :wide].astype(float)
    mesh = 62 + 16 * ((x % 3 == 0) | (y % 3 == 0)) + 18 * noise((high, wide), (5, 4), 71)
    edge = 14 + x * .34 + 2.5 * np.sin(x / 9)
    roll = 186 + 30 * np.sin(x * .24 + y * .10) + 12 * np.sin(x * .61)
    pane = np.where(y < edge, roll, mesh * (1 - .45 * np.exp(-(y - edge).clip(0) / 5)))
    pane *= 1 - .4 * np.exp(-((y - edge) / 1.4) ** 2)
    border = np.minimum(np.minimum(x, wide - 1 - x), np.minimum(y, high - 1 - y))
    band = border < 8
    pane[band] = (204 * (1 + .10 * np.sin(border * np.pi / 4)))[band]
    pane[(np.abs(border - 6) < .6) & ((x + y) % 6 < 4)] = 150
    pane[border < 1] = 96
    pane[:10] = (150 + 80 * np.sin(np.clip(y[:10] / 10, 0, 1) * np.pi)) * (1 + .05 * np.sin(x[:10] / 3))

    for at in (18, wide - 20):
        pane[:26, at:at + 3] = 74
        pane[24:27, at - 1:at + 4] = 60

    level[top:top + high, left:left + wide] = pane
    shade = np.linspace(.62, 1, 9)[:, None]
    level[top + high:top + high + 9, left:left + wide] *= shade


def picture(name):
    if name == 'tent':
        fly = panel((256, 240), ((.33, 1, .10, .10, .030), (.33, 1, .33, .15, .026), (.33, 1, .60, .12, .032), (.98, 1, .66, .20, .034),
                                 (.98, 1, .85, .10, .026), (.02, 1, .20, .45, .020)), 501,
                    ((-.33, .33, .55, .12, .013), (.33, .99, .50, .14, .015), (.33, .99, .74, .12, .015)), (.33,), (.955,))
        end = panel((256, 240), ((.97, 1, .30, .30, .034), (.97, 1, .55, .60, .032), (.97, .98, .45, .86, .024), (.05, .02, .45, .60, .026),
                                 (.05, .02, .30, .75, .022)), 521, (), (.62,), (.955,))

        return np.uint8(np.hstack((fly, end)))

    wall = panel((224, 512), ((.01, .03, .20, .70, .030), (.01, .03, .12, .85, .026), (.25, .03, .19, .80, .026), (.25, .03, .33, .75, .028),
                              (.75, .03, .68, .78, .028), (.75, .03, .82, .75, .026), (.99, .03, .82, .70, .030), (.99, .03, .90, .85, .026),
                              (.5, .03, .47, .40, .018), (.5, .03, .54, .42, .018)), 541, (), (.25, .75), (.87,), 194)
    window(wall)
    roof = panel((160, 512), ((.01, 1, .16, .10, .030), (.33, 1, .22, .10, .030), (.33, 1, .40, .08, .028), (.67, 1, .60, .08, .028),
                              (.67, 1, .78, .10, .030), (.99, 1, .84, .10, .030)), 561,
                 ((.0, .33, .55, .14, .008), (.33, .67, .50, .16, .008), (.67, 1.0, .55, .14, .008)), (.167, .333, .5, .667, .833), (.95,), 198)

    return np.uint8(np.vstack((wall, roof)))


def main():
    source, output = Path(sys.argv[1]), Path(sys.argv[2])

    for name, (hue, share) in CANVAS.items():
        image = Image.fromarray(picture(name))

        for path in sorted(source.glob(f'{name}.glb')) + sorted(source.glob(f'{name}.lod?.glb')):
            doc, fields, indices = read(path)
            paint = fields['COLOR_0'].astype(float)
            cloth = paint[:, 3] == 255
            plain = (paint[:, :3] @ LUMA)[:, None] * hue
            paint[cloth, :3] += ((plain - paint[:, :3]) * share)[cloth]
            fields['COLOR_0'] = np.clip(np.rint(paint), 0, 255).astype('u1')

            if path.name == 'tent.glb':
                along = fields['POSITION'][:, 2] * doc['nodes'][0]['scale'][2]
                fly = cloth & (fields['TEXCOORD_0'][:, 0] < 32768) & (np.abs(fields['NORMAL'][:, 2]) < 90)
                fields['TEXCOORD_0'][fly, 0] = np.rint((.5 + np.clip(np.abs(along[fly] + .21) / 2.09, 0, 1) * 58) / 120 * 65535)

            small = image.resize((image.width // 4, image.height // 4), Image.Resampling.BOX) if '.lod' in path.name else image
            small = Image.fromarray(np.full((4, 4), int(np.mean(picture(name)[:, :])), np.uint8)) if 'TEXCOORD_0' not in fields else small
            packed = BytesIO()
            small.save(packed, 'PNG', optimize=True)
            pack(doc, fields, indices, packed.getvalue(), doc['nodes'][0]['scale'], output / path.name)
            print(path.name, small.size, len(packed.getvalue()), 'bytes', path.stat().st_size, '->', (output / path.name).stat().st_size)


if __name__ == '__main__':
    main()
