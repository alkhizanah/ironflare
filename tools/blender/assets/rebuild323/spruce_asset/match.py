"""Compare corresponding height bands in the reference and entry renders."""

from pathlib import Path
import numpy as np
from PIL import Image


def sample(path, ref=False):
    img = np.asarray(Image.open(path).convert("RGB"), dtype=float)
    data = img[26:728, 26:475] if ref else img[49:595, 228:578]
    r, g, b = data.transpose(2, 0, 1)
    y, x = np.mgrid[: len(data), : data.shape[1]]
    silhouette = (r < 165) & (g < 166)
    green = (g > r - 1) & (g > b + 4) & (g < 136) & (g > 12)
    bark = (r > g + 4) & (g > b + 2) & (r < 117) & (abs(x - data.shape[1] * 0.54) < 0.058 * data.shape[1])
    near = np.zeros_like(silhouette)
    for i in range(-7, 8):
        near |= np.roll(silhouette, i, axis=0)
    snow = (b > 156) & (b > r + 7) & (g > 143) & near

    def color(mask):
        if mask.sum() == 0:
            return "-"
        return np.median(data[mask], axis=0).astype(int)

    print(path.name, "bark", color(bark), "green", color(green), "snow", color(snow))
    for label, a, d in (("spire", 0, 0.21), ("middle", 0.21, 0.56), ("skirt", 0.56, 0.95)):
        group = (y >= len(y) * a) & (y < len(y) * d)
        print(
            label,
            "fill %.2f%% snow %.2f%%" % (100 * silhouette[group].mean(), 100 * snow[group].mean()),
            color(green & group),
            color(snow & group),
        )


if __name__ == "__main__":
    sample(Path("zig-out/environment-review/rebuild323/references/036-spruce.png"), True)
    for key in ("before/036", "asset/036", "asset/036-medium", "asset/036-high"):
        path = Path.home() / "ssd/ironflare/rebuild323" / (key + "-entry.png")
        if path.exists():
            sample(path)
