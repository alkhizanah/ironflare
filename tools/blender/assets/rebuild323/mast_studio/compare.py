"""Run after render-gpu.sh from the repository root.

Compare matching front and rear elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/023-mast.png")


def patch(img, rect, width):
    scale = img.width / width
    box = tuple(round(x * scale) for x in rect)
    rgb = np.asarray(img.crop(box).convert("RGB")).reshape(-1, 3).astype(float)
    luma = rgb @ [0.2126, 0.7152, 0.0722]
    return tuple(np.rint(rgb.mean(0)).astype(int).tolist()), tuple(
        np.rint(np.percentile(luma, [10, 90])).astype(int).tolist()
    )


def compare():
    ref = Image.open(sheet)
    # Both orthographic entry angles use the same camera regardless of tier.
    # The mirrored rear view samples the back of the panel beside its clamps.
    patches = [
        ("rotor", "entry", (210, 22, 224, 36), (449, 41, 456, 47)),
        ("vane", "entry", (313, 52, 325, 68), (451, 62, 460, 74)),
        ("porcelain", "entry", (230, 91, 295, 101), (395, 89, 444, 97)),
        ("mast tube", "entry", (234, 155, 240, 180), (401, 139, 404, 170)),
        ("panel", "entry", (323, 402, 369, 468), (452, 367, 490, 422)),
        ("cabinet", "entry", (214, 536, 243, 562), (390, 471, 414, 491)),
        ("stake", "entry", (172, 519, 179, 541), (340, 457, 343, 472)),
        ("anchor", "entry", (425, 666, 455, 692), (509, 579, 527, 594)),
        ("timber", "entry", (307, 686, 351, 707), (439, 583, 461, 596)),
        ("drift", "entry", (119, 681, 164, 705), (314, 574, 361, 596)),
        ("panel back", "back", (657, 405, 681, 462), (312, 375, 330, 416)),
    ]
    tiers = [out.parent / "before" / "023"]
    tiers += [
        out / ("023" + tier) for tier in ("", "-medium", "-high") if (out / f"023{tier}-back.png").exists()
    ]
    for stem in tiers:
        images = {tag: Image.open(f"{stem}-{tag}.png") for tag in ("entry", "back")}
        print(f"{stem.parent.name} {stem.name}  RGB and P10/P90 | reference | model")
        errors = []
        for name, tag, src, dst in patches:
            target = patch(ref, src, 1024)
            sample = patch(images[tag], dst, 800)
            errors.append(np.abs(np.subtract(target[0], sample[0])))
            print(f"{name:16s}", target, sample)
        print("Mean absolute error per channel", round(float(np.mean(errors)), 2))


if __name__ == "__main__":
    compare()
