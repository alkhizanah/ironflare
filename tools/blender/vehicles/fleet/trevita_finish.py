#!/usr/bin/env python3
"""Bake the Trevita race finish onto the stock vehicle's existing UVs and masks."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

TOOLS = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(TOOLS / "cars"))
from faithful import parts


def read_glb(path):
    data = path.read_bytes()
    magic, version, size, json_size, kind = struct.unpack_from("<5I", data)
    if (magic, version, size, kind) != (0x46546C67, 2, len(data), 0x4E4F534A):
        raise ValueError(f"Invalid GLB header for {path}")
    bin_size, bin_kind = struct.unpack_from("<2I", data, json_size + 20)
    if bin_kind != 0x004E4942 or bin_size + json_size + 28 != size:
        raise ValueError(f"Invalid GLB buffer for {path}")
    return json.loads(data[20:20 + json_size]), data[28 + json_size:]


def read_image(doc, blob, slot):
    ref = doc["materials"][slot]["pbrMetallicRoughness"]["baseColorTexture"]
    image = doc["images"][doc["textures"][ref["index"]]["source"]]
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    return Image.open(BytesIO(blob[start:start + view["byteLength"]])).convert("RGB")


def replace_images(doc, blob, replacements, output):
    indices = {}
    for slot, image in replacements.items():
        ref = doc["materials"][slot]["pbrMetallicRoughness"]["baseColorTexture"]
        view = doc["images"][doc["textures"][ref["index"]]["source"]]["bufferView"]
        png = BytesIO()
        image.save(png, format="PNG", optimize=True)
        indices[view] = png.getvalue()

    first = min(indices)
    views = doc["bufferViews"]
    image_views = {image["bufferView"] for image in doc["images"]}
    if not set(range(first, len(views))) <= image_views:
        raise ValueError("Expected embedded images to follow every geometry view")
    result = bytearray(blob[:views[first]["byteOffset"]])
    for i in range(first, len(views)):
        view = views[i]
        start = view["byteOffset"]
        data = indices.get(i, blob[start:start + view["byteLength"]])
        view["byteOffset"] = len(result)
        view["byteLength"] = len(data)
        result.extend(data)
        result.extend(b"\0" * (-len(result) % 4))

    doc["buffers"][0]["byteLength"] = len(result)
    encoded = json.dumps(doc, separators=(",", ":")).encode()
    encoded += b" " * (-len(encoded) % 4)
    output.write_bytes(
        struct.pack("<5I", 0x46546C67, 2, 28 + len(encoded) + len(result), len(encoded), 0x4E4F534A)
        + encoded + struct.pack("<2I", len(result), 0x004E4942) + result
    )


def fragments(mesh, shape):
    height, width = shape
    indices = mesh["idx"].reshape(-1, 3)
    uv = mesh["uv"]
    # Blender's exported slot 1 extends 0.00041 beyond its atlas edge.
    if np.min(uv) < -.0005 or np.max(uv) > 1.0005:
        raise ValueError("Bake expects Trevita's non-repeating UV atlas")
    for (a, b, c), xyz in zip(uv[indices] * [width, height], mesh["pos"][indices], strict=True):
        u = b - a
        v = c - a
        determinant = u[0] * v[1] - u[1] * v[0]
        if abs(determinant) < 1e-8:
            continue
        x0, y0 = np.maximum(0, np.floor(np.min((a, b, c), axis=0)).astype(int))
        x1, y1 = np.minimum((width, height), np.ceil(np.max((a, b, c), axis=0)).astype(int))
        y, x = np.mgrid[y0:y1, x0:x1]
        px = x + .5 - a[0]
        py = y + .5 - a[1]
        s = (px * v[1] - py * v[0]) / determinant
        t = (py * u[0] - px * u[1]) / determinant
        inside = (s >= 0) & (t >= 0) & (s + t <= 1)
        if not np.any(inside):
            continue
        point = xyz[0] + s[inside, None] * (xyz[1] - xyz[0]) + t[inside, None] * (xyz[2] - xyz[0])
        yield y[inside], x[inside], point


def fade(edge0, edge1, value):
    t = np.clip((value - edge0) / (edge1 - edge0), 0, 1)
    return t * t * (3 - 2 * t)


def band(value, low, high, feather):
    return fade(low - feather, low + feather, value) * (1 - fade(high - feather, high + feather, value))


def blend(a, b, weight):
    return a + (b - a) * weight[..., None]


def extend(raster, covered, pixels):
    """Pad unused texels only, keeping neighboring UV islands intact."""
    for _ in range(pixels):
        filled = covered.copy()
        for target, source in [
            (np.s_[1:], np.s_[:-1]), (np.s_[:-1], np.s_[1:]),
            ((slice(None), slice(1, None)), (slice(None), slice(None, -1))),
            ((slice(None), slice(None, -1)), (slice(None), slice(1, None))),
        ]:
            write = covered[source] & ~filled[target]
            raster[target][write] = raster[source][write]
            filled[target] |= write
        covered = filled

    return covered


def cycle(value):
    return value - np.floor(value)


def twill(longitudinal, across, pitch):
    """Directional reflection from alternating warp and weft bundles."""
    along = longitudinal / pitch
    across = across / pitch
    crossing = cycle((np.floor(along) - np.floor(across)) / 4) < .5
    under = np.sin(np.pi * cycle(along)) ** 1.8
    across = np.sin(np.pi * cycle(across)) ** 1.8
    return np.where(crossing, under, across)


def deck_finish(point, weave):
    side, y, z = point.T
    x = np.abs(side)
    # The shaped insert broadens toward the rear haunches and tapers at the roof.
    width = .19 + .23 * band(z, -1.91, -.58, .39)
    edge = x - width
    deck_height = .716 + .092 * fade(-1.82, -.61, z)
    surface = fade(deck_height - .006, deck_height + .015, y)
    ends = band(z, -2.050, .25, .024)
    exposed = (1 - fade(-.006, .011, edge)) * surface * ends
    inlay = band(edge, .013, .027, .004) * surface * ends
    satin = band(edge, .035, .095, .025) * surface * ends
    carbon = np.array([.32, .36, .39]) + (.050 * weave)[..., None]
    return np.c_[carbon, exposed, inlay, satin]


def bake_shell(meshes, original, original_mask, factory):
    rgb = np.asarray(original, dtype=np.float32) / 255
    mask = np.array(original_mask, dtype=np.float32)
    shape = rgb.shape[:2]
    covered = np.zeros(shape, dtype=bool)
    coating = np.zeros((*shape, 3), dtype=np.float32)
    insert = np.zeros((*shape, 6), dtype=np.float32) if factory else None
    conflicts = np.zeros(shape, dtype=bool)
    for mesh in meshes:
        for y, x, point in fragments(mesh, shape):
            side, height, depth = point.T
            rear = 1 - fade(-1.52, -.89, depth)
            shoulders = fade(.19, .34, np.abs(side)) * fade(.56, .74, height)
            weave = twill(depth, side + .40 * height, .012)
            shoulder_finish = rear * shoulders
            # Each shoulder falls into the existing molded rear intake.
            bend = np.abs(side) - (.44 + (1.4 + depth) * .19)
            crease = band(bend + .11 * (height - .74), -.027, .023, .020)
            stamp = shoulder_finish * crease
            supported = 1 - fade(.65, .77, np.abs(side))
            gain = 1 + shoulder_finish * (.17 * weave - .095) - .085 * stamp * supported
            fresh = ~covered[y, x]
            coating[y[fresh], x[fresh]] = np.stack((gain, shoulder_finish, stamp), axis=-1)[fresh]
            if insert is not None:
                detail = deck_finish(point, weave)
                different = np.max(np.abs(insert[y, x, 3:] - detail[:, 3:]), axis=1) > .35
                conflicts[y[~fresh & different], x[~fresh & different]] = True
                insert[y[fresh], x[fresh]] = detail[fresh]
            covered[y, x] = True

    count = np.count_nonzero(covered & (coating[..., 1] > .1))
    coat_pixels = extend(coating, covered, 5)
    paint = (1 - fade(36, 75, mask[..., 0])) * coat_pixels
    paint *= fade(.075, .25, rgb.max(axis=2))
    gain, shoulder, stamp = np.moveaxis(coating, 2, 0)
    color = rgb * (1 + paint * (gain - 1))[..., None]
    primary = paint * shoulder
    mask[..., 0] += primary * (40 - mask[..., 0]) + paint * stamp * 9
    mask[..., 1] += primary * (53 - mask[..., 1])
    mask[..., 2] *= 1 - paint * stamp * .12
    if insert is not None:
        insert[conflicts] = 0
        extend(insert, covered, 5)
        carbon_color = insert[..., :3]
        carbon, inlay, satin = np.moveaxis(insert[..., 3:], 2, 0) * paint
        # Work in surface reflectance. World lighting still supplies the moving highlight.
        color = blend(color, rgb * carbon_color, carbon)
        color = blend(color, rgb * np.array([1.12, 1.05, .82]), inlay * .87)
        color = blend(color, rgb * .94, satin * .6)
        mask = blend(mask, np.array([58, 61, 248]), carbon)
        mask = blend(mask, np.array([77, 139, 255]), inlay * .92)
        mask[..., 0] += satin * (94 - mask[..., 0])
        print(f"Deck insert on {np.count_nonzero(carbon > .4)} texels; "
              f"{np.count_nonzero(conflicts)} UV conflicts protected")
    print(f"Shell coat across {count} shoulder texels")
    return to_image(color), to_image(mask / 255)


def source_carbon(source, shape):
    """Transfer carbon panel roles from the credited source's shared UV atlas."""
    doc = json.loads(source.read_text())
    blob = (source.parent / doc["buffers"][0]["uri"]).read_bytes()
    carbon = np.zeros(shape, dtype=bool)
    other = np.zeros(shape, dtype=bool)
    for mesh in parts(doc, blob):
        material = doc["materials"][mesh["material"]]["name"]
        if material != "Material.002":
            continue
        target = carbon if "carbone" in mesh["name"] else other
        for y, x, _ in fragments(mesh, shape):
            target[y, x] = True

    count = np.count_nonzero(carbon & ~other)
    if count < np.count_nonzero(carbon) * .8:
        raise ValueError("Carbon source coverage conflicts with other surfaces")
    print(f"Carbon source registered on {count} independent texels")
    return carbon & ~other


