"""Build tiny dye masks for eight-angle cards and the shared first-person hand UVs.

Run with the existing Blender and etcpak tools, passing the character asset directory
and a temporary work directory. All outfits use the same hand UV layout.
"""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from vmhandtex import etc
import vmhandgeo
import vmhandposes

GLOVE = float(os.environ.get("GLOVE", "0.55"))


def save_mask(mask, stem):
    mask.save(str(stem) + ".mask.png", optimize=True)
    etc(str(stem) + ".mask.etc", mask)


def write_means(stem, colors, regions):
    rgb = np.asarray(colors.convert("RGB"), dtype=np.float32) / 255
    light = rgb @ np.array([.3, .59, .11], dtype=np.float32)
    means = (light[..., None] * regions).sum(axis=(0, 1)) / np.maximum(regions.sum(axis=(0, 1)), 1)
    Path(str(stem) + ".parts").write_bytes(struct.pack("<3f", *means))


def hand_mask():
    rects, _ = vmhandgeo.layout(vmhandgeo.build(vmhandposes.rest_pose()))
    # Preserve hard palm pads, buckles and exposed hardware at their original colours.
    size = 128
    v, u = np.mgrid[:size, :size]
    u, v = (u + .5) / size, 1 - (v + .5) / size
    mask = np.zeros((size, size, 3), np.uint8)
    for name, (x, y, w, h) in rects.items():
        if name in ("pad", "sleeve"):
            continue
        channel = 1 if name in ("strap", "tab") else 2
        pad = .003
        inside = (u >= x-pad) & (u <= x+w+pad) & (v >= y-pad) & (v <= y+h+pad)
        mask[inside, channel] = 255 if channel == 1 else round(255 * GLOVE)
    return Image.fromarray(mask)


def card_mask(work):
    # Each 16 x 32 subimage exceeds the largest natural card height (24 px).
    atlas = np.zeros((32, 128, 3), np.uint8)
    for k in range(8):
        image = np.asarray(Image.open(work / "card" / f"f{k}.png").convert("RGBA"), dtype=np.float32)
        h, w = image.shape[:2]
        area = image.reshape(32, h // 32, 16, w // 16, 4)
        alpha = area[..., 3:4]
        rgb = (area[..., :3] * alpha).sum(axis=(1, 3)) / np.maximum(alpha.sum(axis=(1, 3)), 1)
        atlas[:, k*16:(k+1)*16] = np.rint(rgb).astype(np.uint8)
    return Image.fromarray(atlas)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    assets = args.assets.resolve()
    hands = hand_mask()
    save_mask(hands, assets / "vmhands")
    for body_mask in sorted(assets.glob("*.mask.png")):
        name = body_mask.name.split(".")[0]
        if body_mask.name != name + ".mask.png" or not (assets / (name + ".glb")).is_file():
            continue
        work = args.work.resolve() / name
        subprocess.run(["blender", "-b", "-t", "1", "--factory-startup", "--python-exit-code", "1",
                        "--python", str(HERE / "char_lods.py"), "--", str(assets / "soldier.glb"),
                        str(assets), name, str(work)], check=True, env={**os.environ, "CARD_MASK_ONLY": "1"})
        mask = card_mask(work)
        stem = assets / (name + ".card")
        save_mask(mask, stem)
        with Image.open(str(stem) + ".png") as card:
            weights = np.asarray(mask.resize(card.size, Image.Resampling.BILINEAR), dtype=np.float32) / 255
            weights *= np.asarray(card.convert("RGBA"), dtype=np.float32)[..., 3:4] / 255
            write_means(stem, card, weights)
        hand_stem = assets / ("vmhands_" + name)
        with Image.open(str(hand_stem) + ".jpg") as sleeve:
            write_means(hand_stem, sleeve.resize(hands.size, Image.Resampling.BOX), np.asarray(hands, dtype=np.float32) / 255)


if __name__ == "__main__":
    main()
