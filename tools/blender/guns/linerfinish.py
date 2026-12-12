#!/usr/bin/env python3
"""Bake the Liner finish into its original UV atlas without re-exporting the mesh."""
import argparse
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def load_glb(path):
    data = path.read_bytes()
    json_size, json_type = struct.unpack_from("<I4s", data, 12)
    document = json.loads(data[20:20 + json_size])
    bin_size, bin_type = struct.unpack_from("<I4s", data, 20 + json_size)
    binary = data[28 + json_size:]
    if (data[:4], json_type, bin_type) != (b"glTF", b"JSON", b"BIN\0") or len(binary) != bin_size:
        raise ValueError("Expected a GLB with one binary chunk")
    return data, document, binary


def load_atlas(path):
    _, document, binary = load_glb(path)
    image, = document["images"]
    view = document["bufferViews"][image["bufferView"]]
    offset = view["byteOffset"]
    if len(binary) - offset - view["byteLength"] not in range(4):
        raise ValueError("Expected the Liner's one image at the end of the binary chunk")
    atlas = Image.open(io.BytesIO(binary[offset:offset + view["byteLength"]]))
    if atlas.mode != "RGB" or atlas.size != (1024, 1024):
        raise ValueError("Expected the original 1024 × 1024 RGB Liner atlas")
    return document, binary, np.asarray(atlas, dtype=np.float32), view


def make_glb(document, binary, view, atlas):
    image = io.BytesIO()
    Image.fromarray(atlas).save(image, format="PNG", optimize=True)
    payload = image.getvalue()
    view["byteLength"] = len(payload)
    binary = binary[:view["byteOffset"]] + payload
    document["buffers"][0]["byteLength"] = len(binary)
    binary += bytes(-len(binary) % 4)
    header = json.dumps(document, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(binary))
            + struct.pack("<I4s", len(header), b"JSON") + header
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


