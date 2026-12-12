"""Bake material finishes into the shipping weapon UVs and vertex-coloured world LODs.

Pass the unmodified guns directory and a separate output directory. Liner has its own bake.
"""

import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from linerfinish import attribute, ease, load_glb, pad_uv


# Long surfaces, lower furniture, and the treatment on the upper housing.
# Colours are diffuse swatches in display space.
PROFILES = {
    "Nine": ("graphite", "rubber", "flutes"),
    "HandCannon": ("nickel", "walnut", "flutes"),
    "Buzz": ("petrol", "rubber", "vents"),
    "Hornet": ("bronze", "graphite", "flutes"),
    "Whip": ("slate", "khaki", "vents"),
    "Brick": ("graphite", "walnut", "rail"),
    "TriShot": ("olive", "slate", "vents"),
    "ScoutCarbine": ("sand", "graphite", "rail"),
    "Bruiser": ("slate", "khaki", "vents"),
    "Marksman": ("slate", "walnut", "rail"),
    "Tapper": ("olive", "graphite", "rail"),
    "Hunter": ("graphite", "walnut", "rail"),
    "Longshot": ("petrol", "khaki", "rail"),
    "Scatter": ("graphite", "walnut", "flutes"),
    "BarrelRoll": ("bronze", "walnut", "flutes"),
    "Chatter": ("olive", "khaki", "vents"),
    "Anchor": ("petrol", "graphite", "vents"),
    "Spinner": ("nickel", "olive", "vents"),
    "Boomer": ("olive", "walnut", "flutes"),
    "Farsight": ("slate", "olive", "rail"),
    "Nagant": ("nickel", "walnut", "flutes"),
    "Sturm": ("graphite", "walnut", "vents"),
    "Hush": ("petrol", "slate", "rail"),
    "Ranger": ("bronze", "walnut", "flutes"),
    "Breacher": ("graphite", "olive", "vents"),
    "Static": ("slate", "rubber", "rail"),
}
SWATCH = {
    "graphite": (75, 82, 87),
    "rubber": (61, 61, 57),
    "nickel": (143, 148, 146),
    "walnut": (133, 86, 53),
    "petrol": (57, 91, 93),
    "bronze": (132, 106, 77),
    "slate": (80, 96, 115),
    "khaki": (138, 126, 92),
    "olive": (98, 109, 76),
    "sand": (155, 136, 104),
}


def node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"]).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    mat = np.eye(4)
    mat[:3, :3] = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    ) * node.get("scale", (1, 1, 1))
    mat[:3, 3] = node.get("translation", (0, 0, 0))
    return mat


def surfaces(doc, binary):
    parts = []

    def visit(idx, parent):
        node = doc["nodes"][idx]
        mat = parent @ node_matrix(node)
        if "mesh" in node:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                attrs = prim["attributes"]
                xyz = (
                    attribute(doc, binary, attrs["POSITION"]) @ mat[:3, :3].T
                    + mat[:3, 3]
                )
                parts.append((prim, xyz))
        for child in node.get("children", []):
            visit(child, mat)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, np.eye(4))
    all_xyz = np.concatenate([xyz for _, xyz in parts])
    low, high = all_xyz.min(0), all_xyz.max(0)
    axis = int(np.argmax(high - low))
    height = 1 if axis != 1 else 2
    for prim, coords in parts:
        yield prim, ((coords - low) / np.maximum(high - low, 1e-8))[:, [axis, height]]


