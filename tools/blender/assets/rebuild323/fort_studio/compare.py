"""Run after render-gpu.sh from the repository root.

Compare matching front and rear elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/018-fort.png")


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
    patches = [
        ("interior top", "entry", (338, 118, 473, 159), (303, 211, 383, 261)),
        ("interior middle", "entry", (276, 187, 377, 245), (328, 297, 441, 345)),
        ("entry toe", "entry", (492, 401, 600, 445), (574, 392, 632, 447)),
        ("front bank", "entry", (106, 387, 229, 440), (201, 412, 329, 455)),
        ("rear upper", "back", (1032, 179, 1197, 230), (432, 226, 530, 266)),
        ("rear middle", "back", (1101, 271, 1263, 331), (338, 319, 470, 361)),
        ("rear lower", "back", (985, 363, 1071, 408), (220, 399, 280, 447)),
        ("rear bank", "back", (1140, 391, 1223, 434), (403, 394, 508, 447)),
    ]
    tiers = [out.parent / "before" / "018"]
    tiers += [
        out / ("018" + tier) for tier in ("", "-medium", "-high") if (out / f"018{tier}-back.png").exists()
    ]
    for stem in tiers:
        images = {tag: Image.open(f"{stem}-{tag}.png") for tag in ("entry", "back")}
        print(f"{stem.parent.name} {stem.name}  RGB and P10/P90 | reference | model")
        for name, tag, src, dst in patches:
            print(f"{name:16s}", patch(ref, src, 1536), patch(images[tag], dst, 800))


if __name__ == "__main__":
    compare()
