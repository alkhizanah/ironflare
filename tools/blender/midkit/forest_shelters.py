"""Weather the ranger station, washhouse and wall tent without touching the shared atlas.

Usage: python forest_shelters.py source_directory output_directory
Use the six original GLBs from 01f3f859 as input. Both LODs use the same local-space
stains and the same canvas. Geometry, UVs and material flags stay unchanged.
"""
import sys
import zlib
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from forest_settle import Prop
from forest_canvas import pack, read
from forest_cloth import picture
from forest_plates import cloud, noise, step


def timber(prop, output):
    x, y, z = prop.points.T
    up = prop.normals[:, 1]
    eave = 3.32 if prop.name == 'ranger' else 3.22
    splash = np.clip((.92 - y) / .60, 0, 1)
    shade = np.clip((y - (eave - .48)) / .48, 0, 1)

    # Noon lighting scales red on siding by 1.6 before clipping. Bring the
    # darker planks below that ceiling and leave more copper on dry faces.
    for g in prop.islands:
        if prop.kind[g[0]] != 'wall':
            continue

        axis = x if abs(prop.normals[g, 2].mean()) > .5 else z
        at = np.round(axis[g].mean(), 2)
        grain = .63 * np.sin(at * 11.31 + 2.5) + .37 * np.sin(at * 6.3)
        dry = np.array([.79, .89, 1.06]) + grain * np.array([.16, .115, .07])
        stain = splash[g, None] * np.array([.23, .13, .09]) + shade[g, None] * [.12, .10, .05]
        prop.paint[g] *= dry - stain

    # Exposed deck boards bleach above the wet edges of the porch.
    frame = np.isin(prop.kind, ['beam', 'deck', 'end'])
    prop.paint[frame] *= [1.03, .97, .99] - splash[frame, None] * [.25, .15, .11]
    walk = (prop.kind == 'deck') & (up > .8) & (y < .7)
    prop.paint[walk] *= [.88, 1.01, 1.16]

    # Cool green sheet metal, a darker drip edge, and a distinct standing
    # seam on the near model. The distant roof uses the atlas grooves alone.
    roof = (prop.kind == 'metal') & (y > eave - .6)
    lip = np.clip((np.abs(z[roof]) - 2.4) / .55, 0, 1)
    prop.paint[roof] *= [.78, .98, 1.08] - lip[:, None] * [.12, .09, .07]
    for g in prop.islands:
        if roof[g].all() and np.ptp(z[g]) > 2 and np.ptp(x[g]) < .08 and abs(x[g].mean()) < 4.4:
            prop.paint[g] *= .63 + .17 * np.maximum(up[g, None], 0)

    # Keep the original four-step vertex palette for compressed model packs.
    affected = frame | roof | (prop.kind == 'wall')
    prop.paint[affected] = np.rint(prop.paint[affected] / 4) * 4
    prop.save(output)


def canvas():
    cloth = picture('walltent').astype(float)
    wall, fly = cloth[:224], cloth[224:]
    y, x = np.indices(fly.shape)
    # Tension travels up from each tie point. Widen the folds under the
    # ridge, keeping the troughs legible once the weave has mipmapped out.
    rise = np.maximum(145 - y, 0)
    width = 3 + .079 * rise
    weight = np.clip(1 - rise / 132, 0, 1) * np.clip((153 - y) / 14, 0, 1)
    for peg in (8, 173, 339, 504):
        for direction in (-1, 1):
            crease = ((x - peg) * direction - .5 * rise - .0017 * rise ** 2) / width
            fly *= 1 + weight * (.19 * np.exp(-(crease + 1.3) ** 2) - .29 * np.exp(-crease ** 2))

        # Double the canvas around each eyelet and catch light on the rim.
        distance = np.hypot(x - peg, (y - 143) * 1.35)
        fly *= 1 - .23 * (distance < 16) - .30 * (np.abs(distance - 15) < 1)
        fly[distance < 5] = 58
        fly[(distance < 4) & (distance > 2)] = 205
        fly[distance < 2] = 28

    dye = np.array([.93, 1.03, .94, 1., .90, .97])
    fly *= dye[np.clip(x * 6 // 512, 0, 5)]
    runoff = noise(fly.shape, (68, 3), 190) - .5
    fly *= 1 + .28 * runoff * (y / 160) - .15 * np.exp(-((y - 137) / 10) ** 2)
    # Splash line sits just above the dark ground skirt. Spare the window.
    v = np.arange(len(wall))[:, None]
    tide = 187 + 18 * (cloud(wall.shape, (18, 6), 203, 4) - .5)
    wall *= 1 - .29 * step(tide - 16, tide + 9, v) - .12 * np.exp(-((v - tide) / 2.6) ** 2)
    return Image.fromarray(np.uint8(np.clip(np.rint(cloth / 9) * 9, 18, 252)))


def walltent(path, output, image):
    doc, fields, indices = read(path)
    paint = fields['COLOR_0']
    rgb = paint[:, :3].astype(float)
    # Preserve the dark edge binding and the screen. The canopy and the
    # small awning below it occupy different faces of the same chart.
    cloth = paint[:, 3] == 255
    fly = cloth & (fields['TEXCOORD_0'][:, 1] > 65535 * 224 / 384)
    copper = fly & (rgb[:, 0] > rgb[:, 1]) & (rgb[:, 0] < 225)
    rgb[copper] *= [.97, .73, .57]
    if '.lod' in path.name:
        # The simplified fly has no mid-span row. Carry its baked sag and
        # shade into the lower edge so the dye holds across the LOD switch.
        slope = (fields['TEXCOORD_0'][copper, 1] / 65535 * 384 - 231) / 130
        rgb[copper] *= (.94 - .15 * slope[:, None])
    rgb[fly & ~copper] *= [.74, .82, .88]
    rgb[cloth & ~fly & (rgb[:, 0] > 150)] *= [1.08, .97, .90]
    paint[:, :3] = np.uint8(np.clip(np.rint(rgb), 0, 255))
    if '.lod' in path.name:
        small = image.resize((128, 96), Image.Resampling.BOX)
        image = Image.fromarray(np.asarray(small) & 254)
    packed = BytesIO()
    image.save(packed, 'PNG', optimize=True)
    pack(doc, fields, indices, packed.getvalue(), doc['nodes'][0]['scale'], output)


def main(source, output):
    output.mkdir(parents=True, exist_ok=True)
    image = canvas()
    sizes = np.zeros((2, 2), int)
    for name in ('washhouse', 'ranger', 'walltent'):
        for lod in ('', '.lod1'):
            path = source / f'{name}{lod}.glb'
            target = output / path.name
            if target.exists() and target.samefile(path):
                raise ValueError(f'Output would overwrite original {path}')
            if name == 'walltent':
                walltent(path, target, image)
            else:
                timber(Prop(path), target)
            old_doc, before, index = read(path)
            new_doc, after, new_index = read(target)
            for key in ('nodes', 'accessors', 'materials'):
                assert old_doc[key] == new_doc[key]
            assert np.array_equal(index, new_index)
            for key, value in before.items():
                if key == 'COLOR_0':
                    assert np.array_equal(value[:, 3], after[key][:, 3])
                else:
                    assert np.array_equal(value, after[key])
            print(path.name, len(index) // 3, 'tris', path.stat().st_size, '->', target.stat().st_size)
            for row, file in enumerate((path, target)):
                raw = file.read_bytes()
                sizes[row] += (len(raw), len(zlib.compress(raw, 9)))
    print('Change in raw and deflated bytes', sizes[1] - sizes[0])
    assert np.all(sizes[1] <= sizes[0])


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