def atlas_coords(triangles, verts, size):
    # Draw a triangle index buffer, then interpolate original model coordinates at texel centres.
    pix = triangles * size - 0.5
    ids = Image.new("I", (size, size), -1)
    d = ImageDraw.Draw(ids)
    for i, tri in enumerate(pix):
        d.polygon(tri.ravel().tolist(), fill=i)
    index = np.asarray(ids)
    y, x = np.nonzero(index >= 0)
    idx = index[y, x]
    a, b, c = np.moveaxis(pix[idx], 1, 0)
    u, v = b - a, c - a
    offset = np.stack((x, y), axis=1) - a
    area = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    area = np.where(abs(area) < 1e-10, 1, area)
    s = np.clip((offset[:, 0] * v[:, 1] - offset[:, 1] * v[:, 0]) / area, 0, 1)
    t = np.clip((u[:, 0] * offset[:, 1] - u[:, 1] * offset[:, 0]) / area, 0, 1 - s)
    xyz = verts[idx]
    xy = (
        xyz[:, 0]
        + s[:, None] * (xyz[:, 1] - xyz[:, 0])
        + t[:, None] * (xyz[:, 2] - xyz[:, 0])
    )
    return y, x, xy


def finish(rgb, xy, stem):
    x, h = xy.T
    lum = rgb @ np.array([0.25, 0.58, 0.17])
    if stem.startswith(("Optic_", "Sight_")):
        # Preserve chromatic lens coatings; give neutral anodized housings a brushed rim.
        glass = ease(6, 32, rgb.max(1) - rgb.min(1))
        shade = 7 * ease(0.69, 0.91, h) + 5 * np.sin(x * 25)
        cool = (lum * 0.9 + 9 + shade)[:, None] * [0.85, 0.97, 1.06]
        return rgb + (1 - glass[:, None]) * 0.75 * (cool - rgb)
    if stem in ("Bayonet", "Blade_Scimitar", "Blade_Machete"):
        steel = (lum * 0.90 + 17 + 11 * np.sin(9 * h + 3 * x))[:, None] * [
            0.91,
            0.99,
            1.06,
        ]
        grip = ease(4, 28, rgb[:, 0] - rgb[:, 2])
        return (
            steel * (1 - grip[:, None])
            + rgb * (1 + 0.06 * np.sin(x * 90))[:, None] * grip[:, None]
        )
    if stem == "Grenade":
        metal = (lum * 0.85 + 13)[:, None] * [0.91, 1.03, 0.74]
        return rgb * 0.55 + metal * 0.45
    body, lower, pattern = PROFILES[stem.removeprefix("Mid_")]
    furniture = 1 - ease(0.34, 0.55, h)
    wood = ease(0.06, 0.22, (rgb[:, 0] - rgb[:, 2]) / np.maximum(lum, 12))
    if lower == "walnut":
        furniture = np.maximum(furniture, wood * 0.86)
    receiver = np.array(SWATCH[body])
    stock = np.array(SWATCH[lower])
    tint = receiver + furniture[:, None] * (stock - receiver)
    # Keep the underlying baked occlusion, oil stains, fasteners and bright bare-metal edges.
    value = (lum * 0.77 + 18) / 90
    result = rgb * 0.45 + tint * value[:, None] * 0.55
    relief = np.sin((x * 17 + h * 0.7) * np.pi * 2)
    side = (
        ease(0.18, 0.3, x)
        * (1 - ease(0.73, 0.85, x))
        * ease(0.55, 0.68, h)
        * (1 - ease(0.82, 0.91, h))
    )
    if pattern == "flutes":
        relief = -10 * ease(0.35, 0.86, relief) + 5 * ease(0.82, 0.99, relief)
    elif pattern == "vents":
        relief = -17 * ease(0.12, 0.69, relief) * ease(0.56, 0.7, h) + 4 * ease(
            0.75, 0.96, relief
        )
    else:
        relief = -11 * np.exp(-(((h - 0.72) / 0.023) ** 2)) + 6 * np.exp(
            -(((h - 0.755) / 0.016) ** 2)
        )
    ridges = np.sin(2 * np.pi * (h * 14 + x * 9))
    if lower == "walnut":
        ridges = np.sin(h * 115 + 3 * np.sin(x * 19) + np.sin(h * 48 + x * 27))
    brushed = 5 * np.exp(-(((h - 0.84 - 0.025 * np.sin(x * 8)) / 0.06) ** 2))
    result += (relief * side + 4 * ridges * furniture + brushed)[:, None]
    return result


