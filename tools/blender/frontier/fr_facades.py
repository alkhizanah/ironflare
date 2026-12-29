"""Finish the nine Frontier buildings after kit/workshop.py.

Pass the unmodified assets and a separate overlay root. The two house-only
charts are replaced in place inside the atlas via jpegtran and ETC2 blocks.
The shaders, mesh topology, AO and geometry are unchanged.
"""
import argparse
from io import BytesIO
from pathlib import Path
import struct
import subprocess

import numpy as np
from PIL import Image, ImageFilter

from fr_atlas import GUTTER, LUMA, RECT, SIZE
from fr_patina import read
from harbour import components, etcpak


def finish_house(path):
    data, attrs, tri = read(path)
    number = int(path.name.split('.')[0].split('_')[1])
    points = attrs['POSITION']
    uv = attrs['TEXCOORD_0'].astype(float) * (SIZE / 65535)
    rgb = attrs['COLOR_0'][:, :3].astype(float)
    # Identify entire pieces, including each narrow board cut at a reveal.
    group = np.empty(len(points), int)
    sets = components(tri.ravel(), len(points))
    for k, indices in enumerate(sets):
        group[indices] = k
    lower = np.full((len(sets), 3), np.inf)
    upper = -lower
    np.minimum.at(lower, group, points)
    np.maximum.at(upper, group, points)
    x, y, z = ((lower[group] + upper[group]) / 2).T
    dx, dy, dz = (upper[group] - lower[group]).T
    flat = np.minimum(dx, dz)
    wide = np.maximum(dx, dz)
    cells = np.full(len(points), '', dtype='U10')
    for cell, (u, v, w, h) in RECT.items():
        cells[((uv >= (u, v)) & (uv < (u + w, v + h))).all(1)] = cell
    light = rgb @ LUMA
    timber = np.isin(cells, ('wood', 'timber', 'pig', 'siding', 'deck', 'teal', 'red', 'cream'))
    # Grey exposed wood and cool the cedar shakes, retaining the original
    # grain and individual cuts. Keep the warm edge of the stained deck.
    raw = np.isin(cells, ('wood', 'timber', 'pig', 'siding', 'deck'))
    rgb[raw] = rgb[raw] * [.72, .76, .80] + light[raw, None] * [.25, .30, .37] + [6, 8, 10]
    shake = cells == 'shake'
    # Bleach the cedar towards grey on exposed courses, retaining warm cut
    # ends under the eave. Match the colour across split top faces.
    dry = np.clip(.5 + 2.2 * (points[:, 1] - y), 0, 1)
    rgb[shake] *= [.71, .87, 1.04] + dry[shake, None] * [.07, .11, .16]
    rgb[cells == 'cream'] = rgb[cells == 'cream'] * [.80, .87, .99] + [27, 32, 39]
    # Tilted clapboards have a 37 mm kick on the lower edge. A short
    # course at a window may be mapped to one of the narrower timber strips.
    if number in (1, 3, 6, 7):
        lap = timber & (abs(flat - .037) < .003) & (dy > .03) & (dy < .41) & (wide > .15)
        if number == 3:
            # Leave the pivoting louvres in the centre doorway unpainted.
            lap &= ~((abs(x) < .84) & (y < 2.44) & (z > 3.64))
        coat = {1: (122, 159, 138), 3: (181, 100, 86), 6: (132, 162, 131), 7: (102, 149, 192)}[number]
        # Preserve baked occlusion under lintels while recovering the
        # midtones on shaded courses. Retain modest board-to-board variation.
        age = np.sin(18.2 * y + .86 * x - 1.17 * z)
        strength = np.clip(.49 + light / 294, .61, 1.16) + .048 * age
        strength += .06 * (y - points[:, 1]) / np.maximum(.12, dy)
        rgb[lap] = strength[lap, None] * coat
        # Some of the saloon's wide boards are already red in the sheet.
        oxblood = lap & (cells == 'red')
        rgb[oxblood] = strength[oxblood, None] * (164, 184, 205)
        if number == 7:
            parapet = raw & (y > 5.82) & (abs(z - 2.95) < .055) & (dx > .4)
            rgb[parapet] = strength[parapet, None] * [112, 155, 182]
        if number == 6:
            porch = lap & (z > 3.95) & (abs(x) < 3.58)
            rgb[porch] *= [1.08, 1.08, 1.09]
            # Separate weathered gable boards from the sage courses below.
            # The attic window sits behind its own painted frame.
            gable = raw & (y > 3.55) & (dx < .41) & (dz < .004) & (dy > .14)
            gable &= (abs(z - 3.962) < .012) | (abs(z + 5.312) < .012)
            rgb[gable] = (strength[gable, None] + .08) * [149, 178, 151]
            attic = raw & (y > 3.75) & (abs(z - 4.04) < .12) & ~gable
            rgb[attic] = (strength[attic, None] + .13) * [221, 214, 190]
    # True limestone walls on the bank and jail. The lower courses pick
    # up a little road dust while the spalled edges stay pale and chalky.
    if number in (0, 4):
        stone = np.isin(cells, ('ashlar', 'masonry', 'block', 'adobe'))
        foot = np.clip((3.38 - y) * 1.8, 0, 1)
        neutral = np.array([232, 219, 199]) - foot[:, None] * [12, 20, 24]
        relief = .28 + .72 * light / 199
        rgb[stone] = neutral[stone] * relief[stone, None]
    # The shutters and their hardware have separate charts. Exclude the
    # crate panels which use the same small timber swatch at ankle height.
    leaf = (cells == 'shutter') & (dy > .91)
    if number in (0, 1, 6, 7):
        shade = np.clip(.55 + .47 * light / (182 if number in (6, 7) else 89), .54, 1.10)
        dye = (227, 173, 71) if number in (6, 7) else (163, 66, 57)
        rgb[leaf] = shade[leaf, None] * dye
    rgb[cells == 'strap'] *= [.74, .78, .81]
    # Match the thin central meeting rail to the two baked vertical bars.
    rail = raw & (abs(dy - .06) < .002) & (wide > .65) & (flat < .005) & (y > .95)
    rgb[rail] = rgb[rail] * .42 + [105, 100, 91]
    glass = cells == 'pane'
    rgb[glass] = [245, 249, 252]
    attrs['COLOR_0'][:, :3] = np.clip(np.rint(rgb / 3) * 3, 0, 255)
    return data


