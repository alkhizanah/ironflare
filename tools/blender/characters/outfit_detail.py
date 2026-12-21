"""Bake contact shadows and material finish into the shipped outfit atlases.

Use the original character asset directory and a separate output directory.
The recipe updates the original-resolution JPEG, mobile ETC2 mips, and tint
means. It also accepts precomputed contact maps from outfit_contact.py.
"""

import argparse
import io
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import numpy as np
from PIL import Image, JpegImagePlugin

from roster_finish import locations
from swat_finish import blur, luminance, smooth, to_float
import swat_paint as pack


# Knit or shell construction, fibre contrast, exposed-edge wear, contact strength.
OUTFITS = {
    "swat": ("ripstop", 0.070, 0.060, 0.20),
    "hazmat": ("coated", 0.025, 0.040, 0.24),
    "storm": ("ripstop", 0.060, 0.061, 0.20),
    "helm": ("twill", 0.068, 0.072, 0.23),
    "crimson_ronin": ("twill", 0.072, 0.069, 0.24),
    "diver": ("neoprene", 0.042, 0.074, 0.23),
    "ember_nomad": ("canvas", 0.088, 0.045, 0.17),
    "ironclad": ("twill", 0.071, 0.086, 0.24),
    "neon_gunslinger": ("leather", 0.060, 0.051, 0.20),
    "neon_revenant": ("coated", 0.033, 0.037, 0.18),
    "signal": ("canvas", 0.082, 0.052, 0.21),
    "vanguard": ("ripstop", 0.057, 0.070, 0.21),
}


def fibres(construction, x, y, z):
    across = x + z * 0.63
    warp = np.sin(across * 290)
    weft = np.sin(y * 330)
    if construction == "ripstop":
        return warp * weft * 0.48 + np.sin(across * 118) * np.sin(y * 118) * 0.30
    if construction == "twill":
        return np.sin((across + 0.72 * y) * 227) * (0.60 + 0.36 * weft)
    if construction == "canvas":
        return warp * 0.28 + weft * (0.36 + 0.34 * warp)
    if construction == "neoprene":
        return 0.74 * np.sin((y + 0.18 * across) * 195) + 0.21 * warp
    return 0.23 * warp * weft


def finish(image, mask, doc, blob, ao, normal, name):
    construction, fibre_strength, wear, contact = OUTFITS[name]
    size = ao.shape[0]
    low = (size, size)
    rgb = to_float(image.resize(low, Image.Resampling.LANCZOS))
    value = luminance(rgb)
    uniform, gear, boot = np.moveaxis(to_float(mask.resize(low, Image.Resampling.BILINEAR)), 2, 0)
    points, valid = locations(doc, blob, size)
    x, y, z = points
    fitted = smooth(0.20, 0.75, y) * (1 - smooth(1.53, 1.70, y))
    textile = np.maximum(uniform, 0.46 * fitted * (1 - gear) * (1 - boot))
    head = smooth(1.49, 1.68, y)
    vivid = rgb.max(axis=2) - rgb.min(axis=2)
    lens = head * smooth(0.065, 0.27, vivid) * smooth(0.10, 0.35, value)
    hard = np.maximum(gear, (1 - textile) * np.maximum(head, 0.38 + 0.20 * boot))
    shell = hard * (1 - lens)

    # The work follows body-space coordinates, so UV seams do not reset the fibres.
    xyz = points[:, valid].T
    abrasion = np.zeros(low, dtype=np.float32)
    abrasion[valid] = 2 * pack.vnoise(xyz, (41, 33, 41), seed=19) - 1
    stipple = np.zeros(low, dtype=np.float32)
    stipple[valid] = 2 * pack.vnoise(xyz, (128, 96, 128), seed=73) - 1
    # Delineate existing stitching and ridges, avoiding an unsharp mask across
    # the whole texture. Normal maps supply the location of finer authored relief.
    edge = value - blur(value, 2.4)
    contour = smooth(0.012, 0.105, edge)
    relief = 0.0
    if normal is not None:
        blue = normal if normal.mode == "L" else normal.getchannel("B")
        slope = 1 - to_float(blue.resize(low, Image.Resampling.BOX))
        relief = np.clip(slope - blur(slope, 2.3), -0.12, 0.19)

    # The neutral lift exposes details in the studio-darkened atlas, while short
    # contact shadows give hardware, belt attachments and cuffs local depth.
    light = (1 - smooth(0.17, 0.68, value)) * (0.026 * textile + 0.019 * shell)
    light += wear * shell * contour * (0.48 + 0.32 * abrasion)
    light += (0.10 * shell + 0.075 * textile) * relief
    pigment = (0.50 * abrasion + 0.34 * stipple + fibres(construction, x, y, z))
    factor = fibre_strength * pigment * textile + 0.038 * shell * abrasion
    factor -= contact * (1 - np.clip(ao, 0, 1)) * (0.66 + 0.34 * shell) * (1 - 0.72 * lens)

    # Carry the treatment through UV gutters for stable lower mip levels.
    weights = valid.astype(np.float32)
    fields = pack.pull_push(np.stack((factor, light, light), axis=2) * weights[:, :, None], weights)
    factor, light = [
        np.asarray(Image.fromarray(channel).resize(image.size, Image.Resampling.BILINEAR))
        for channel in (fields[:, :, 0], fields[:, :, 1])
    ]
    pixels = np.asarray(image).copy()
    for channel in range(3):
        source = pixels[:, :, channel].astype(np.float32) / 255
        shaded = source * (1 + factor) + light * np.sqrt(source)
        pixels[:, :, channel] = np.rint(np.clip(shaded, 0, 1) * 255).astype(np.uint8)
    return Image.fromarray(pixels)