def attribute(document, binary, index):
    accessor = document["accessors"][index]
    view = document["bufferViews"][accessor["bufferView"]]
    component = accessor["componentType"]
    dtype = {5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[component]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[accessor["type"]]
    item_size = np.dtype(dtype).itemsize
    data = np.ndarray((accessor["count"], width), dtype, buffer=binary,
                      offset=view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
                      strides=(view.get("byteStride", item_size * width), item_size))
    if accessor.get("normalized"):
        return np.maximum(-1, data.astype(np.float32) / np.iinfo(dtype).max)
    return data


def surface_map(document, binary, size):
    """Rasterize original UV triangles to object-space position and normal."""
    result = np.zeros((size, size, 6), dtype=np.float32)
    valid_uv = np.zeros((size, size), dtype=bool)
    body, magazine = document["meshes"]
    if body["name"] != "body" or magazine["name"] != "magazine":
        raise ValueError("Unexpected Liner mesh layout")
    nodes = {node["mesh"]: node for node in document["nodes"]}
    for mesh_index in (1, 0):
        node = nodes[mesh_index]
        if any(key in node for key in ("matrix", "rotation")):
            raise ValueError("Expected the Liner's original axis orientation")
        primitive, = document["meshes"][mesh_index]["primitives"]
        attrs = primitive["attributes"]
        xyz = attribute(document, binary, attrs["POSITION"])
        xyz = xyz * node.get("scale", [1, 1, 1]) + node.get("translation", [0, 0, 0])
        normal = attribute(document, binary, attrs["NORMAL"])
        positions_and_normals = np.concatenate((xyz, normal), axis=1)
        uv = attribute(document, binary, attrs["TEXCOORD_0"]) * size - .5
        faces = attribute(document, binary, primitive["indices"]).reshape(-1, 3)
        for face in faces:
            a, b, c = uv[face]
            u, v = b - a, c - a
            area = u[0] * v[1] - u[1] * v[0]
            if abs(area) < 1e-6:
                continue
            x0, y0 = np.maximum(np.floor(np.min([a, b, c], axis=0)), 0).astype(int)
            x1, y1 = np.minimum(np.ceil(np.max([a, b, c], axis=0)), size - 1).astype(int) + 1
            y, x = np.ogrid[y0:y1, x0:x1]
            wb = ((x - a[0]) * v[1] - (y - a[1]) * v[0]) / area
            wc = (u[0] * (y - a[1]) - u[1] * (x - a[0])) / area
            wa = 1 - wb - wc
            mask = (wa >= -1e-6) & (wb >= -1e-6) & (wc >= -1e-6)
            weights = np.stack((wa[mask], wb[mask], wc[mask]), axis=1).astype(np.float32)
            result[y0:y1, x0:x1][mask] = weights @ positions_and_normals[face]
            valid_uv[y0:y1, x0:x1][mask] = True
    return result, valid_uv


def ease(low, high, values):
    blend = np.clip((values - low) / (high - low), 0, 1)
    return blend * blend * (3 - 2 * blend)


def band(values, start, stop, feather):
    return ease(start - feather, start, values) * (1 - ease(stop, stop + feather, values))


def box_distance(u, v, center, half, radius):
    qx = abs(u - center[0]) - half[0] + radius
    qy = abs(v - center[1]) - half[1] + radius
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius


def recess(distance, width, rim, floor):
    """Convert a beveled height profile into cavity and local rim light."""
    wall = 1 - ease(-width, 0, distance)
    lip = band(distance, -width * .24, width * .46, width * .52)
    return rim * lip - floor * wall


def grain(size):
    rng = np.random.default_rng(24317)
    sheet = Image.fromarray(rng.integers(0, 256, (size // 5, size // 5), dtype=np.uint8))
    coarse = np.asarray(sheet.resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32)
    fine = rng.normal(0, 1, (size, size)).astype(np.float32)
    return (coarse - 128) / 75, fine


def finish(atlas, surface, mapped):
    x, y, z, _, ny, nz = np.moveaxis(surface, 2, 0)
    lum = atlas @ np.array([.25, .58, .17], dtype=np.float32)
    broad, fine = grain(atlas.shape[0])
    clean = np.asarray(Image.fromarray(lum.round().astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),
                       dtype=np.float32)
    relief = np.clip(lum - clean, -24, 24)
    result = atlas.copy()

    # Retain the source's cavities, mesh joins and shading scale beneath the new materials.
    coating = ease(24, 62, lum)
    warm = ease(.035, .145, (atlas[:, :, 0] - atlas[:, :, 2]) / np.maximum(lum, 12))

    rear = ease(-.478, -.455, x) * (1 - ease(-.322, -.304, x))
    stock = rear * ease(.016, .046, y) * coating * warm
    stock_y = (y - .073) / .017
    stock_wall = np.clip(abs(nz) * .43 + ease(0, 1, ny) * .57, 0, 1)
    stock_tone = .70 * lum + 31 + 4.0 * broad + 1.6 * fine + .30 * relief
    stock_tone += 3.5 * ease(-.8, .8, stock_y)
    polymer = stock_tone[:, :, None] * [1.025, 1.012, .81] + [3, 3, 1]
    result += stock[:, :, None] * (polymer - result)

    # A molded cheek weld has a soft outer bevel, recessed seat, and fine rubber grain.
    # Project in object space so its border follows both sides of the curved stock continuously.
    cheek = box_distance(x, z, (-.401, .0), (.059, .015), .008)
    cheek_support = rear * ease(.038, .053, y) * ease(-.085, .23, ny) * coating
    cheek_inset = (1 - ease(-.0017, .0005, cheek)) * cheek_support
    rubber = (.48 * lum + 16 + 2.2 * broad + 2.5 * fine)[:, :, None] * [1.025, 1.065, .99]
    result += cheek_inset[:, :, None] * (rubber - result)
    seat = recess(cheek, .0025, 16, 6) * cheek_support
    result += seat[:, :, None]
    channel = abs(abs(z) - .0091) - .00053
    channel_length = band(x, -.438, -.365, .004)
    result += (recess(channel, .0008, 4, 11) * channel_length * cheek_inset)[:, :, None]
    # The molded parting line lies outside the pad and ends at the existing stock collar.
    stock_join = np.minimum(abs(x + .337), abs(x + .466)) - .0004
    result += (recess(stock_join, .0009, 5, 10) * stock * stock_wall)[:, :, None]

    # Oil-tempered receiver faces and the bead-blasted handguard share their cavity values.
    receiver = band(x, -.197, .047, .004) * band(y, .001, .093, .011)
    receiver *= coating * warm
    receiver_tone = .76 * lum + 24 + 2.1 * broad + .95 * fine + .32 * relief
    steel = receiver_tone[:, :, None] * [.91, .994, 1.075] + [-3, 0, 2]
    result += receiver[:, :, None] * (steel - result)
    flank = ease(.38, .88, abs(nz)) * coating * warm
    shelf = box_distance(x, y - .045 * (x + .12), (-.120, .079), (.043, .0091), .004)
    shelf_mask = band(x, -.174, -.061, .003) * flank
    result += (recess(shelf, .0024, 10, 15) * shelf_mask)[:, :, None]
    inner = box_distance(x, y - .045 * (x + .12), (-.118, .079), (.035, .0033), .0025)
    result += (recess(inner, .0015, 4, 9) * shelf_mask)[:, :, None]

    # The steel buffer tube ends at the receiver and the existing molded collar.
    tube = band(x, -.313, -.218, .003) * band(y, .051, .085, .004) * (1 - warm)
    tube_coating = ease(16, 37, lum) * tube
    tube_tone = .90 * lum + 12 + 2.4 * broad + .30 * relief
    blued_steel = tube_tone[:, :, None] * [.92, .99, 1.06]
    result += tube_coating[:, :, None] * (blued_steel - result)
    collar = recess(abs(x + .302) - .0007, .0012, 8, 11)
    result += (collar * tube_coating)[:, :, None]

    # Three lengths of burnish around the latch, with the opposite face wearing differently.
    for x0, x1, height, tilt, side in [
        (-.179, -.144, .067, .20, 1), (-.067, -.041, .083, -.09, 1),
        (-.06, -.029, .059, .11, -1), (-.163, -.145, .064, -.22, -1),
    ]:
        mark = y - (height + tilt * (x - x0))
        scuff = band(x, x0, x1, .003) * (1 - ease(.00025, .0014, abs(mark)))
        scuff *= receiver * ease(.4, .8, side * nz)
        result += scuff[:, :, None] * (12 + 4 * broad[:, :, None])

    guard = band(x, .055, .31, .015) * band(y, .035, .105, .005)
    guard *= warm * coating
    guard_tone = .81 * lum + 16 + 3.7 * broad + 1.1 * fine + .27 * relief
    guard_finish = guard_tone[:, :, None] * [1.03, .993, .84]
    result += guard[:, :, None] * (guard_finish - result)

    # Integral grip overmold. Sparse diagonal ribs follow its sloped side faces.
    grip_x = x - .40 * y
    grip = band(grip_x, -.195, -.132, .006) * band(y, -.11, -.032, .007) * coating
    groove = abs(np.mod(225 * y + 66 * x, 1) - .5)
    ribs = (1 - ease(.10, .33, groove)) * ease(.25, .9, abs(nz))
    grip_tone = .68 * lum + 12 + 2.4 * broad + 2.0 * fine - 5 * ribs + .22 * relief
    overmold = grip_tone[:, :, None] * [.99, 1.025, .975]
    result += grip[:, :, None] * (overmold - result)
    return pad_uv(atlas, result, mapped)


def pad_uv(original, finished, mapped):
    """Bleed the finish change into three texels of existing chart padding."""
    changed = (finished - original) * mapped[:, :, None]
    occupied = mapped.copy()
    for _ in range(3):
        padded_change = np.pad(changed, [(1, 1), (1, 1), (0, 0)])
        padded_valid = np.pad(occupied, 1)
        span = occupied.shape[0]
        weight = np.zeros_like(mapped, dtype=np.int8)
        value = np.zeros_like(changed)
        for row, col in ((0, 1), (1, 0), (1, 2), (2, 1)):
            nearby = padded_valid[row:row + span, col:col + span]
            weight += nearby
            value += padded_change[row:row + span, col:col + span] * nearby[:, :, None]
        added = ~occupied & (weight > 0)
        changed[added] = value[added] / weight[added, None]
        occupied |= added
    return np.clip(original + changed + .5, 0, 255).astype(np.uint8)


def atlas_samples(image, uv):
    yx = uv[:, ::-1] * image.shape[0] - .5
    base = np.floor(yx).astype(int)
    mix_y, mix_x = (yx - base).T[:, :, None]
    y, x = base.T
    upper = image[y, x] * (1 - mix_x) + image[y, x + 1] * mix_x
    lower = image[y + 1, x] * (1 - mix_x) + image[y + 1, x + 1] * mix_x
    return upper * (1 - mix_y) + lower * mix_y


def palette_samples(document, binary, original, finished):
    positions, colors, changes = [], [], []
    for model in document["meshes"]:
        primitive, = model["primitives"]
        attrs = primitive["attributes"]
        xy = attribute(document, binary, attrs["TEXCOORD_0"])
        before = atlas_samples(original, xy)
        positions.extend(attribute(document, binary, attrs["POSITION"]))
        colors.extend(before)
        changes.extend(atlas_samples(finished, xy) - before)
    palette = {}
    for xyz, rgb, delta in zip(positions, colors, changes):
        key = tuple(np.rint(xyz * 1e5).astype(int))
        palette.setdefault(key, []).append((rgb, delta))
    return palette


def update_lod(source, output, palette):
    data, doc, binary = load_glb(source)
    model, = doc["meshes"]
    prim, = model["primitives"]
    attrs = prim["attributes"]
    xyz = attribute(doc, binary, attrs["POSITION"])
    color = attribute(doc, binary, attrs["COLOR_0"])
    accessor = doc["accessors"][attrs["COLOR_0"]]
    view = doc["bufferViews"][accessor["bufferView"]]
    if (accessor["componentType"] != 5121 or accessor["type"] != "VEC4"
            or view.get("byteStride", 4) != 4 or not accessor.get("normalized")):
        raise ValueError("Expected original normalized byte RGBA LOD colors")
    colors = np.rint(color * 255).astype(np.uint8)
    for xyz_sample, rgb in zip(xyz, colors[:, :3]):
        key = tuple(np.rint(xyz_sample * 1e5).astype(int))
        candidates = palette[key]
        _, delta = min(candidates, key=lambda sample: np.dot(sample[0] - rgb, sample[0] - rgb))
        rgb[:] = np.clip(np.rint(rgb + delta), 0, 255).astype(np.uint8)
    offset = len(data) - len(binary) + view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    payload = colors.tobytes()
    output.write_bytes(data[:offset] + payload + data[offset + len(payload):])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="Pristine Mid_Liner.glb")
    parser.add_argument("output", type=Path, help="Separate destination Mid_Liner.glb")
    parser.add_argument("--atlas", type=Path, help="Optional PNG for offline review")
    parser.add_argument("--lod", type=Path, nargs=2, action="append", default=[],
                        metavar=("ORIGINAL", "OUTPUT"), help="Transfer the atlas palette to a source LOD")
    args = parser.parse_args()
    if any(source.resolve() == target.resolve()
           for source, target in [(args.original, args.output), *args.lod]):
        parser.error("provide separate original and output paths")
    doc, binary, atlas, view = load_atlas(args.original)
    surface, mapped = surface_map(doc, binary, atlas.shape[0])
    output = finish(atlas, surface, mapped)
    args.output.write_bytes(make_glb(doc, binary, view, output))
    if args.lod:
        palette = palette_samples(doc, binary, atlas, output)
        for source, destination in args.lod:
            update_lod(source, destination, palette)
    if args.atlas:
        Image.fromarray(output).save(args.atlas)


if __name__ == "__main__":
    main()