def boards(tile):
    # The teal chart is deliberately neutral. Its four photographed planks
    # carry the mesh pigment, exposed wood on the chipped lip and nail holes.
    y = np.arange(tile.shape[0])[:, None]
    course = y % 90
    original = tile @ LUMA
    large = np.asarray(Image.fromarray(original.astype('uint8')).filter(ImageFilter.GaussianBlur(6)), float)
    grain = original - large
    base = 203 + .67 * (large - 200) + 1.21 * grain
    wood = np.clip((170 - original) / 81, 0, 1) * (1 - np.exp(-course / 7))
    shadow = .29 * np.exp(-course / 8)
    catch = .10 * np.exp(-abs(course - 84) / 2.6)
    return (base * (1 + catch - shadow))[..., None] + wood[..., None] * [19, -1, -19]


def glazing(tile):
    # Six differing views of sky and mesa behind the same old wood sash.
    # The bulk of the reflection sits in the upper glass. Keep a little
    # skylight on the lower half to reveal the folds of the drawn curtain.
    out = tile.copy()
    width, height = tile.shape[1] // 3, tile.shape[0] // 2
    y, x = np.indices((height, width))
    for index in range(6):
        i, j = index % 3 * width, index // 3 * height
        pane = out[j:j+height, i:i+width]
        value = pane @ LUMA
        tone = np.clip((value - 47) / 148, 0, 1)
        upper = np.clip((104 - y) / 34, 0, 1)
        glass = pane * [.67, .76, .80] + [12, 19, 24]
        # On the two shaded swatches most of the sky is obscured, but the
        # old glazing still catches the light reflected by the road.
        if index in (3, 5):
            glass += (1 - tone[..., None]) * [34, 44, 50]
        glass += (upper * (1 - tone))[..., None] * [13, 22, 30]
        # A reflected opposite porch breaks up the smooth lower glass.
        roof = 97 + (index % 3) * 5 + .07 * (x - 81) + .22 * abs(x - 26 * index)
        shade = np.clip((y - roof) / 3, 0, 1)
        glass *= 1 - .24 * shade[..., None]
        # Dark post reflections break up the lower band where a window
        # faces across the street to the covered walkway.
        run = (x + index * 11) % 54
        post = np.clip((5 - run) / 1.5, 0, 1) * shade
        glass *= 1 - .30 * post[..., None]
        glass += (shade * np.exp(-abs(y - 155) / 16))[..., None] * [25, 20, 16]
        sill = np.exp(-abs(y - roof) / 1.8) + .5 * np.exp(-abs(y - 169) / 1.4)
        glass += sill[..., None] * [31, 33, 32]
        for bar in (width / 3, width * 2 / 3):
            offset = x - bar
            border = np.exp(-abs(offset - 4) / 2.4)
            glass *= 1 - .60 * border[..., None]
            line = np.clip(3.45 - abs(offset), 0, 1)[..., None]
            rail = [173, 155, 133] + (13 * np.sin(.11 * y + index) - 13 * offset)[..., None]
            glass += line * (rail - glass)
        pane[:] = glass
    out[:, 3*width:] = out[:, 3*width-1:3*width]
    return out


