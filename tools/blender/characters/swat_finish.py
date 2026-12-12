"""Repaint the SWAT body, hands and impostor from the pinned unpainted artwork.

Run from the repository with Python, NumPy, Pillow and the usual etcpak setup:
    python3 tools/blender/characters/swat_finish.py --output /tmp/swat-finish
"""
import argparse
import io
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import swat_paint as bake


ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path("src/client/assets/characters")
SOURCE_REVISION = "19860028df24517bc5d913627d7e58ece3540518"
BLUE_TEXTILE = np.array((0.65, 1.02, 1.55), dtype=np.float64)


def smooth(lo, hi, value):
    x = np.clip((value - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def luminance(values):
    return values[..., 0] * 0.3 + values[..., 1] * 0.59 + values[..., 2] * 0.11


def to_float(image):
    return np.asarray(image, dtype=np.float32) / 255


def blur(values, radius):
    image = Image.fromarray(np.rint(values * 255).astype(np.uint8))
    return to_float(image.filter(ImageFilter.GaussianBlur(radius)))


def cloud(size, frequency, seed):
    rng = np.random.default_rng(seed)
    grid = Image.fromarray(rng.integers(35, 220, size=(frequency, frequency), dtype=np.uint8))
    return to_float(grid.resize((size, size), Image.Resampling.BICUBIC)) - 0.5


def semantic_masks(doc, blob, size):
    primitive = doc["meshes"][0]["primitives"][0]
    attrs = primitive["attributes"]
    positions = bake.accessor(doc, blob, attrs["POSITION"])
    normals = bake.accessor(doc, blob, attrs["NORMAL"])
    uv = bake.accessor(doc, blob, attrs["TEXCOORD_0"])
    triangles = bake.accessor(doc, blob, primitive["indices"]).reshape(-1, 3)
    centres = positions[triangles].mean(axis=1)
    direction = normals[triangles].mean(axis=1)
    size_small = 1024
    stencil = Image.new("RGB", (size_small, size_small))
    draw = ImageDraw.Draw(stencil)
    for face, centre, normal in zip(triangles, centres, direction):
        x, y, z = centre
        # Use existing mapped helmet geometry; limit lens work to the forward shell.
        head = y > 1.57 and abs(x) < 0.16
        facing = head and normal[2] > -0.15 and z > 0.02
        shoulder = 0.15 < abs(x) < 0.43 and 1.32 < y < 1.57 and normal[1] > -0.35
        knee = 0.07 < abs(x) < 0.34 and 0.43 < y < 0.68 and z > 0.01 and normal[2] > -0.12
        chest = abs(x) < 0.18 and 1.04 < y < 1.40 and z > 0.085 and normal[2] > 0.32
        plates = 255 if shoulder or knee else 148 if chest else 0
        draw.polygon([tuple(point * size_small) for point in uv[face]],
                     fill=(255 if head else 0, 255 if facing else 0, plates))
    return to_float(stencil.filter(ImageFilter.GaussianBlur(1.05))
                    .resize((size, size), Image.Resampling.BILINEAR))


def weave(size):
    coordinates = np.arange(size, dtype=np.float32)
    warp = np.sin(coordinates * (2 * np.pi / 6.5))
    weft = np.sin(coordinates * (2 * np.pi / 8.5))
    return warp[:, None] * weft[None, :]


def paint_body(image, mask, doc, blob):
    source = to_float(image)
    size = image.width
    dye = to_float(mask.resize(image.size, Image.Resampling.BILINEAR))
    cloth, gear, boots = (dye[..., channel] for channel in range(3))
    head, forward, plates = np.moveaxis(semantic_masks(doc, blob, size), 2, 0)
    value = luminance(source)
    # Use a normalized cloth-only filter, so bright seams and nearby disconnected gear
    # cannot bleed into the base cloth as its broad faceted lighting is softened.
    core = blur(value * cloth, 6.0) / np.maximum(blur(cloth, 6.0), 0.025)
    folds = np.maximum(0.0, (value * 0.58 + core * 0.42) - 0.025)
    soft_texture = cloud(size, 99, 74)
    fibers = weave(size)
    abrasion = cloud(size, 220, 119)
    cloth_value = (0.145 + 0.97 * folds + 0.073 * soft_texture +
                   0.045 * abrasion + 0.010 * fibers)
    deep_blue = cloth_value[..., None] * BLUE_TEXTILE
    cloth_weight = cloth * (1 - head)
    painted = source * (1 - cloth_weight[..., None]) + deep_blue * cloth_weight[..., None]
    # Retain webbing and pouch seams. Give broad raised shells a cooler, brighter ceramic
    # finish and use the existing edge/abrasion contours for scuffs on those shells.
    middle = smooth(0.09, 0.29, value)
    bright = smooth(0.2, 0.46, value)
    edge = np.clip(value - blur(value, 3.0), 0, 0.18)
    cool_shell = source * (0.92, 1.06, 1.16)
    cool_shell += (0.055 * middle + 0.155 * bright + edge * 0.45 +
                   0.022 * abrasion)[..., None] * (0.88, 1.02, 1.12)
    pale_ceramic = plates * (0.07 + 0.19 * smooth(0.10, 0.36, value) + 0.15 * edge)
    cool_shell += pale_ceramic[..., None] * (1.14, 1.11, 1.03)
    painted += (cool_shell - source) * (gear * 0.90)[..., None]
    painted += (source * (0.12, 0.1, 0.07) + edge[..., None] * 0.075) * boots[..., None]
    cyan = smooth(0.025, 0.115, source[..., 2] - source[..., 0])
    glass = forward * cyan * smooth(0.12, 0.30, value)
    lens_ramp = smooth(0.12, 0.42, value)
    lens = np.stack((0.05 + lens_ramp * 0.18,
                     0.17 + lens_ramp * 0.51,
                     0.24 + lens_ramp * 0.58), axis=2)
    painted = painted * (1 - glass[..., None]) + lens * glass[..., None]
    return Image.fromarray(np.rint(np.clip(painted, 0, 1) * 255).astype(np.uint8))


def blue_weight(rgb):
    value = luminance(rgb)
    hue = smooth(0.02, 0.14, rgb[..., 2] - rgb[..., 0])
    return hue * smooth(0.035, 0.13, value)


def paint_hands(image):
    source = to_float(image)
    value = luminance(source)
    cloth = blue_weight(source)
    cloth_value = 0.145 + 0.97 * np.maximum(value - 0.025, 0)
    fibers = weave(image.width)
    fabric = (cloth_value + 0.009 * fibers)[..., None] * BLUE_TEXTILE
    hardness = smooth(0.08, 0.32, value)
    edge = np.clip(value - blur(value, 2), 0, 0.14)
    gear = source * np.array((0.98, 1.06, 1.12))
    gear += (hardness * 0.035 + edge * 0.21)[..., None]
    return to_image(gear * (1 - cloth[..., None]) + fabric * cloth[..., None])


def paint_card(image):
    source = to_float(image)
    rgb = source[..., :3]
    value = luminance(rgb)
    rows = np.arange(image.height, dtype=np.float32)[:, None] / image.height
    cloth = blue_weight(rgb) * smooth(0.25, 0.37, rows)
    # The source atlas is shaded slightly darker than the rig for its distance fade.
    fabric = (0.093 + 0.97 * np.maximum(value - 0.025, 0))[..., None] * BLUE_TEXTILE
    gear = rgb * np.array((0.98, 1.06, 1.13))
    gear += (0.053 * smooth(0.09, 0.26, value))[..., None]
    kit = gear * (1 - cloth[..., None]) + fabric * cloth[..., None]
    visor = (smooth(0.16, 0.196, rows) * (1 - smooth(0.25, 0.30, rows)) *
             smooth(0.012, 0.075, rgb[..., 2] - rgb[..., 0]) * smooth(0.10, 0.19, value))
    glass = rgb * (0.82, 1.48, 1.55) + np.array((0.0, 0.018, 0.022))
    kit += (glass - kit) * visor[..., None]
    return to_image(np.concatenate((kit, source[..., 3:4]), axis=2))


def to_image(values):
    return Image.fromarray(np.rint(np.clip(values, 0, 1) * 255).astype(np.uint8))


def pack_card(image, output):
    chain = [image]
    while min(chain[-1].size) > 4:
        w, h = chain[-1].size
        chain.append(chain[-1].resize((w // 2, h // 2), Image.Resampling.LANCZOS))
    with output.open("wb") as stream:
        stream.write(struct.pack("<4sHHBB", b"DFE2", image.width, image.height, len(chain), 1))
        for level in chain:
            data = bake.etcpak.compress_etc2_rgba(level.tobytes(), level.width, level.height)
            stream.write(struct.pack("<I", len(data)))
            stream.write(data)


def body(source, mask, output):
    doc, blob = bake.read(source)
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    start = view["byteOffset"]
    original = Image.open(io.BytesIO(blob[start:start + view["byteLength"]])).convert("RGB")
    atlas = paint_body(original, mask, doc, blob)
    jpeg = io.BytesIO()
    atlas.save(jpeg, "JPEG", quality=93, optimize=True, subsampling=0)
    data = jpeg.getvalue()
    bake.replace_image(source, output / "swat.glb", data)
    decoded = Image.open(io.BytesIO(data))
    bake.etc(decoded, output / "swat.m1.etc", 2048)
    values = luminance(to_float(decoded.resize(mask.size, Image.Resampling.BOX)))
    regions = to_float(mask)
    means = (values[..., None] * regions).sum(axis=(0, 1)) / regions.sum(axis=(0, 1))
    (output / "swat.parts").write_bytes(struct.pack("<3f", *means))
    print("SWAT body JPEG", len(data), "dye means", list(means))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="write the seven generated SWAT assets here")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    names = ("swat.glb", "swat.mask.png", "vmhands_swat.jpg", "swat.card.png")
    with TemporaryDirectory(prefix="swat-art-source-") as directory:
        source = Path(directory)
        for name in names:
            data = subprocess.check_output(["git", "show", f"{SOURCE_REVISION}:{SOURCE / name}"], cwd=ROOT)
            (source / name).write_bytes(data)
        with Image.open(source / "swat.mask.png") as original_mask:
            body(source / "swat.glb", original_mask.convert("RGB"), output)
        with Image.open(source / "vmhands_swat.jpg") as original_hands:
            hands = paint_hands(original_hands.convert("RGB"))
        hands.save(output / "vmhands_swat.jpg", "JPEG", quality=92, optimize=True, subsampling=0)
        with Image.open(output / "vmhands_swat.jpg") as decoded_hands:
            bake.etc(decoded_hands, output / "vmhands_swat.etc", hands.width)
        with Image.open(source / "swat.card.png") as original_card:
            card = paint_card(original_card.convert("RGBA"))
        card.save(output / "swat.card.png", optimize=True)
        pack_card(card, output / "swat.card.etc")


if __name__ == "__main__":
    main()
