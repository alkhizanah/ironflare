"""Map the Frontier material-layer export onto a shared, mip-padded surface sheet.

Run after fr_lods.py, on its unpainted mesh outputs. The only edited accessors
are COLOR_0 and TEXCOORD_0: AO, indices, positions and normals stay in order.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components, periodic, etc_mips

# Keep the first sixteen charts shared across all parts of the kit.
SURFACES = (
    "wood", "teal", "cream", "red", "adobe", "masonry", "shake", "tin",
    "strata", "rock", "ore", "ribs", "pear", "pane", "canvas", "iron",
)
RECT = {name: (i % 4 * 256, i // 4 * 192, 256, 192) for i, name in enumerate(SURFACES)}
# Front plane, base, board width and height in GLB metres; brush coat and worn wood.
FASCIA = {
    "house_0": (5.34, 6.17, 3.4, .33, (125, 104, 78)),
    "house_1": (3.99, 4.42, 4.8, 1., (146, 159, 142)),
    "house_3": (3.94, 6.12, 4.6, .92, (153, 103, 80)),
    "house_4": (4.19, 4.28, 2.8, .85, (112, 107, 89)),
    "house_6": (5.51, 2.86, 3.2, .62, (167, 157, 121)),
    "house_7": (3.09, 6.05, 3.1, .85, (117, 135, 143)),
    "house_10": (4.99, 3.78, 3.4, .92, (158, 136, 98)),
}
for i, name in enumerate(FASCIA):
    RECT["fascia_" + name] = (i % 4 * 256, 768 + i // 4 * 128, 256, 128)
RECT["pigmented_wood"] = RECT["fascia_house_4"]
RECT["fascia_house_4"] = (768, 976, 128, 48)
RECT["endgrain"] = (896, 976, 128, 48)
RECT["ashlar"] = (768, 896, 112, 78)
RECT["lantern"] = (880, 896, 32, 32)
RECT["neutral"] = (880, 930, 32, 44)
RECT["shutter"] = (912, 896, 112, 78)
WEIGHTS = np.array([0.22, 0.64, 0.14])
RELIEF = {
    "wood": .49, "teal": .39, "cream": .35, "red": .38, "adobe": .54,
    "masonry": .82, "shake": .82, "tin": .48, "strata": .61, "rock": .53,
    "ore": .54, "ribs": .27, "pear": .24, "canvas": .30, "iron": .32,
}


def fascia_panel(wood, worn, pigment, index):
    # Crop each board along the grain. Weather opens the fibres through the
    # remaining paint, exposing the brown wood beneath the brush coat.
    lo = 10 + (index * 13) % 90
    sample = wood.crop((0, lo, wood.width, lo + 100)).resize((256, 128))
    if index % 2:
        sample = sample.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    timber = np.asarray(sample, dtype=float)
    grain = timber @ WEIGHTS
    shell = np.asarray(worn.resize(sample.size), dtype=float)
    chips = np.clip((shell[:, :, 0] - shell[:, :, 1] + 2) / 35, 0, 1)
    coat = np.asarray(pigment) + (grain - grain.mean())[:, :, None] * .64
    exposed = np.clip(chips * .62 + np.clip((90 - grain) / 85, 0, 1) * .32, 0, .91)
    finish = coat + (timber - coat) * exposed[:, :, None]
    return Image.fromarray(np.uint8(np.clip(finish, 0, 255)))


def storefront_glass(tile):
    # The frame and sash are mesh parts. Use only glass and fabric from the
    # source photo, so no painted sash, gold border or diagonal card doubles them.
    size = 244
    glass = np.asarray(tile.crop((17, 22, 230, 111)).resize((size, size)), float)
    curtain = np.asarray(tile.crop((23, 157, 135, 233)).resize((size, size)), float)
    y, x = np.mgrid[0:1:size * 1j, 0:1:size * 1j]
    fade = np.clip((y - .54) / .30, 0, .88)
    sky = (glass @ WEIGHTS) * .52 + 18 * (1 - y) + 5 * x
    backing = (curtain @ WEIGHTS) * .58 + 16
    rgb = sky[:, :, None] * [0.81, 0.93, 1.12] * (1 - fade[:, :, None])
    rgb += backing[:, :, None] * [0.98, 0.92, 0.83] * fade[:, :, None]
    # The outer frame is geometry. Set a narrow gasket and an occluded
    # strip under the head, with a little daylight on the glass below it.
    edge = np.minimum.reduce([x, 1-x, y, 1-y])
    reveal = np.clip(edge / .065, 0, 1)
    top = np.clip((y-.015) / .19, 0, 1)
    rgb *= ((.56 + .44 * reveal) * (.72 + .28 * top))[..., None]
    rgb += (top * (1-fade) * reveal * (1-y))[..., None] * [8, 17, 26]
    return Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))


def timber_and_stone(tiles):
    # Use the variation within a board. The mesh supplies the laps and
    # individual boards, so each chart is free of repeated siding seams.
    wood = np.asarray(tiles["wood"], float) @ WEIGHTS
    coarse = np.asarray(Image.fromarray(wood.astype("uint8")).filter(ImageFilter.GaussianBlur(6)), float)
    grain = (wood - coarse) * 2.30 + (coarse - coarse.mean()) * .38
    timber = np.clip(211 + grain * 1.19, 117, 255)
    tiles["pigmented_wood"] = Image.fromarray(np.uint8(timber)).convert("RGB")

    # Shutters are three vertical boards. The narrow lap bevel and iron
    # fasteners survive a few mip levels and support the modeled crosspieces.
    y, x = np.mgrid[0:66, 0:100]
    face = np.asarray(tiles["pigmented_wood"].resize((100, 66)), float)[:, :, 0].copy()
    for joint in (21, 45):
        face -= 77 * np.maximum(0, 1 - abs(y - joint) / 2.15)
        face += 21 * (y == joint - 2)
    for screw in (15, 80):
        for board in (10, 33, 55):
            face -= 79 * np.clip(1.64 - np.hypot(y - board, x - screw), 0, 1)
    tiles["shutter"] = Image.fromarray(np.uint8(np.clip(face, 0, 255))).convert("RGB")

    # Small-scale stone relief, with broad edge rounding and chipped tooling.
    # Mortar depth and the staggered bond come from the individual mesh faces.
    chip = np.asarray(tiles["masonry"].crop((104, 160, 226, 220)).resize((100, 66)), float) @ WEIGHTS
    chip = (chip - chip.mean()) * 1.02
    edge = np.minimum.reduce([x, y, 99 - x, 65 - y])
    wear = np.exp(-((edge - 2.8 + chip * .045) / 2.4) ** 2)
    bevel = np.where((x < 8) | (y < 10), 18, -24) * wear
    # Worn block corners cast a continuous contact line into the mortar.
    tuck = np.clip((2.9 - edge + chip * .041) / 3.4, 0, 1)
    stone = np.clip(211 + chip * 1.14 + bevel - 67 * tuck, 103, 252)
    tiles["ashlar"] = Image.fromarray(np.uint8(stone)).convert("RGB")

    # Growth rings, radial checks and a narrow dark bark edge belong on the
    # exposed ends of the rounds. The stem uses its own lengthwise wood chart.
    y, x = np.mgrid[-1:1:72j, -1:1:72j]
    r = np.hypot(x + .11 + .04 * y, y - .08)
    angle = np.arctan2(y - .08, x + .11)
    curl = r * 42 + .95 * np.sin(angle * 3) * r + .60 * np.sin(x * 17 + y * 9)
    rings = 13 * np.sin(curl) + 8 * np.sin(curl * 1.93)
    splits = np.maximum(0, np.cos(5 * angle + .28 * r) - .99) * 1660 * np.clip(r - .18, 0, .85)
    shade = rings - splits - 32 * np.clip((r - .82) * 6, 0, 1)
    wood_end = np.array([149, 114, 82]) + shade[:, :, None]
    tiles["endgrain"] = Image.fromarray(np.uint8(np.clip(wood_end, 0, 255)))

    y, x = np.mgrid[-1:1:32j, -1:1:32j]
    glow = np.exp(-((x * 1.25) ** 2 + (y - .25) ** 2) * 2)
    glass = np.array([163, 100, 40]) + glow[:, :, None] * [92, 128, 136]
    tiles["lantern"] = Image.fromarray(np.uint8(np.clip(glass, 0, 255)))


def level_bedding(tile):
    turned = tile.rotate(-14, resample=Image.Resampling.BICUBIC)
    inner = turned.crop((32, 32, tile.width - 32, tile.height - 32)).resize(tile.size, Image.Resampling.LANCZOS)
    rgb = np.asarray(inner, float)
    grey = (rgb @ WEIGHTS)[:, :, None]
    muted = grey * np.array([1.15, .93, .7]) * .6 + rgb * .4
    return Image.fromarray(np.uint8(np.clip(muted * .97 + 6, 0, 255)))


def shingles(wood):
    # The mesh already supplies the overlapping courses. The Blender bake
    # supplies the small bevels and split ends within a course.
    size = 246
    grain = np.asarray(wood.rotate(90).resize((size, size)), float) @ WEIGHTS
    local = np.asarray(Image.fromarray(grain.astype("uint8")).filter(ImageFilter.GaussianBlur(4)), float)
    relief = Image.open(HERE / "shingle_laps.png").convert("L").resize((size, size), Image.Resampling.LANCZOS)
    bevel = (np.asarray(relief, float) - 127) * .83
    shade = .85 * (grain - local) + .52 * (local - local.mean()) + bevel
    rgb = [117, 91, 73] + shade[:, :, None]
    return Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))


def ground_detail(directory):
    sheet = Image.open(HERE / "desert_soils.jpg").convert("RGB")
    channels = []
    for index, gain in enumerate((1.96, 3.0, 2.85, 2.0)):
        x, y = index % 2 * 384, index // 2 * 384
        crop = np.asarray(sheet.crop((x + 5, y + 5, x + 379, y + 379)), dtype=float)
        texture = periodic(crop).resize((256, 256), Image.Resampling.LANCZOS).convert("L")
        luminance = np.asarray(texture, dtype=float)
        # Retain grains and chip edges through the first terrain mips. Limit
        # the sharpening to local structure so the tile's broad tone stays put.
        luminance += .30 * (luminance - np.asarray(texture.filter(ImageFilter.GaussianBlur(1.2)), float))
        channels.append(Image.fromarray(np.uint8(np.clip(128 + (luminance - luminance.mean()) * gain, 0, 255))))
    packed = Image.merge("RGBA", channels)
    packed.save(directory / "frontier_ground.png", optimize=True)
    etc_mips(directory / "frontier_ground.etc", packed, True)


def atlas(directory):
    sheet = Image.open(HERE / "surfaces.jpg").convert("RGB")
    relief = Image.open(HERE / "relief.png").convert("L")
    tiles = {}
    # Crop into the interior of each material to exclude its neighbours.
    for i, name in enumerate(SURFACES):
        x, y = (i % 4) * 256, (i // 4) * 256
        tile = sheet.crop((x + 5, y + 5, x + 251, y + 251))
        tiles[name] = tile
    for i, (name, strength) in enumerate(RELIEF.items()):
        tile = tiles[name]
        light = relief.crop((i * 256, 0, (i + 1) * 256, 256)).resize(tile.size, Image.Resampling.LANCZOS)
        shade = np.asarray(light, dtype=float) / 255
        gain = 1 + (shade - np.median(shade)) * strength
        colour = np.asarray(tile, dtype=float) * gain[:, :, None]
        tiles[name] = Image.fromarray(np.uint8(np.clip(colour, 0, 255)))
    tiles["strata"] = level_bedding(tiles["strata"])
    tiles["pane"] = storefront_glass(tiles["pane"])
    tiles["shake"] = shingles(tiles["wood"])
    for i, (name, (_, _, _, _, pigment)) in enumerate(FASCIA.items()):
        tiles["fascia_" + name] = fascia_panel(tiles["wood"], tiles["teal"], pigment, i)
    tiles["neutral"] = Image.new("RGB", (32, 44), "white")
    timber_and_stone(tiles)

    result = Image.new("RGB", (1024, 1024))
    for name, tile in tiles.items():
        x, y, w, h = RECT[name]
        # Pale, desaturated flutes and the sandy shale need some headroom after sun grading.
        if name in ("ribs", "pear", "masonry", "strata", "rock", "tin", "adobe"):
            neutral = np.array([126, 132, 101]) if name in ("ribs", "pear") else np.array([151, 137, 117])
            data = np.asarray(tile) * 0.81 + neutral * 0.19
            tile = Image.fromarray(np.clip(data, 0, 255).astype(np.uint8))
        if name in ("adobe", "masonry"):
            # Limestone, lime render and sandstone retain a chalky lit face.
            rgb = np.asarray(tile, float)
            grey = (rgb @ WEIGHTS)[:, :, None]
            tile = Image.fromarray(np.uint8(np.clip(20 + .68 * rgb + .29 * grey, 0, 255)))
        inner = tile.resize((w - 12, h - 12), Image.Resampling.LANCZOS)
        result.paste(Image.fromarray(np.pad(np.asarray(inner), ((6, 6), (6, 6), (0, 0)), mode="edge")), (x, y))
    result.save(directory / "frontier.jpg", quality=90, subsampling=0, optimize=True)
    etc_mips(directory / "frontier.etc", result)
    return result


def material(name, layer, color):
    r, g, b = color
    if layer in (25, 26, 27, 28, 29, 31, 34, 35, 36):
        return {25: "pigmented_wood", 26: "shutter", 27: "ashlar", 28: "masonry",
                29: "pigmented_wood", 31: "endgrain", 34: "pigmented_wood",
                35: "neutral", 36: "lantern"}[layer]
    if name in ("cactus", "saguaro", "pear"):
        if g >= r * 0.97:
            return "pear" if name == "pear" else "ribs"
        return "neutral"
    if name == "sage":
        return "pear" if layer == 32 else "wood"
    if name == "deadtree" or name == "tumbleweed":
        return "rock" if layer == 20 else "wood"
    if name == "gravel" or name == "spoil":
        return "ore" if layer == 20 or name == "gravel" else "rock"
    if name == "drift":
        return "adobe"
    if name.startswith("mesa_") or name == "pillar":
        return "strata" if layer == 20 else "rock"
    if name.startswith("rock_"):
        return "rock"
    if layer == 4:
        if name == "house_6":
            # Keep the faded sage clapboards and their cream and ochre trim.
            return "pigmented_wood"
        if g > r * 0.98:
            return "teal"
        if r > g * 1.35:
            return "red"
        return "cream" if r > 142 and g > 122 else "wood"
    return {0: "neutral", 10: "pane", 11: "wood", 14: "masonry", 15: "iron",
            16: "masonry", 17: "wood", 18: "adobe", 19: "tin", 20: "ore",
            22: "shake", 23: "canvas", 24: "rock", 30: "adobe", 33: "canvas"}.get(layer, "neutral")


def patch_uv(coord, size, seed):
    # Select a continuous subregion for a surface. Fit a long beam once, and
    # restrict the cross-grain dimension of a narrow part to its physical width.
    extent = float(np.ptp(coord))
    span = min(1, extent / size)
    return (coord - coord.min()) * span / max(0.0001, extent) + (1 - span) * seed


def chart(name, layer, mat, pts, normal, phase):
    x, h, z = pts.T
    side = z if abs(normal[0]) > abs(normal[2]) else x
    horizontal = abs(normal[1]) > 0.76
    if name in FASCIA and normal[2] > .92:
        front, base, width, height, *_ = FASCIA[name]
        if (abs(z.mean() - front) <= .015 and abs(x.mean()) <= width / 2
                and base <= h.mean() <= base + height):
            return "fascia_" + name, .5 + x / width, 1 - (h - base) / height
    if mat == "neutral":
        return mat, np.full(len(pts), 0.5), np.full(len(pts), 0.5)
    if mat == "pane":
        return mat, patch_uv(side * (1 if normal[2] + normal[0] > 0 else -1), 0.1, 0), patch_uv(-h, 0.1, 0)
    if mat in ("endgrain", "lantern"):
        return mat, patch_uv(side, .06, 0), patch_uv(-h, .06, 0)
    if mat == "ashlar":
        return mat, patch_uv(side, 0.02, 0), patch_uv(-h, 0.02, 0)
    if mat == "shutter":
        if np.ptp(side) < .11 or horizontal:
            return "pigmented_wood", patch_uv(-h, 1.8, phase), np.full(len(h), phase)
        return mat, patch_uv(-h, .1, 0), patch_uv(side, .1, 0)
    if layer == 25:
        # Horizontal clapboards may be cut into short pieces at openings.
        # Their shallow tilted faces still identify the grain direction.
        along = side if abs(normal[1]) > .025 else -h
        across = -h if abs(normal[1]) > .025 else side
        return mat, patch_uv(along, 3.4, phase), patch_uv(across, .56, phase * .79)
    if layer == 28 and not horizontal:
        return mat, patch_uv(side, 6.4, phase), patch_uv(-h, .99, .22)
    if layer == 29:
        boards_across_x = np.ptp(z) >= np.ptp(x)
        along = z if boards_across_x else x
        across = x if boards_across_x else z
        return mat, patch_uv(along, 2.0, phase), patch_uv(across, .57, phase * .79)
    if layer == 34:
        # Keep grain running vertically on both ends of each stave.
        if name == "watertower":
            return mat, np.clip(.96 - (h - 6.56) / 3.1, .04, .96), patch_uv(side, .76, .37)
        return mat, np.clip(.96 - (h % 3.35) / 3.8, .04, .96), patch_uv(side, .76, .37)
    if mat == "shake" and abs(normal[1]) > .06:
        # Each modeled lap is already one course. Read just one shingle band
        # within it, with staggered shake ends between consecutive courses.
        width_axis = x if abs(normal[2]) >= abs(normal[0]) else z
        v = .019 + (int(phase * 5) * .199) + .161 * patch_uv(-h, .001, 0)
        return mat, patch_uv(width_axis, 2.45, phase), v
    if mat in ("strata", "ribs", "pear", "rock", "ore"):
        # Adjacent faces on the cliff sample the same dipping seam by height.
        if mat == "strata":
            # Unroll a single bedding chart around the butte. Fixed local
            # elevation carries a seam across the separate block faces and caps.
            pitch = 4.4 if name == "pillar" else 36.0
            angle = np.arctan2(z, x) / (2 * np.pi) + .5
            if np.ptp(angle) > .5:
                # The seam face samples a continuous, narrow strip of bedding.
                angle = np.where(angle < .5, angle + 1, angle) - .5
            level = .97 - (h + x * .075 - z * .035) / pitch
            return mat, np.clip(angle, .01, .99), np.clip(level, .01, .99)
        size = {"ribs": 0.72, "pear": 0.6, "rock": 3.5, "ore": 2.2, "strata": 10}[mat]
        return mat, patch_uv(side, size, phase), patch_uv(z if horizontal else -h, size, phase * 0.79)
    if mat in ("wood", "teal", "red", "cream", "pigmented_wood"):
        coords = [x, h, z]
        facing = np.argmax(np.abs(normal))
        axes = [axis for axis in range(3) if axis != facing]
        a, b = sorted(axes, key=lambda axis: np.ptp(coords[axis]))
        return mat, patch_uv(coords[b], 3.1, phase), patch_uv(coords[a], 1.6, phase)
    size = {"masonry": 3.8, "adobe": 2.8, "canvas": 0.9, "tin": 2.4, "shake": 2.6, "iron": 0.75}[mat]
    if horizontal:
        side, vertical = x, z
    else:
        vertical = -h
    return mat, patch_uv(side, size, phase), patch_uv(vertical, size, phase * 0.86)


def paint(source, destination):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    primitive = doc["meshes"][0]["primitives"][0]
    offset = 28 + length
    attrs = primitive["attributes"]
    pos, normals, rgba, uv = [accessor(doc, data, offset, attrs[key]) for key in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")]
    indices = accessor(doc, data, offset, primitive["indices"])
    name = source.name.split(".")[0]
    rng = np.random.default_rng(21)
    groups = components(indices, len(pos))
    for group in groups:
        color = rgba[group, :3].astype(float)
        center = color.mean(axis=0)
        code = int(round(np.median(rgba[group, 3]) * 64 / 255))
        layer = -1 if code == 64 else (code // 2 if code % 2 == 0 else 32 + code // 2)
        mat = material(name, layer, center)
        normal = normals[group].mean(0)
        normal = normal / max(np.linalg.norm(normal), 1e-6)
        tile, u, v = chart(name, layer, mat, pos[group], normal, rng.random())
        tx, ty, tw, th = RECT[tile]
        uv[group, 0] = np.rint((tx + 6.5 + np.clip(u, 0, 1) * (tw - 13)) * (65535 / 1024))
        uv[group, 1] = np.rint((ty + 6.5 + np.clip(v, 0, 1) * (th - 13)) * (65535 / 1024))
        if mat == "lantern":
            rgba[group, :3] = (254, 245, 221)
        elif mat in ("pigmented_wood", "shutter", "ashlar"):
            # The relief charts are neutral. Preserve the individual base
            # pigments and compensate for the neutral chart's luminance.
            lift = {"ashlar": 1.07, "pigmented_wood": 1.02, "shutter": 1.0}[mat]
            if layer == 25 and center[2] > center[0]:
                color *= [0.88, 0.93, 0.81]
            if layer == 25 and name == "house_6" and center[1] > center[2] * 1.17 and center[1] > center[0] * .94:
                color *= [.88, .99, .91]
            rgba[group, :3] = np.rint(np.clip(color * lift, 0, 255))
        elif tile != "neutral":
            lum = color @ WEIGHTS
            # Retain existing vertex AO and each board's value variation. Raw
            # wood in particular spans tarred beams and sun-bleached decking.
            ref = {"wood": 137, "teal": 110, "cream": 191, "red": 117, "pane": 68,
                   "iron": 64, "ribs": 137, "pear": 141, "tin": 144, "shake": 105,
                   "adobe": 181, "masonry": 174, "rock": 154, "strata": 161,
                   "ore": 139, "canvas": 165, "endgrain": 120}.get(mat, 150)
            value = np.clip(0.30 + 0.68 * lum / ref, .32, 1)
            tint = color / np.maximum(lum[:, None], 1)
            # Warm pale timber, sage and slate trim each retain their own pigment.
            strength = 0.72 if mat in ("wood", "cream", "canvas") else 0.26
            rgba[group, :3] = np.rint(255 * np.clip(value[:, None] * (1 + strength * (tint - 1)), 0, 1))
        if tile.startswith("fascia_"):
            rgba[group, :3] = 242
        elif mat == "pane":
            rgba[group, :3] = (224, 234, 230)
        rgba[group, 3] = 255
    destination.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    args = parser.parse_args()
    atlas(args.textures)
    ground_detail(args.textures)
    for source in sorted(args.originals.glob("*.glb")):
        paint(source, args.output / source.name)


if __name__ == "__main__":
    main()