def rewrite(path, out, lossless):
    _, doc, data = load_glb(path)
    binary = bytearray(data)
    parts = list(surfaces(doc, binary))
    stem = path.name.split(".")[0]
    images = {}
    seen = set()
    for prim, coords in parts:
        at = prim["attributes"]
        mat = doc["materials"][prim.get("material", 0)]["pbrMetallicRoughness"]
        if "baseColorTexture" in mat and "TEXCOORD_0" in at:
            idx = doc["textures"][mat["baseColorTexture"]["index"]]["source"]
            faces = attribute(doc, binary, prim["indices"]).reshape(-1, 3)
            uv = attribute(doc, binary, at["TEXCOORD_0"])
            images.setdefault(idx, []).append((uv[faces], coords[faces]))
        elif "COLOR_0" in at and at["COLOR_0"] not in seen:
            seen.add(at["COLOR_0"])
            acc = doc["accessors"][at["COLOR_0"]]
            if acc["componentType"] != 5121:
                raise ValueError((path, acc))
            view = doc["bufferViews"][acc["bufferView"]]
            col = np.ndarray(
                (len(coords), 4),
                np.uint8,
                buffer=binary,
                offset=view.get("byteOffset", 0) + acc.get("byteOffset", 0),
                strides=(view.get("byteStride", 4), 1),
            )
            # glTF vertex colors are linear; the material finish is authored in display space.
            rgb = (col[:, :3] / 255) ** (1 / 2.2) * 255
            col[:, :3] = np.rint(
                255 * (np.clip(finish(rgb, coords, stem), 0, 255) / 255) ** 2.2
            ).astype(np.uint8)
    replacements = {}
    for idx, charts in images.items():
        im = doc["images"][idx]
        view = doc["bufferViews"][im["bufferView"]]
        off = view.get("byteOffset", 0)
        source = Image.open(io.BytesIO(binary[off : off + view["byteLength"]]))
        rgb = np.array(source.convert("RGB"), dtype=np.float32)
        uvs, verts = (np.concatenate(items) for items in zip(*charts))
        y, x, xy = atlas_coords(uvs, verts, source.width)
        result = rgb.copy()
        result[y, x] = finish(rgb[y, x], xy, stem)
        mapped = np.zeros(rgb.shape[:2], bool)
        mapped[y, x] = True
        img = Image.fromarray(pad_uv(rgb, result, mapped))
        stream = io.BytesIO()
        if "A" in source.getbands() and source.getchannel("A").getextrema()[0] < 255:
            img.putalpha(source.getchannel("A"))
        if lossless or "A" in img.getbands():
            img.save(stream, "PNG", compress_level=4)
            im["mimeType"] = "image/png"
        else:
            img.save(stream, "JPEG", quality=94, subsampling=0)
            im["mimeType"] = "image/jpeg"
        replacements[im["bufferView"]] = stream.getvalue()
    payload = bytearray()
    for i, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        content = replacements.get(i, binary[start : start + view["byteLength"]])
        payload.extend(bytes(-len(payload) % 4))
        view["byteOffset"] = len(payload)
        view["byteLength"] = len(content)
        payload.extend(content)
    doc["buffers"][0]["byteLength"] = len(payload)
    payload.extend(bytes(-len(payload) % 4))
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    out.write_bytes(
        struct.pack(
            "<4sIII4s",
            b"glTF",
            2,
            28 + len(header) + len(payload),
            len(header),
            b"JSON",
        )
        + header
        + struct.pack("<I4s", len(payload), b"BIN\0")
        + payload
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--lossless",
        action="store_true",
        help="Use PNG intermediate GLBs as input to tools/etcpack.py for mobile",
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for path in sorted(args.source.glob("*.glb")):
        if path.stem.startswith("Mid_Liner") or path.stem.endswith(".near"):
            continue
        rewrite(path, args.out / path.name, args.lossless)
        print(path.name, flush=True)


if __name__ == "__main__":
    main()
