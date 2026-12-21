"""Bake a single winter material sheet onto the alpinekit builder's layered GLBs.

Pass the original export and destination directories. The packed stream keeps
the exporter vertex order so its AO and LOD sidecars remain directly usable.
For the previous atlas export (aba9fb26), pass --facades to update only its
five architectural finishes and the prop atlas. Never apply twice to the
same GLBs, since the former chalet wood swatch now holds the entrance wall.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "kit"))
from surface_relief import shade as surface_relief
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components, etc_mips, periodic
sys.path.insert(0, str(ROOT / "tools/tracks/scan"))
from pack import write_etc

SIZE = 1024
NAMES = ("timber", "bark", "end", "lime", "masonry", "gneiss", "slates", "zinc",
         "bough", "snow", "ice", "glass", "paint", "shutter", "canvas", "rail")
RECT = {name: (i % 4 * 256, i // 4 * 192, 256, 192) for i, name in enumerate(NAMES)}
# The last source slot was unused. Split it between the balcony and
# uninterrupted lift glazing, with independent six-pixel mip gutters.
RECT.update(rail=(768, 576, 256, 96), liftglass=(768, 672, 256, 96))
FINISHES = {
    "chalet": (154, 114, 86), "barn": (120, 110, 96),
    "patrol": (115, 128, 124), "base": (125, 102, 79),
}
RECT.update({key: (i * 256, 768, 256, 256) for i, key in enumerate(FINISHES)})
# Store one grain field, with the four original stain colours carried by the
# existing vertex RGB. Taking the channel maxima keeps each tint representable.
WOOD_BASE = np.max(list(FINISHES.values()), axis=0)
WOODLAND = {"pine", "pines", "rowan", "spruce", "larch", "dwarf", "logs", "cordwood"}
LUMA = np.array([.22, .66, .12])


def glazing(a, divided):
    # A soft double reflection of sky and snow in the original panorama.
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    x, y = x / (a.shape[1] - 1), y / (a.shape[0] - 1)
    value = a @ LUMA
    sky = np.asarray(Image.fromarray(np.uint8(value)).filter(ImageFilter.GaussianBlur(5)), float)
    edge = np.minimum.reduce((x, 1 - x, y, 1 - y))
    reflected = .73 * (sky - sky.mean()) + np.clip((value - sky) * .24, -13, 13)
    pane = [82, 112, 139] + (reflected + 27 - 53 * y + 13 * x)[:, :, None]
    pane *= (.42 + .58 * np.clip(edge / .067, 0, 1))[:, :, None]
    if divided:
        # Separate timber glazing bars and narrow bevels. Keep an uninterrupted
        # reflection across the join, with a small exposure shift per light.
        pane *= (1 + .09 * (x > .5) - .14 * (y > .46))[:, :, None]
        for distance in (y - .46, (x - .5) * .84):
            d = np.abs(distance)
            pane *= (1 - .62 * np.exp(-np.maximum(d - .020, 0) / .019))[:, :, None]
            profile = np.interp(distance, [-.025, -.021, -.016, -.011, .012, .017, .023, .025],
                                [.30, .65, 1.48, 1.10, .85, .50, .23, .18])
            bar = profile[:, :, None] * [142, 103, 69]
            pane = np.where((d < .025)[:, :, None], bar, pane)
    return pane


def balcony(timber):
    # Thirty narrow, vertically sawn boards across the ten-metre balcony.
    # Vary the cut per board so knots and end checking never form long bands.
    y, x = np.mgrid[:84, :244]
    plank = (x * 30) // 244
    rand = np.random.default_rng(492)
    phase = (x * 30 / 244) % 1
    u = rand.integers(0, 80, 30)[plank] + y * 158 // 84
    v = rand.integers(0, 195, 30)[plank] + np.int32(phase * 41)
    grain = np.asarray(timber, float)[v, u]
    grain *= rand.uniform(.82, 1.12, 30)[plank, None]
    bevel = np.interp(phase, [0, .09, .20, .34, .81, 1], [.27, .46, 1.32, 1, .92, .33])
    edge = np.minimum(y, 83 - y)
    grain *= (bevel * (1 - .56 * np.exp(-edge / 6)))[:, :, None]
    # Recessed nail heads just below the cap and above the sill.
    for row in (10, 73):
        dist = np.hypot((phase - .52) * 8, (y - row) * .43)
        grain *= np.interp(dist, [0, .68, .95, 1.35], [.23, .47, 1.15, 1])[:, :, None]
    return Image.fromarray(np.clip(grain, 0, 255).astype("uint8"))


def weathered_boards(timber):
    # Follow actual joint lines in the source timber, deepening the rebate
    # and lifting only the narrow lip on its lower edge.
    a = np.asarray(timber, float)
    y = np.arange(a.shape[0])[:, None] / a.shape[0]
    for joint in (.197, .456, .790):
        d = (y - joint) * a.shape[0]
        a *= np.interp(d, [-5, -1, .7, 2, 4, 9], [1, .74, .52, 1.24, 1.05, 1])[:, :, None]
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def chalet_plaster(lime):
    # Project the full 10.72 x 3.34 m entrance wall into the former chalet
    # timber swatch. The four-corner wall cannot carry local contact in RGB.
    y, x = np.mgrid[3.34:0:244j, -5.36:5.36:244j]
    a = np.asarray(lime.resize((244, 244), Image.Resampling.LANCZOS), float)
    grain = a @ LUMA
    wash = (grain - grain.mean()) * .85
    wall = [221, 206, 182] + wash[:, :, None]
    # No directional shadow. Short-range occlusion follows the as-built
    # door case, paired shutters, sills, corner stones and overhanging eaves.
    def gap(cx, cy, half_w, half_h):
        return np.hypot(np.maximum(0, np.abs(np.abs(x) - cx) - half_w),
                        np.maximum(0, np.abs(y - cy) - half_h))

    recess = np.minimum(gap(0, 1.38, .81, 1.33), gap(3.3, 1.99, 1.30, .79))
    sill = gap(3.3, 1.17, .8, .075)
    contact = .38 * np.exp(-recess / .092) + .25 * np.exp(-sill / .095)
    contact += .27 * np.exp(-(3.34 - y) / .26) + .20 * np.exp(-(5.36 - np.abs(x)) / .30)
    plinth = .43 + .045 * np.cos(3.7*x) + .03 * np.sin(8*x)
    contact += .31 * np.exp(-np.maximum(0, y - plinth) / .22)
    wall *= (1 - np.clip(contact, 0, .62))[:, :, None]
    return Image.fromarray(np.uint8(np.clip(wall, 0, 255)))


def make_atlas(directory, props_only=False, *, equipment=False):
    if not props_only:
        face = periodic(Image.open(HERE / "cirque.jpg").convert("RGB"))
        face = face.resize((96, 96), Image.Resampling.LANCZOS)
        (ROOT / "src/shared/maps/alpine_cirque.rgb").write_bytes(face.tobytes())
    source = Image.open(HERE / "winter.jpg").convert("RGB")
    atlas = Image.new("RGB", (SIZE, SIZE))
    tiles = {}
    snow_source = None
    for i, key in enumerate(NAMES):
        x, y = i % 4 * 256, i // 4 * 256
        a = np.asarray(source.crop((x + 9, y + 9, x + 247, y + 247))).astype(float)
        if key == "rail":
            continue
        if key in ("paint", "canvas"):
            # Enamel is tinted by each lift, rescue sled and gate's original livery.
            a = np.repeat(((a @ LUMA - (a @ LUMA).mean()) * (.83 if key == "paint" else .54) + 213)[:, :, None], 3, axis=2)
        if key == "shutter":
            value = a @ LUMA
            a = [195, 221, 218] + ((value - value.mean()) * .86)[:, :, None]
        if key == "snow":
            snow_source = Image.fromarray(np.uint8(a))
            a = (a - a.mean(axis=(0, 1))) * .37 + [222, 227, 232]
        if key == "bough":
            a = a * .72 + [36, 48, 42]
        if key == "glass":
            tiles["liftglass"] = Image.fromarray(np.uint8(np.clip(glazing(a, False), 0, 255)))
            a = glazing(a, True)
        tiles[key] = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    if not props_only:
        ground = terrain_relief(tiles, snow_source)
        ground.save(directory / "alpine_ground.png", optimize=True)
        etc_mips(directory / "alpine_ground.etc", ground, True)

    timber = np.asarray(tiles["timber"], float)
    grain = timber @ LUMA
    grain = (grain - grain.mean())[:, :, None]
    wood = weathered_boards(Image.fromarray(np.uint8(np.clip(WOOD_BASE + grain * .99, 0, 255))))
    for key in FINISHES:
        if key != "chalet":
            tiles[key] = wood
    seasoned = [151, 111, 82] + .45 * (timber - timber.mean(axis=(0, 1))) + .5 * grain
    tiles["timber"] = Image.fromarray(np.uint8(np.clip(seasoned, 0, 255)))
    tiles["rail"] = balcony(tiles["timber"])
    tiles["timber"] = weathered_boards(tiles["timber"])
    tiles["chalet"] = chalet_plaster(tiles["lime"])
    for key, (x, y, w, h) in RECT.items():
        tile = tiles[key].resize((w - 12, h - 12), Image.Resampling.LANCZOS)
        texels = np.asarray(tile)
        if (key in FINISHES and key != "chalet") or key in {"timber", "bark", "end", "masonry", "gneiss", "slates", "shutter"}:
            texels = surface_relief(texels, depth=16, radius=6)
        if key in {"chalet", "lime", "snow", "zinc", "paint", "ice", "canvas"}:
            # Keep terrain untouched. The same source snow also covers the
            # long, light-facing planes of the cabin roofs.
            if key == "snow":
                texels = np.clip(1.46 * (texels - np.mean(texels, axis=(0, 1))) + [218, 224, 232], 0, 255)
            texels = surface_relief(texels, depth=9, radius=4, strength=.44 if key == "snow" else .76)
        atlas.paste(Image.fromarray(np.pad(texels, ((6, 6), (6, 6), (0, 0)), mode="edge")), (x, y))
    if equipment:
        from equipment import equipment_charts
        equipment_charts(atlas)
    atlas.save(directory / "alpine.jpg", quality=83, optimize=True)
    write_etc(directory / "alpine.etc", atlas)


def terrain_relief(tiles, snow_source):
    # The same trilinear sample supplies all four terrain roles. Lift the
    # crystals from the original snow swatch before the prop atlas flattens its
    # contrast, and reuse that fine band on dirty ice and exposed stone.
    def tile_luma(tile):
        return periodic(tile).convert("L").resize((256, 256), Image.Resampling.LANCZOS)

    snow = np.asarray(tile_luma(snow_source), dtype=float)
    pad = 12
    wrapped = Image.fromarray(np.pad(snow.astype("uint8"), pad, mode="wrap"))
    smooth = np.asarray(wrapped.filter(ImageFilter.GaussianBlur(3)), dtype=float)[pad:-pad, pad:-pad]
    grain = np.clip(snow - smooth, -35, 35)
    relief = []
    for key, gain, grit in (("bough", .90, 0), ("ice", .50, 1.15), ("snow", 1.45, 2.35), ("gneiss", .53, 1.05)):
        luma = np.asarray(tile_luma(tiles[key]), dtype=float)
        value = 128 + (luma - luma.mean()) * gain + grain * grit
        relief.append(Image.fromarray(np.uint8(np.clip(value, 0, 255))))
    return Image.merge("RGBA", relief)


def surface(name, layer):
    if layer == 11:
        return "bark" if name in WOODLAND else "timber"
    if layer == 1 and name in ("falls", "finger", "cairn", "slab", "outcrop", "boulders"):
        return "ice"
    return {1: "lime", 2: "slates", 3: "zinc", 6: "shutter", 10: "glass", 12: "end",
            14: "masonry", 21: "snow", 22: "slates", 23: "canvas", 24: "gneiss",
            32: "bough", 36: "bough"}.get(layer, "paint")


def chart_scale(values, meters, seed):
    length = np.ptp(values)
    span = min(1., length / meters)
    return (values - values.min()) * (span / max(.0001, length)) + (1 - span) * seed


def wind_prune(points, y_top):
    # Prune the exposed side of each bough and let the loaded tips hang.
    # The central stem keeps its diameter and uppermost bud.
    x, y, z = points.T
    radius = np.hypot(x, z)
    angle = np.arctan2(z, x)
    tip = np.clip((radius - .16) / .92, 0, 1) * np.clip((y - .32) / .55, 0, 1)
    wind = .5 + .5 * np.cos(angle - .6)
    whorl = .5 + .5 * np.sin(3 * angle + y * 1.2)
    scale = 1 - tip * (.24 * wind + .09 * whorl)
    drop = tip * (.09 + .26 * (1 - wind) * whorl)
    lean = .24 * np.clip(y / y_top, 0, 1) ** 2
    return np.column_stack((x * scale + lean, y - drop, z * scale))


def shape_fir(points, positions, normals, step):
    height = points[:, 1].max()
    warped = wind_prune(points, height)
    # Keep the published bounds exact, including the broad snow footing.
    gain = np.ptp(points, axis=0) / np.ptp(warped, axis=0)
    fitted = points.min(axis=0) + (warped - warped.min(axis=0)) * gain
    positions[:] = np.rint(fitted / step)
    delta = np.eye(3) * .001
    jacobian = np.stack([(wind_prune(points + d, height) - wind_prune(points - d, height)) * gain / .002 for d in delta], axis=2)
    transformed = np.linalg.solve(jacobian.transpose(0, 2, 1), normals.astype(float)[:, :, None])[:, :, 0]
    normals[:] = np.rint(127 * transformed / np.maximum(.001, np.linalg.norm(transformed, axis=1))[:, None])


def paint(path, output):
    data = bytearray(path.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + length])
    prim = doc["meshes"][0]["primitives"][0]
    offset = 28 + length
    name = path.name.split(".")[0]
    attrs = prim["attributes"]
    pos, norm, col, uv = [accessor(doc, data, offset, attrs[k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")]
    idx = accessor(doc, data, offset, prim["indices"])
    if np.all(col[:, 3] == 255):
        raise ValueError(f"{path}: expected alpinekit material indices")
    points = pos * np.array(doc["nodes"][0]["scale"])
    for group in components(idx, len(pos)):
        pts = points[group]
        n = norm[group].mean(axis=0)
        n /= max(.001, np.linalg.norm(n))
        x, y, z = pts.T
        color = col[group, :3].astype(float)
        layer = round(float(np.median(col[group, 3])) * 64 / 255)
        layer = layer // 2 if layer % 2 == 0 else 32 + layer // 2
        key = surface(name, layer)
        side = z if abs(n[0]) > abs(n[2]) else x
        u, v = (x, z) if abs(n[1]) > .76 else (side, -y)
        if key == "timber":
            axes = np.argsort(np.ptp(pts, axis=0))
            u, v = pts[:, axes[-1]], pts[:, axes[-2]]
        size = {"bough": 1.8, "masonry": 2.5, "snow": 3.6, "gneiss": 3.2, "timber": 3,
                "slates": 1.8, "lime": 3.8, "end": .2, "glass": .1, "ice": 2.5}.get(key, 1.3)
        seed = np.sin(pts.mean(axis=0) @ [9.3, 6.7, 3.2]) * 1307 % 1
        u = chart_scale(u, size, seed)
        v = chart_scale(v, size * (.42 if key == "timber" else 1), seed * .81)
        if key == "timber" and name in FINISHES:
            key = name
        a, b, w, h = RECT[key]
        uv[group, 0] = np.rint((a + 6.5 + np.clip(u, 0, 1) * (w - 13)) / SIZE * 65535)
        uv[group, 1] = np.rint((b + 6.5 + np.clip(v, 0, 1) * (h - 13)) / SIZE * 65535)
        if key in ("paint", "canvas", "shutter"):
            tint = np.clip(color * 1.13 + 4, 0, 255)
        else:
            lum = color @ LUMA
            ref = {"bough": 85, "snow": 231, "lime": 224, "masonry": 180, "ice": 164,
                   "gneiss": 122, "glass": 95, "timber": 141, "bark": 89,
                   "end": 181, "slates": 114, "zinc": 145}.get(key, 122)
            value = np.clip(.38 + .58 * lum / ref, .38, 1)
            tint = 255 * value[:, None] * (.83 + .17 * color / np.maximum(1, lum[:, None]))
        col[group, :3] = np.clip(np.rint(tint), 0, 255)
        col[group, 3] = 255
    if name in ("spruce", "pine"):
        shape_fir(points, pos, norm, np.array(doc["nodes"][0]["scale"]))
    dress_facade(name, points, norm, uv, col)
    output.write_bytes(data)


def dress_facade(name, points, norm, uv, col):
    if name not in FINISHES and name != "gondola":
        return
    # Atlas-space masks work on the original bake and its simplified LODs.
    tex = uv.astype(float) * SIZE / 65535

    def on(key):
        x, y, w, h = RECT[key]
        return (tex[:, 0] >= x) & (tex[:, 0] < x+w) & (tex[:, 1] >= y) & (tex[:, 1] < y+h)

    def place(mask, dest, u, v):
        x, y, w, h = RECT[dest]
        st = np.column_stack((u[mask], v[mask]))
        uv[mask] = np.rint(([x + 6.5, y + 6.5] + np.clip(st, 0, 1) * [w-13, h-13]) * (65535 / SIZE))

    if name == "gondola":
        place(on("glass"), "liftglass", (tex[:, 0] - 774.5) / 243, (tex[:, 1] - 390.5) / 179)
        return

    wood = on(name)
    if name == "chalet":
        x, y, z = points.T
        rail = wood & (np.abs(x) < 5.01) & (z >= 5.17) & (z <= 5.23) & (y > 3.61) & (y < 4.67)
        place(rail, "rail", .5 + x / 10, (4.66-y) / 1.04)
        wood &= ~rail
        # The barn uses the same grain. Keep the original sampling density.
        uv[wood, 0] += round((RECT["barn"][0] - RECT["chalet"][0]) * 65535 / SIZE)
        # Chalky plaster catches snow bounce above the damp base course.
        walls = on("lime")
        gain = 1.01 + .18 * np.clip(1 - np.abs(y - 2.9) / 3.4, 0, 1)
        col[walls, :3] = np.clip(np.rint(col[walls, :3] * gain[walls, None]), 0, 255)
        front = walls & (np.abs(z - 4.03) < .006) & (norm[:, 2] > 125)
        place(front, "chalet", .5 + x / 10.72, 1 - y / 3.34)
        col[front, :3] = [247, 246, 245]
    col[wood, :3] = np.rint(col[wood, :3] * (FINISHES[name] / WOOD_BASE))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    parser.add_argument("--only", default="")
    parser.add_argument("--facades", action="store_true", help="Remap a previous atlas bake without the original layered export")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.textures.mkdir(parents=True, exist_ok=True)
    make_atlas(args.textures, props_only=args.facades)
    for source in sorted(args.source.glob("*.glb")):
        if not args.only or source.name.split(".")[0] in args.only.split(","):
            if not args.facades:
                paint(source, args.output / source.name)
            elif source.name.split(".")[0] in (*FINISHES, "gondola"):
                data = bytearray(source.read_bytes())
                length = struct.unpack_from("<I", data, 12)[0]
                doc = json.loads(data[20:20+length])
                attrs = doc["meshes"][0]["primitives"][0]["attributes"]
                pos, norm, uv, col = [accessor(doc, data, 28+length, attrs[k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
                dress_facade(source.name.split(".")[0], pos * np.array(doc["nodes"][0]["scale"]), norm, uv, col)
                (args.output / source.name).write_bytes(data)
