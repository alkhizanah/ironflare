"""Bake the remaining outfit finishes onto the existing game UVs.

Use separate source and destination directories. The input artwork for this pass
is the character directory at f42414d7. Body LODs share the main colour atlas.
"""

import argparse
import io
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import swat_paint as bake
from swat_finish import luminance, smooth, to_float

# Material, trim pigment in sRGB, panel pitch in metres, and trim width.
WARDROBE = {
    "crimson_ronin": ("lamellar", (175, 77, 53), 0.067, 0.011),
    "diver": ("pressure", (179, 150, 93), 0.057, 0.010),
    "ember_nomad": ("woven", (202, 157, 111), 0.084, 0.012),
    "hazmat": ("sealed", (208, 211, 162), 0.105, 0.019),
    "helm": ("plate", (151, 144, 122), 0.087, 0.014),
    "ironclad": ("lamellar", (178, 162, 116), 0.093, 0.016),
    "neon_gunslinger": ("leather", (195, 140, 89), 0.075, 0.012),
    "neon_revenant": ("facet", (95, 143, 161), 0.113, 0.008),
    "signal": ("field", (180, 184, 131), 0.091, 0.016),
    "storm": ("facet", (127, 173, 185), 0.079, 0.014),
    "vanguard": ("plate", (156, 176, 186), 0.068, 0.009),
}


def strip(value, centre, width, feather=0.004):
    return 1 - smooth(width, width + feather, abs(value - centre))


def interval(value, low, high, feather=0.012):
    return smooth(low - feather, low, value) * (1 - smooth(high, high + feather, value))


def periodic(value, pitch):
    return (value + pitch * 0.5) % pitch - pitch * 0.5


def locations(doc, blob, resolution):
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]
    faces = bake.accessor(doc, blob, prim["indices"]).reshape(-1, 3)
    uv = bake.accessor(doc, blob, attrs["TEXCOORD_0"])
    face, weights = bake.raster(uv, faces, resolution)
    corners = faces[face]
    xyz = bake.accessor(doc, blob, attrs["POSITION"])[corners]
    w1, w2 = np.moveaxis(weights, 2, 0)
    points = (
        xyz[:, :, 0]
        + (xyz[:, :, 1] - xyz[:, :, 0]) * w1[:, :, None]
        + (xyz[:, :, 2] - xyz[:, :, 0]) * w2[:, :, None]
    )
    return np.moveaxis(points, 2, 0), face >= 0