def grille(point):
    """Cast short louver and crossbar shadows into the stock rear openings."""
    side, y, z = point.T
    x = np.abs(side)
    top = band(x, .242, .482, .026) * band(y, .598, .647, .016)
    bottom = band(x, .244, .731, .028) * band(y + .024 * x, .516, .563, .015)
    cutout = np.maximum(top, bottom) * (1 - fade(-1.994, -1.945, z))
    sweep = y + .021 * x + .012 * x * x
    height = cycle((sweep - .51) / .024)
    width = cycle((x + .014) / .081)
    slat = band(height, .195, .39, .11)
    crossbar = band(width, .10, .27, .095)
    lip = band(height, .185, .268, .055)
    ledge = np.maximum(slat * .69 + lip * .31, crossbar * .58)
    return cutout, ledge


def bake_trim(meshes, stock, high, source, old_mask, factory):
    rgb = np.asarray(stock, dtype=np.float32) / 255
    shape = rgb.shape[:2]
    carbon = source_carbon(high, shape)
    trim = np.zeros((*shape, 5), dtype=np.float32)
    covered = np.zeros(shape, dtype=bool)
    conflict = np.zeros(shape, dtype=bool)
    for mesh in meshes:
        for y, x, point in fragments(mesh, shape):
            side, rise, depth = point.T
            depth_weight = 1 - fade(-1.26, -.65, depth)
            exposed_carbon = depth_weight * carbon[y, x]
            weave = twill(depth + rise * .26, side + .62 * rise, .015)
            ribs = np.maximum(band(np.abs(side), .31, .35, .027),
                              band(np.abs(side), .50, .53, .029))
            diffuser = (1 - fade(.206, .30, rise)) * (1 - fade(-1.47, -1.13, depth))
            channel = exposed_carbon * diffuser * ribs
            vent, ledge = grille(point)
            candidate = np.stack((exposed_carbon, weave, channel, vent, ledge), axis=-1)
            old = covered[y, x]
            inconsistent = (np.abs(trim[y, x, 0] - exposed_carbon) > .45) | (np.abs(trim[y, x, 3] - vent) > .37)
            conflict[y[old & inconsistent], x[old & inconsistent]] = True
            trim[y[~old], x[~old]] = candidate[~old]
            covered[y, x] = True

    trim[conflict] = 0
    count = np.count_nonzero(trim[..., 3] > .15)
    if count < 700:
        raise ValueError("Rear opening projection missed the stock grille")
    extend(trim, covered, 4)
    carbon, weave, rib, opening, ledge = np.moveaxis(trim, 2, 0)
    glow = rgb.max(axis=2)
    # The same fine weave already on the atlas gets a wider secondary weave
    # where daylight can read it. Keep bright badges, lamp housings and bolts.
    carbon *= (1 - fade(.26, .47, glow))
    color = rgb * (1 + carbon * (.34 * weave - .13))[..., None]
    color += ((.030 + .061 * weave) * carbon + .027 * rib)[..., None]
    opening *= 1 - fade(.34, .53, glow)
    baked = .055 + ledge * .38
    grotto = np.stack((baked * .93, baked * .98, baked), axis=-1)
    color = blend(color, grotto, opening * .91)

    strength = np.stack((carbon, rib, opening, ledge), axis=-1)
    small = np.stack([
        np.asarray(Image.fromarray(channel).resize((256, 256), Image.Resampling.BOX))
        for channel in np.moveaxis(strength, 2, 0)
    ], axis=-1)
    carbon, rib, opening, ledge = np.moveaxis(small, 2, 0)
    rim, mask = bake_alloys(source, meshes, stock, old_mask)
    alloy = np.array([1.24, 1.13, .88]) if factory else np.full(3, 1.19)
    color = blend(color, color * alloy, rim)
    mask = blend(mask, np.array([88, 33, 225]), carbon * .85)
    mask = blend(mask, np.array([107, 17, 114]), opening * (1 - ledge * .45))
    mask[..., 2] *= (1 - rib * .20)
    print(f"Grille relief projected into {count} texels; {np.count_nonzero(conflict)} overlaps protected")
    return to_image(color), to_image(mask / 255)