def write_asset(path, data):
    # An installed preview may be a hardlink to the frozen reference.
    staging = path.with_suffix(path.suffix + '.new')
    staging.write_bytes(data)
    staging.replace(path)


def atlas(source, target, patches=None):
    if patches is None:
        patches = {"pane": glazing, "teal": boards}
    jpeg = source / 'frontier.jpg'
    etc = bytearray((source / 'frontier.etc').read_bytes())
    assert struct.unpack_from('<4sHHBB', etc) == (b'DFE2', SIZE, SIZE, 10, 0)
    base = Image.open(jpeg)
    compressed = jpeg.read_bytes()
    for key, finish in patches.items():
        x, y, w, h = RECT[key]
        tile = np.asarray(base.crop((x+GUTTER, y+GUTTER, x+w-GUTTER, y+h-GUTTER)), float)
        padded = np.pad(finish(tile), ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), mode='edge')
        image = Image.fromarray(np.uint8(np.clip(np.rint(padded), 0, 255)))
        # Coefficient insertion keeps every unrelated chart byte-exact
        # after decoding, including the neighbouring terrain and plant cells.
        patch = target / 'frontier.patch.jpg'
        image.save(patch, qtables=base.quantization, subsampling=0)
        try:
            compressed = subprocess.check_output(['jpegtran', '-optimize', '-drop', f'+{x}+{y}', str(patch)], input=compressed)
        finally:
            patch.unlink()
        # Keep the mixed-chart tail mips intact. The first six levels have
        # an integral count of ETC blocks wholly within the altered cell.
        offset = 10
        for level in range(6):
            width = SIZE >> level
            length, = struct.unpack_from('<I', etc, offset)
            assert length == width * width // 2
            offset += 4
            pixels = image.convert('RGBA').tobytes()
            encoded = etcpak.compress_etc2_rgb(pixels, *image.size)
            blocks = np.frombuffer(etc, np.uint64, length // 8, offset).reshape(width // 4, -1)
            a, b = x >> (level + 2), y >> (level + 2)
            cols, rows = image.width // 4, image.height // 4
            blocks[b:b+rows, a:a+cols] = np.frombuffer(encoded, np.uint64).reshape(rows, cols)
            image = image.resize((image.width // 2, image.height // 2), Image.Resampling.BOX)
            offset += length
    before, after = np.asarray(base), np.asarray(Image.open(BytesIO(compressed)))
    changed = np.any(before != after, axis=-1)
    for cell in patches:
        x, y, w, h = RECT[cell]
        assert changed[y:y+h, x:x+w].any()
        changed[y:y+h, x:x+w] = False
    assert not changed.any()
    write_asset(target / 'frontier.jpg', compressed)
    write_asset(target / 'frontier.etc', etc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error('Use a separate staging root')
    textures = args.target / 'textures'
    props = args.target / 'props/frontier'
    for folder in (textures, props):
        folder.mkdir(exist_ok=True, parents=True)
    atlas(args.source / 'textures', textures)
    for path in sorted((args.source / 'props/frontier').glob('house_*.glb')):
        write_asset(props / path.name, finish_house(path))


if __name__ == '__main__':
    main()