def finish(image, mask, doc, blob, name):
    kind, accent, pitch, width = WARDROBE[name]
    size = 1024
    rgb = np.asarray(
        image.resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32
    )
    dye = to_float(mask.resize((size, size), Image.Resampling.BILINEAR))
    cloth, gear, boot = np.moveaxis(dye, 2, 0)
    (x, y, z), valid = locations(doc, blob, size)
    ax = abs(x)
    light = luminance(rgb) / 255
    shoulder = interval(ax, 0.20, 0.41) * interval(y, 1.28, 1.60)
    chest = interval(ax, 0, 0.24) * interval(y, 1.06, 1.43)
    knee = interval(ax, 0.055, 0.30) * interval(y, 0.37, 0.655)
    shin = interval(y, 0.12, 0.33) * interval(ax, 0.055, 0.36)
    # Dye masks describe customization only. Large fixed shell and canvas regions
    # also need a surface finish; exclude the head and soft silhouette edges.
    garment = interval(y, 0.32, 1.52) * interval(ax, 0.0, 0.66)
    surface = np.maximum(np.maximum(gear, cloth * 0.80), garment * 0.84)
    # The line direction, breaks and worked surface follow each costume's construction.
    if kind == "lamellar":
        coordinate = y - 0.27 * ax
        territory = np.maximum(chest, shoulder) * surface
        pitch_offset = (
            ((np.floor(x / 0.076) % 2) * 0.016) if name == "crimson_ronin" else 0
        )
        joint = periodic(coordinate + pitch_offset, pitch)
        crest = strip(joint, -0.012, 0.004) * territory
        inset = strip(joint, 0, 0.010) * territory
        badge = strip(ax, 0.255, width) * shoulder
    elif kind in ("sealed", "pressure"):
        # Sealed cuffs and gaiters ring the limb. The diver has a ribbed bellows,
        # while the hazmat suit has two separated bands of reflective tape.
        sleeve = interval(ax, 0.37, 0.68) * interval(y, 1.13, 1.60)
        joint = periodic(ax + 0.12 * z, pitch)
        crest = strip(joint, -0.009, 0.004) * sleeve
        inset = strip(joint, 0, 0.008) * sleeve
        badge = (
            strip(ax + 0.10 * z, 0.43, width)
            + strip(ax + 0.10 * z, 0.466, width * 0.45)
        ) * sleeve
        badge += (strip(y, 0.322, width) + strip(y, 0.36, width * 0.5)) * interval(
            ax, 0.05, 0.32
        )
    elif kind in ("woven", "leather", "field"):
        # Bias-cut cloth, tooled leather or the stitched binding of a field jacket.
        diag = y + (0.85 * x if kind == "woven" else -0.68 * x)
        chosen = chest if kind == "woven" else shoulder if kind == "leather" else knee
        joint = periodic(diag, pitch)
        crest = strip(joint, -0.007, 0.003) * chosen * cloth
        inset = strip(joint, 0, 0.005) * chosen * cloth
        second = strip(periodic(y - 0.71 * x, pitch), 0, 0.003) * chosen * cloth
        inset += second * (0.50 if kind == "leather" else 0.32)
        badge = strip(ax + 0.22 * y, 0.572, width) * shoulder
        if kind == "field":
            badge += strip(y + 0.10 * ax, 1.21, 0.014) * chest
    else:
        # Segmented shoulder shells and separate raised edges on the breastplate.
        joint = periodic(y + (0.67 if kind == "facet" else 0.23) * ax, pitch)
        territory = np.maximum(shoulder, chest * 0.85) * surface
        crest = strip(joint, -0.009, 0.005) * territory
        inset = strip(joint, 0.003, 0.008) * territory
        badge = (
            strip(y + (0.65 if kind == "facet" else -0.40) * ax, 1.39, width) * chest
        )
    # Form the knee cup from nested curves. Keep boot seams down near the ankle.
    cup = np.hypot((ax - 0.165) / 0.105, (y - 0.515) / 0.118)
    rim = strip(cup, 0.87, 0.06, 0.08) * knee * surface
    groove = strip(cup, 1.03, 0.08, 0.06) * knee * surface
    ankle = strip(y - 0.09 * ax, 0.19, 0.009) * shin * boot
    support = np.clip(surface + 0.4 * boot, 0, 1)
    badge = np.clip(badge, 0, 1) * support
    highlight = crease_detail(image, size) * (0.32 * gear + 0.16 * cloth) + (
        crest * 19 - inset * 32 + rim * 24 - groove * 28 - ankle * 18
    )
    delta = np.broadcast_to(highlight[:, :, None], rgb.shape).copy()
    dye_color = np.asarray(accent) * (0.46 + 0.64 * np.sqrt(light))[:, :, None]
    delta += (dye_color - rgb) * badge[:, :, None] * 0.74
    # Keep one broad, silhouette-following construction detail legible at 4–8 m.
    # Dye channels still override hue in game. The work here sets the panel relief.
    if kind in ("lamellar", "plate", "facet"):
        bevel = y + (0.57 if kind == "facet" else 0.27) * ax
        pauldron = shoulder * interval(bevel, 1.41, 1.63) * interval(ax, 0.21, 0.405)
        knee_plate = (1 - smooth(0.73, 0.91, cup)) * knee
        panel = np.maximum(pauldron, 0.83 * knee_plate)
        delta += (dye_color - rgb) * (0.63 * panel)[:, :, None]
        edging = (
            strip(bevel, 1.408, 0.008) * shoulder + strip(cup, 0.8, 0.065, 0.06) * knee
        )
        delta += (27 * edging - 14 * strip(bevel, 1.389, 0.008) * shoulder)[:, :, None]
    elif kind in ("sealed", "pressure"):
        diagonal = y - (0.32 if kind == "sealed" else -0.30) * ax
        yoke = interval(diagonal, 1.295, 1.338) * np.maximum(chest, shoulder)
        seal = strip(diagonal, 1.285, 0.007) * np.maximum(chest, shoulder)
        delta += (dye_color - rgb) * (0.84 * yoke)[:, :, None] - (23 * seal)[:, :, None]
    else:
        # Contrasting woven binding on the wrap, tailored leather shoulder
        # panel or a wide reinforcement patch on the gaiter.
        direction = y + (0.74 * x if kind == "woven" else -0.36 * ax)
        panel = (
            interval(direction, 1.12, 1.205) * chest
            if kind == "woven"
            else (
                interval(direction, 1.22, 1.38) * shoulder
                if kind == "leather"
                else knee * (1 - smooth(0.7, 1.07, cup))
            )
        )
        delta += (dye_color - rgb) * (0.56 * panel)[:, :, None]
        twill = strip(periodic(direction + 0.36 * ax, 0.033), 0, 0.004)
        delta -= (15 * twill * panel)[:, :, None]
    delta *= valid[:, :, None]
    # Retain the high-frequency original above the bake resolution.
    result = np.asarray(image).copy()
    for channel in range(3):
        adjustment = Image.fromarray(delta[:, :, channel].astype(np.float32)).resize(
            image.size, Image.Resampling.BILINEAR
        )
        result[:, :, channel] = np.clip(
            result[:, :, channel].astype(np.float32) + np.asarray(adjustment), 0, 255
        )
    return Image.fromarray(result)


