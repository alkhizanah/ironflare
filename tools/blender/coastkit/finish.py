"""Apply the Boardwalk material sheet to all three existing coastal kit mesh levels.

Run with a directory of the original layer-coded exports, the output kit directory,
and the shipping texture directory. Vertex order is shared with the baked AO files.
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
sys.path.insert(0, str(HERE.parent / "islandkit"))
from harbour import accessor, components, etc_mips, periodic, tile_crop
sys.path.insert(0, str(HERE.parents[1] / "tracks/scan"))
from pack import write_etc

NAMES = ("plaster", "siding", "timber", "brick", "slate", "tile", "stone", "concrete",
         "glass", "fabric", "enamel", "rock", "leaf", "needle", "bark", "paving")
LAYER = {1: "plaster", 3: "enamel", 4: "siding", 5: "concrete", 7: "fabric", 10: "glass",
         11: "timber", 12: "timber", 13: "concrete", 14: "stone", 15: "enamel", 16: "brick",
         17: "timber", 22: "slate", 23: "fabric", 24: "rock", 28: "tile", 30: "plaster", 32: "leaf"}
PLANTS = {"tree", "pine", "tamarisk", "shrub", "marram", "planter"}
PAVING = {"sidewalk", "kerb", "paving", "slipway"}
# Dimensions of a complete texture swatch in game metres.
SCALE = dict(zip(NAMES, ((4, 4), (4, 2), (3, 1.5), (2.2, 1.9), (2.5, 2), (1.8, 2.1),
                         (3.4, 2.8), (3.5, 3.5), (1, 1), (1.4, 1.6), (1.1, 1.4),
                         (4, 4), (2.8, 2.1), (3, 2.8), (1.3, 2), (3.1, 2.4))))
LUMA = np.array((0.23, 0.61, 0.16))


def make_ground(directory):
    source = Image.open(HERE / "ground.jpg").convert("RGB")
    channels = []
    for i, strength in enumerate((29, 28, 24, 26)):
        # 2.38 metres per repeat in the ground shader. Keep long shoreline
        # bands in the map pigment; this detail only carries local variation.
        patch = periodic(tile_crop(source, i % 2, i // 2))
        reduced = patch.resize((256, 256), Image.Resampling.LANCZOS)
        lum = np.asarray(reduced, dtype=float) @ LUMA
        centered = (lum - np.mean(lum)) / max(lum.std(), 1)
        channels.append(np.uint8(np.clip(127 + strength * centered, 34, 219)))
    ground = Image.fromarray(np.stack(channels, axis=-1))
    ground.save(directory / "boardwalk_ground.png", optimize=True)
    etc_mips(directory / "boardwalk_ground.etc", ground, alpha=True)


def paving_detail(size):
    # The mesh already supplies slab joints. Paint the stone itself with fine
    # mineral grains, pores and mottling at several scales.
    rng = np.random.default_rng(174)
    freq = np.fft.fftfreq(size) * (2 * np.pi)
    radius_squared = freq[:, None] ** 2 + freq[None, :] ** 2

    def grain(width):
        spectrum = np.fft.fft2(rng.standard_normal((size, size)))
        values = np.fft.ifft2(spectrum * np.exp(-0.5 * radius_squared * width ** 2)).real
        return (values - values.mean()) / values.std()

    pores = np.maximum(0, grain(0.85) - 1.08)
    pattern = 7.5 * grain(1.35) + 5.0 * grain(4.2) + 2.8 * grain(13)
    pattern -= 14 * pores
    return pattern - pattern.mean()


def make_atlas(directory):
    source = Image.open(HERE / "surfaces.jpg").convert("RGB").resize((1024, 1024))
    atlas = Image.new("RGB", (1024, 1024))
    means = {}
    for i, name in enumerate(NAMES):
        x, y = (i % 4) * 256, (i // 4) * 256
        tile = source.crop((x + 5, y + 5, x + 251, y + 251)).resize((244, 244))
        tex = np.asarray(tile, dtype=float)
        mean = tex.mean(axis=(0, 1))
        # Temper reflected colour so a single enamel, for instance, can carry
        # the iron, coral, cream and navy paint of separate buildings.
        detail = tex - mean
        if name in ("enamel", "paving"):
            # Keep the old swatch colour balance for the painted vertices.
            detail = .40 * detail + .18 * (detail @ LUMA)[:, :, None]
        tex = detail * .95 + mean * .38 + 145
        if name == "paving":
            tex = tex.mean(axis=(0, 1)) + paving_detail(tex.shape[0])[:, :, None]
        tex = np.uint8(np.clip(tex, 0, 255))
        if name in {"siding", "timber", "brick", "slate", "tile", "stone", "rock"}:
            # Extract depth from the unflattened swatch; pastel paint changes
            # pigment without removing the profiles of the original boards.
            source_value = np.asarray(tile, dtype=float) @ LUMA
            fine = np.asarray(Image.fromarray(np.uint8(source_value)).filter(ImageFilter.GaussianBlur(1)), float)
            broad = np.asarray(Image.fromarray(np.uint8(source_value)).filter(ImageFilter.GaussianBlur(6)), float)
            height = np.clip((fine - broad) / 52, -.65, .65)
            tex = surface_relief(tex, depth=18, radius=6, height=height)
        means[name] = tex.mean(axis=(0, 1))
        padded = np.pad(tex, ((6, 6), (6, 6), (0, 0)), mode="edge")
        atlas.paste(Image.fromarray(padded), (x, y))
    atlas.paste("white", (0, 0, 12, 12))
    atlas.save(directory / "boardwalk.jpg", quality=89, optimize=True)
    write_etc(directory / "boardwalk.etc", atlas)
    return means


def chart(coord, pitch, seed):
    length = np.ptp(coord)
    span = min(1, length / pitch)
    return (coord - np.min(coord)) * span / max(length, .00001) + (1 - span) * seed


def paint(source, destination, means):
    data = bytearray(source.read_bytes())
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]
    if "TEXCOORD_0" not in attrs:
        return
    pos, normal, rgba, uv = [accessor(doc, data, size + 28, attrs[k])
                              for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")]
    indices = accessor(doc, data, size + 28, prim["indices"])
    name = source.name.split(".")[0]
    scale = np.array(doc["nodes"][0].get("scale", (1, 1, 1)))
    if name == "shed":
        # Continue the narrow stone plinth beneath the downhill wall. Yard
        # instances bury the extension. Gameplay uses the original box.
        lower_rim = (rgba[:, 3] == 112) & (pos[:, 1] * scale[1] < .04)
        pos[lower_rim, 1] -= round(2.20 / scale[1])
    elif source.name == "lamp.lod2.glb":
        # The coarse coast export culls the thin shaft but retains its collars.
        # Span their gap with the four existing upper pedestal faces.
        height = pos[:, 1] * scale[1]
        rim = np.abs(height - .62) < .001
        pos[rim, 0] = np.rint(pos[rim, 0] * .67)
        pos[rim, 2] = np.rint(pos[rim, 2] * .67)
        pos[rim, 1] = round(3.11 / scale[1])
        pos[np.abs(height - .12) < .001, 1] = 0
    elif source.name == "flag.lod2.glb":
        # A four-sided tapered pole reads better at this distance than the
        # isolated stone plinth. Its top meets the lower tip of the pennant.
        height = pos[:, 1] * scale[1]
        foot, tip = height < .01, np.abs(height - .12) < .001
        for axis in (0, 2):
            pos[foot, axis] = np.rint(pos[foot, axis] * .27)
            pos[tip, axis] = np.rint(pos[tip, axis] * .18)
        pos[tip, 1] = round(2.07 / scale[1])
    reframe = name == "shed" or source.name in ("lamp.lod2.glb", "flag.lod2.glb")
    if reframe:
        bounds = doc["accessors"][attrs["POSITION"]]
        bounds["min"] = pos.min(axis=0).tolist()
        bounds["max"] = pos.max(axis=0).tolist()
    pos = pos * scale
    for group in components(indices, len(pos)):
        pts = pos[group]
        rgb = rgba[group, :3].astype(float)
        r, g, b = rgb.mean(axis=0)
        encoded = round(np.median(rgba[group, 3]) * 64 / 255)
        layer = encoded // 2 + (encoded % 2) * 32 if encoded < 64 else -1
        kind = LAYER.get(layer)
        if name in PLANTS:
            if g > r * .99 and g > b * 1.06:
                kind = "needle" if name == "pine" else "leaf"
            elif r > g * 1.08 and g > b * 1.08 and name != "planter":
                kind = "bark"
        if kind in ("stone", "concrete") and name in PAVING:
            kind = "paving"
        rgba[group, 3] = 255
        if kind is None:
            uv[group] = (224, 224)
            continue
        n = np.abs(normal[group].astype(float).mean(axis=0))
        x, h, z = pts.T
        u, v = (x, z) if n[1] > max(n[0], n[2]) else (z if n[0] > n[2] else x, -h)
        if kind == "timber" and np.ptp(v) > np.ptp(u):
            u, v = v, u
        seed = float(np.mod(pts.mean(axis=0) @ np.array([.732, .271, .517]), 1))
        a, b = SCALE[kind]
        i = NAMES.index(kind)
        for axis, values, pitch, start in ((0, u, a, i % 4), (1, v, b, i // 4)):
            sample = chart(values, pitch, seed)
            uv[group, axis] = np.rint((256 * start + 13 + 234 * sample) * 65535 / 1024)
        # Match the original pigment and vertex shading while letting the
        # source glass, foliage and roofing contribute some of their local hue.
        light = rgb @ LUMA
        hue = means[kind] / (means[kind] @ LUMA)
        strength = .48 if kind in ("glass", "leaf", "needle", "tile", "slate") else .16
        target = rgb * (1 - strength) + light[:, None] * hue * strength
        rgba[group, :3] = np.rint(np.clip(target * 255 / means[kind], 0, 255))
    if reframe:
        header = json.dumps(doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        body = struct.pack("<I4s", len(header), b"JSON") + header + data[20 + size:]
        data = struct.pack("<4sII", b"glTF", 2, len(body) + 12) + body
    destination.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("originals", "output", "textures"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--only", default="", help="Comma-separated kit names freshly exported by Blender")
    args = parser.parse_args()
    selected = set(filter(None, args.only.split(",")))
    make_ground(args.textures)
    means = make_atlas(args.textures)
    for source in sorted(args.originals.glob("*.glb")):
        if not selected or source.name.split(".")[0] in selected:
            paint(source, args.output / source.name, means)
