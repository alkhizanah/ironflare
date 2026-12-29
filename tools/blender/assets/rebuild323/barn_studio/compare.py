"""Run after render-gpu.sh from the repository root.

Compare matching front and left elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/003-barn.png")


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
    for tier in ("", "-medium", "-high"):
        entry = Image.open(out / f"003{tier}-entry.png")
        left = Image.open(out / f"003{tier}-left.png")
        print(f"003{tier}  RGB and P10/P90  |  reference  |  render")
        for name, view, src, dst in (
            ("front logs", entry, (402, 237, 539, 401), (420, 319, 621, 504)),
            ("broadside", left, (147, 747, 303, 883), (158, 365, 342, 464)),
            ("gable", entry, (342, 122, 425, 202), (353, 183, 446, 275)),
            ("door", entry, (274, 280, 347, 363), (272, 371, 356, 458)),
            ("log ends", entry, (550, 280, 571, 307), (639, 366, 657, 388)),
            ("masonry", entry, (408, 421, 582, 461), (431, 523, 662, 563)),
            ("steps", entry, (258, 436, 385, 452), (255, 545, 399, 565)),
            ("fascia", left, (297, 702, 404, 710), (302, 321, 404, 329)),
            ("roof snow", left, (109, 579, 609, 674), (89, 170, 711, 290)),
            ("glass", left, (334, 743, 356, 774), (371, 363, 395, 384)),
        ):
            print(f"{name:12s}", patch(ref, src, 1536), patch(view, dst, 800))


if __name__ == "__main__":
    compare()