def crease_detail(image, size):
    grey = image.convert("L").resize((size, size), Image.Resampling.LANCZOS)
    return np.clip(
        np.asarray(grey, dtype=np.float32)
        - np.asarray(grey.filter(ImageFilter.GaussianBlur(3))),
        -26,
        32,
    )


def body(source, output, name):
    glb = source / (name + ".glb")
    doc, blob = bake.read(glb)
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    offset = view.get("byteOffset", 0)
    data = blob[offset : offset + view["byteLength"]]
    with (
        Image.open(io.BytesIO(data)) as original,
        Image.open(source / (name + ".mask.png")) as mask_image,
    ):
        mask = mask_image.convert("RGB")
        atlas = finish(original.convert("RGB"), mask, doc, blob, name)
        encoded = io.BytesIO()
        atlas.save(encoded, "JPEG", quality=91, optimize=True, subsampling=0)
    payload = encoded.getvalue()
    bake.replace_image(glb, output / glb.name, payload)
    sidecar = name + ".m1.etc"
    with (source / sidecar).open("rb") as f:
        _, width, height = struct.unpack("<4sHH", f.read(8))
    assert width == height
    with Image.open(io.BytesIO(payload)) as decoded:
        bake.etc(decoded, output / sidecar, width)
        values = luminance(to_float(decoded.resize(mask.size, Image.Resampling.BOX)))
    regions = to_float(mask)
    means = (values[:, :, None] * regions).sum(axis=(0, 1)) / regions.sum(axis=(0, 1))
    (output / (name + ".parts")).write_bytes(struct.pack("<3f", *means))
    print(name, len(payload) - len(data), flush=True)


def sleeve(source, output, name):
    import vmhandgeo
    import vmhandposes
    from vmhandtex import Canvas

    kind, pigment, _, width = WARDROBE[name]
    path = source / ("vmhands_" + name + ".jpg")
    with Image.open(path) as image:
        colors = np.asarray(image.convert("RGB"), dtype=np.float32).copy()
    rects, _ = vmhandgeo.layout(vmhandgeo.build(vmhandposes.rest_pose()))
    canvas = Canvas(colors, rects)
    bounds, u, v, _ = canvas.grid("sleeve")
    fabric = colors[bounds]
    lumin = luminance(fabric)
    edge = np.cos(2 * np.pi * u)
    # Wrap the cuff around the wrist. Its inlaid seam follows the outer panel edge.
    if kind in ("pressure", "sealed"):
        shoulder = 0.67 + 0.016 * edge
        tape = strip(v, shoulder, 0.024) + 0.65 * strip(v, shoulder + 0.066, 0.012)
        relief = -16 * strip(v, shoulder - 0.033, 0.007)
    elif kind in ("lamellar", "plate", "facet"):
        shoulder = 0.42 + (0.068 if kind == "facet" else 0.028) * edge
        panel = interval(v, shoulder, shoulder + 0.22)
        rib = periodic(v - shoulder, 0.069)
        relief = panel * (17 * strip(rib, -0.009, 0.006) - 27 * strip(rib, 0, 0.007))
        tape = 0.74 * strip(v, shoulder + 0.20, width)
    else:
        shoulder = 0.44 + 0.064 * edge
        seam = periodic(u + v * (0.93 if kind == "leather" else -0.77), 0.137)
        relief = interval(v, shoulder, shoulder + 0.25) * (
            9 * strip(seam, 0.013, 0.008) - 16 * strip(seam, 0, 0.009)
        )
        tape = strip(v, shoulder, width) + 0.4 * strip(v, shoulder + 0.04, width * 0.6)
    new = fabric + relief[:, :, None]
    dyed = np.asarray(pigment) * (0.48 + 0.57 * np.sqrt(lumin / 255))[:, :, None]
    fabric[:] = new + 0.72 * np.clip(tape, 0, 1)[:, :, None] * (dyed - new)
    # Debossed grip channels stay on the back-of-hand plate and strap.
    bounds, u, v, _ = canvas.grid("pad")
    pad = colors[bounds]
    chevron = periodic(v + 0.34 * abs(u - 0.5), 0.29)
    pad += (12 * strip(chevron, -0.032, 0.018) - 21 * strip(chevron, 0, 0.025))[
        :, :, None
    ]
    result = Image.fromarray(np.clip(colors, 0, 255).astype(np.uint8))
    result.save(output / path.name, "JPEG", quality=91, optimize=True, subsampling=0)
    with Image.open(output / path.name) as jpeg:
        bake.etc(jpeg, output / path.with_suffix(".etc").name, result.width)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Input and output must be separate directories.")
    args.output.mkdir(parents=True, exist_ok=True)
    for look in args.names or WARDROBE:
        body(args.source, args.output, look)
        sleeve(args.source, args.output, look)
