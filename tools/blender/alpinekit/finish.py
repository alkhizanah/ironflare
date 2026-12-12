"""Bake a single winter material sheet onto the alpinekit builder's layered GLBs.

Pass the original export and destination directories. The packed stream keeps
the exporter vertex order so its AO and LOD sidecars remain directly usable.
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
         "bough", "snow", "ice", "glass", "paint", "shutter", "canvas", "iron")
RECT = {name: (i % 4 * 256, i // 4 * 192, 256, 192) for i, name in enumerate(NAMES)}
FINISHES = {
    "chalet": (154, 115, 77), "barn": (120, 110, 96),
    "patrol": (115, 128, 124), "base": (125, 102, 79),
}
RECT.update({key: (i * 256, 768, 256, 256) for i, key in enumerate(FINISHES)})
WOODLAND = {"pine", "pines", "rowan", "spruce", "larch", "dwarf", "logs", "cordwood"}
LUMA = np.array([.22, .66, .12])


def make_atlas(directory):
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
        if key in ("paint", "canvas", "shutter", "iron"):
            # Enamel is tinted by each lift, rescue sled and gate's original livery.
            a = np.repeat(((a @ LUMA - (a @ LUMA).mean()) * .41 + 216)[:, :, None], 3, axis=2)
        if key == "snow":
            snow_source = Image.fromarray(np.uint8(a))
            a = (a - a.mean(axis=(0, 1))) * .37 + [222, 227, 232]
        if key == "bough":
            a = a * .72 + [36, 48, 42]
        if key == "glass":
            # The original chart had an identifiable mountain photograph in
            # every pane. Retain only a soft exterior sky band over the blue
            # transmission colour, keeping frames and interiors legible.
            y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
            y = y / (a.shape[0] - 1)
            x = x / (a.shape[1] - 1)
            sky = np.exp(-((y - .31 + .10 * x) / .20) ** 2)
            grain = np.clip((a @ LUMA - (a @ LUMA).mean()) * .065, -5, 5)
            a = np.array([37, 59, 75]) + (19 * sky - 17 * y + grain)[:, :, None]
        tiles[key] = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    ground = terrain_relief(tiles, snow_source)
    ground.save(directory / "alpine_ground.png", optimize=True)
    etc_mips(directory / "alpine_ground.etc", ground, True)

    for key, pigment in FINISHES.items():
        grain = np.asarray(tiles["timber"]).astype(float) @ LUMA
        stain = np.array(pigment) + (grain - grain.mean())[:, :, None] * .90
        tiles[key] = Image.fromarray(np.uint8(np.clip(stain, 0, 255)))
    for key, (x, y, w, h) in RECT.items():
        tile = tiles[key].resize((w - 12, h - 12), Image.Resampling.LANCZOS)
        texels = np.asarray(tile)
        if key in FINISHES or key in {"timber", "bark", "end", "masonry", "gneiss", "slates", "shutter"}:
            texels = surface_relief(texels, depth=16, radius=6)
        atlas.paste(Image.fromarray(np.pad(texels, ((6, 6), (6, 6), (0, 0)), mode="edge")), (x, y))
    atlas.save(directory / "alpine.jpg", quality=88, optimize=True)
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
        if key in ("paint", "canvas", "shutter", "iron"):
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
    output.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("textures", type=Path)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    make_atlas(args.textures)
    for source in sorted(args.source.glob("*.glb")):
        if not args.only or source.name.split(".")[0] in args.only.split(","):
            paint(source, args.output / source.name)
