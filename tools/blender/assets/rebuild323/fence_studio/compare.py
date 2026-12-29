"""Run after render-gpu.sh from the repository root.

Compare matching front and rear elevation regions in display RGB. Include
the 10th and 90th percentiles of luma, since averaging alone hides lost grain
and filled-in shadows. This audit never supplies pixels to the paint generator.
"""

from pathlib import Path

import numpy as np
from PIL import Image

out = Path.home() / "ssd/ironflare/rebuild323/studio"
sheet = Path("zig-out/environment-review/rebuild323/references/014-fence.png")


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
        entry = Image.open(out / f"014{tier}-entry.png")
        back = Image.open(out / f"014{tier}-back.png")
        print(f"014{tier}  RGB and P10/P90  |  reference  |  render")
        for name, view, src, dst in (
            ("picket 2", entry, (210, 198, 232, 271), (183, 247, 205, 334)),
            ("mid picket", entry, (385, 204, 400, 264), (391, 247, 409, 333)),
            ("post", entry, (111, 192, 140, 269), (70, 249, 100, 344)),
            ("top rail", entry, (145, 157, 609, 180), (114, 196, 686, 220)),
            ("lower rail", entry, (130, 293, 637, 319), (104, 376, 696, 406)),
            ("kickstand", back, (870, 328, 885, 373), (86, 378, 103, 455)),
            ("drift", entry, (249, 448, 425, 475), (235, 556, 475, 589)),
            ("rail snow", entry, (221, 145, 501, 152), (210, 178, 546, 184)),
            ("end bolt", entry, (131, 162, 141, 174), (78, 201, 93, 216)),
        ):
            print(f"{name:12s}", patch(ref, src, 1536), patch(view, dst, 800))


if __name__ == "__main__":
    compare()