def texture_bytes(image, original, budget):
    # Keep the original JPEG's chroma layout and start from its quantization.
    for scale in (1.0, 1.04, 1.08, 1.12, 1.18, 1.25, 1.35, 1.50):
        tables = {index: [max(1, min(round(value * scale), 255)) for value in table]
                  for index, table in original.quantization.items()}
        output = io.BytesIO()
        image.save(output, "JPEG", qtables=tables, optimize=True,
                   subsampling=JpegImagePlugin.get_sampling(original))
        if output.tell() <= budget:
            return output.getvalue()
    raise ValueError("cannot encode replacement atlas within the original JPEG size")


def write_outfit(source, output, contacts, name):
    model = source / f"{name}.glb"
    doc, blob = pack.read(model)
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view.get("byteOffset", 0)
    data = blob[start:start + view["byteLength"]]
    atlas = Image.open(io.BytesIO(data))
    with Image.open(source / f"{name}.mask.png") as mask_file:
        mask = mask_file.convert("RGB")
    normal_path = source / f"{name}.normal.png"
    # The shipped outfits retain only the blue channel at the contact bake size.
    if not normal_path.is_file():
        normal_path = source / f"{name}.relief.png"
    normal = Image.open(normal_path) if normal_path.is_file() else None
    try:
        ao = np.load(contacts / f"{name}.npy", allow_pickle=False).astype(np.float32)
        result = finish(atlas.convert("RGB"), mask, doc, blob, ao, normal, name)
    finally:
        if normal is not None:
            normal.close()
    payload = texture_bytes(result, atlas, len(data))
    pack.replace_image(model, output / model.name, payload)

    etc_name = f"{name}.m1.etc"
    with (source / etc_name).open("rb") as stream:
        header = stream.read(10)
    magic, width, height, _, alpha = struct.unpack("<4sHHBB", header)
    if magic != b"DFE2" or width != height or alpha:
        raise ValueError(f"unexpected ETC2 layout for {name}")
    with Image.open(io.BytesIO(payload)) as finished:
        pack.etc(finished, output / etc_name, width)
        values = luminance(to_float(finished.resize(mask.size, Image.Resampling.BOX)))
    with (output / etc_name).open("rb") as stream:
        if stream.read(10) != header:
            raise ValueError(f"ETC2 allocation changed for {name}")
    regions = to_float(mask)
    means = (values[:, :, None] * regions).sum(axis=(0, 1)) / np.maximum(regions.sum(axis=(0, 1)), 1)
    (output / f"{name}.parts").write_bytes(struct.pack("<3f", *means))
    print(f"{name}: {atlas.width} × {atlas.height} atlas, {len(payload) - len(data):+,} JPEG bytes", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("names", nargs="*", metavar="outfit")
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"))
    parser.add_argument("--contact", type=Path, help="reuse existing outfit_contact.py bakes")
    args = parser.parse_intermixed_args()
    unknown = set(args.names) - OUTFITS.keys()
    if unknown:
        parser.error(f"Unknown outfit: {', '.join(sorted(unknown))}")
    if args.source.resolve() == args.output.resolve():
        parser.error("Choose a separate output directory.")
    args.output.mkdir(parents=True, exist_ok=True)
    names = args.names or OUTFITS.keys()

    with tempfile.TemporaryDirectory(prefix="outfit-contact-", dir=Path.home() / "ssd/tmp") as scratch:
        contacts = args.contact or Path(scratch)
        if args.contact is None:
            blender = shutil.which(args.blender, path="/usr/bin:/bin")
            if not blender:
                parser.error(f"Blender executable unavailable: {args.blender}")
            worker = Path(__file__).with_name("outfit_contact.py").resolve()
            env = {**os.environ, "PATH": "/usr/bin:/bin", "TMPDIR": scratch, "PYTHONDONTWRITEBYTECODE": "1"}
            env.pop("PYTHONHOME", None)
            env.pop("PYTHONPATH", None)
            subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(worker), "--", str(args.source.resolve()), str(contacts),
                            "1024", *names], env=env, check=True)
        for name in names:
            write_outfit(args.source, args.output, contacts, name)


if __name__ == "__main__":
    main()