def load_meshes(source, name):
    return parts(*read_glb(source / f"{name}.glb"))


def bake_alloys(source, exterior, original, old_mask):
    shape = (256, 256)
    wheel = np.zeros(shape, dtype=bool)
    protected = np.zeros(shape, dtype=bool)
    for mesh in exterior:
        if mesh["material"] == 0:
            for y, x, _ in fragments(mesh, shape):
                protected[y, x] = True
    for name in ("wheel", "wheelR", "wheel.far", "wheelR.far"):
        for mesh in load_meshes(source, name):
            if mesh["material"] != 0:
                continue
            for y, x, point in fragments(mesh, shape):
                # Painted bright spokes start beyond the hub; fixtures keep the stock finish.
                face = np.linalg.norm(point[:, 1:], axis=1) > .105
                wheel[y[face], x[face]] = True
                protected[y[~face], x[~face]] = True

    overlap = np.count_nonzero(wheel & protected)
    wheel &= ~protected
    if np.count_nonzero(wheel) < 100:
        raise ValueError("Wheel islands are not isolated from the body atlas")
    field = Image.fromarray(np.uint8(wheel) * 255).filter(ImageFilter.MaxFilter(5))
    strength = (np.asarray(field) / 255) * ~protected
    diffuse = np.asarray(original, dtype=np.float32) / 255
    blendmap = Image.fromarray(np.uint8(strength * 255)).resize(original.size, Image.Resampling.BILINEAR)
    strength_hi = (np.asarray(blendmap) / 255) * fade(.08, .43, diffuse.max(2))
    mask = np.empty((*shape, 3), dtype=np.float32)
    mask[:] = np.asarray(old_mask)[0, 0]
    mask = blend(mask, np.array([78, 173, 255]), strength)
    print(f"Alloy {np.count_nonzero(wheel)} isolated texels, {overlap} shared texels protected")
    return strength_hi, mask


