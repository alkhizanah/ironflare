"""Run after render-gpu.sh from the repository root.

Compare matching front and rear elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/028-probe.png")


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
        ("ring", "entry", (224, 30, 234, 37), (350, 52, 356, 57)),
        ("probe", "entry", (235, 92, 246, 171), (360, 103, 366, 173)),
        ("red collar", "entry", (232, 181, 251, 194), (357, 181, 369, 192)),
        ("steel collar", "entry", (232, 289, 250, 301), (357, 282, 369, 292)),
        ("crossbar", "entry", (372, 229, 395, 238), (508, 233, 527, 239)),
        ("shaft", "entry", (344, 395, 354, 421), (481, 399, 488, 417)),
        ("blade", "entry", (281, 470, 301, 500), (433, 451, 457, 476)),
        ("excavation", "entry", (183, 547, 283, 606), (363, 516, 445, 567)),
        ("crest", "entry", (140, 486, 198, 518), (284, 469, 332, 503)),
        ("rear snow", "back", (795, 540, 959, 618), (335, 495, 513, 575)),
    ]
    tiers = [out.parent / "before" / "028"]
    tiers += [
        out / ("028" + tier) for tier in ("", "-medium", "-high") if (out / f"028{tier}-back.png").exists()
    ]
    for stem in tiers:
        images = {
            tag: Image.open(f"{stem}-{tag}.png")
            for tag in ("entry", "back", "front", "rear", "left", "right")
        }
        print(f"{stem.parent.name} {stem.name}  RGB and P10/P90 | reference | model")
        errors = []
        for name, tag, src, dst in patches:
            target = patch(ref, src, 1122)
            sample = patch(images[tag], dst, 800)
            errors.append(np.abs(np.subtract(target[0], sample[0])))
            print(f"{name:16s}", target, sample)
        print("Mean absolute error per channel", round(float(np.mean(errors)), 2))


if __name__ == "__main__":
    compare()
