"""Compare measured tissue colors and projected crown coverage at equal relative heights."""

from pathlib import Path

import numpy as np
from PIL import Image


def sample(path, cell=None):
    pixels = np.array(Image.open(path).convert("RGB"), float)
    if cell is not None:
        i = cell % 2 * 512
        j = cell // 2 * 768
        pixels = pixels[j : j + 768, i : i + 512]
    # Exclude neutral studio fill, floor, contact penumbra and anti-aliased edge.
    fg = (pixels[:, :, 2] < 153) & (pixels[:, :, 0] < 202)
    y, x = np.where(fg)
    top, bottom = y.min(), y.max()
    h = bottom - top
    b = []
    for low, high in [(0.031, 0.168), (0.201, 0.298), (0.342, 0.576), (0.612, 0.91)]:
        tissue = pixels[
            fg
            & (np.arange(len(pixels))[:, None] > top + low * h)
            & (np.arange(len(pixels))[:, None] < top + high * h)
        ]
        b.append("/".join(str(int(round(v))) for v in np.mean(tissue, axis=0)))
    b.append(str(round(np.sum(fg[: int(top + 0.56 * h)]) / h**2, 3)))
    print(path.stem, cell if cell is not None else "", *b)


if __name__ == "__main__":
    base = Path.home() / "ssd/ironflare/rebuild323"
    for i, angle in enumerate(["entry", "back", "left", "right"]):
        print(angle, "new/middle/old/trunk/crown-area")
        sample(Path("zig-out/environment-review/rebuild323/references/043-palm.png"), i)
        sample(base / "before" / f"043-{angle}.png")
        for tier in ("", "-medium", "-high"):
            p = base / "asset" / f"043{tier}-{angle}.png"
            if p.exists():
                sample(p)
