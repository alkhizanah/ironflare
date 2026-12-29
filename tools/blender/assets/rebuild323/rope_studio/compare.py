"""Run after render-gpu.sh from the repository root.

Compare matching front and rear elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/032-rope.png")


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
        ("near zinc", "entry", (105, 602, 118, 626), (107, 525, 114, 534)),
        ("middle zinc", "entry", (209, 272, 215, 307), (107, 224, 114, 378)),
        ("far zinc", "entry", (236, 116, 242, 140), (107, 45, 114, 73)),
        ("near swage", "entry", (144, 453, 167, 481), (106, 511, 116, 520)),
        ("far swage", "entry", (242, 58, 249, 69), (106, 79, 116, 93)),
        ("rear zinc", "back", (836, 272, 842, 307), (107, 238, 114, 369)),
        ("rear swage", "back", (770, 463, 796, 480), (106, 511, 116, 520)),
    ]
    tiers = [out.parent / "before" / "032"]
    tiers += [
        out / ("032" + tier) for tier in ("", "-medium", "-high") if (out / f"032{tier}-back.png").exists()
    ]
    for stem in tiers:
        images = {
            tag: Image.open(f"{stem}-{tag}.png")
            for tag in ("entry", "back", "front", "rear", "left", "right")
        }
        print(f"{stem.parent.name} {stem.name}  RGB and P10/P90 | reference | model")
        errors = []
        for name, tag, src, dst in patches:
            target = patch(ref, src, 1254)
            sample = patch(images[tag], dst, 800)
            errors.append(np.abs(np.subtract(target[0], sample[0])))
            print(f"{name:16s}", target, sample)
        print("Mean absolute error per channel", round(float(np.mean(errors)), 2))


if __name__ == "__main__":
    compare()


def coverage(path):
    """Measure the weakest observed cross-section after conservative box
    filtering. The profile camera sees a 23.6 px sag at 800 pixels wide."""
    im = Image.open(path).convert("L")
    for width in (800, 400, 200):
        f = width / 800
        a = np.asarray(im.resize((width, round(width * 0.8)), Image.Resampling.BOX)).astype(float)
        x = np.arange(round(47 * f), round(753 * f))
        mid = 320 + 11.84 - 23.65 * ((x / f - 400) / 356.6) ** 2
        baseline = np.median(a[int(250 * f) : int(267 * f), x])
        for delta in (-9.33, 9.33):
            y = ((mid + delta) * f).astype(int)
            contrast = baseline - np.min(np.stack([a[y + j, x] for j in (-1, 0, 1)]), axis=0)
            print(
                path.name,
                width,
                "weakest contrast",
                round(float(contrast.min()), 1),
                "gaps",
                sum(contrast < 3),
            )
            assert np.min(contrast) >= 3


for stem in ("032", "032-medium", "032-high"):
    for tag in ("left", "right"):
        file = out / f"{stem}-{tag}.png"
        if file.exists():
            coverage(file)