def to_image(rgb):
    return Image.fromarray(np.uint8(np.clip(rgb * 255 + .5, 0, 255)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="trevita directory from the stock project source")
    parser.add_argument("output", type=Path)
    parser.add_argument("--high", type=Path, default=Path("~/ai/models/cars/20-koenigsegg-ccxr-trevita/src/scene.gltf").expanduser(),
                        help="credited Trevita model source")
    parser.add_argument("--same-paint", action="store_true", help="preserve silver body panels for the material control")
    args = parser.parse_args()
    source = args.stock.resolve(strict=True)
    output = args.output.resolve()
    if source == output or any(output.glob("body.*")):
        parser.error("output must be separate from the stock input and empty of baked files")
    output.mkdir(parents=True, exist_ok=True)
    doc, blob = read_glb(source / "body.glb")
    if [m.get("name") for m in doc["materials"]] != [
        "Material.002", "Material.005", "Material.010", "Material.001", "Material.004"
    ]:
        raise ValueError("Unexpected Trevita material slot layout")
    body = parts(doc, blob)
    lower = [*load_meshes(source, "body.lod1"), *load_meshes(source, "body.lod2")]
    factory = not args.same_paint
    shell, paint_map = bake_shell(
        [mesh for mesh in body if mesh["material"] == 3],
        read_image(doc, blob, 3), Image.open(source / "body.k4.png").convert("RGB"), factory,
    )
    trim, trim_map = bake_trim(
        [mesh for mesh in body + lower if mesh["material"] == 0], read_image(doc, blob, 0),
        args.high, source, Image.open(source / "body.k1.png").convert("RGB"), factory,
    )
    tire_map = Image.new("RGB", (4, 4), (231, 0, 255))
    replace_images(doc, blob, {0: trim, 3: shell}, output / "body.glb")
    for slot, image in [(1, trim_map), (2, tire_map), (4, paint_map)]:
        image.save(output / f"body.k{slot}.png", optimize=True)

    subprocess.run([sys.executable, str(TOOLS / "etcpack.py"), str(output / "body.glb")],
                   env={**os.environ, "ETC_MAX": "1024"}, check=True)
    for slot in (2, 3):
        (output / f"body.m{slot}.etc").unlink()
    subprocess.run([
        sys.executable, str(Path(__file__).with_name("pbrpack.py")),
        *(str(output / f"body.k{slot}.png") for slot in (1, 2, 4)),
    ], check=True)


if __name__ == "__main__":
    main()
