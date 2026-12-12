import json
import sys

import numpy as np
from PIL import Image


def classes(rgb):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    mx, mn = rgb.max(1), rgb.min(1)
    lum = rgb @ np.array((0.3, 0.59, 0.11))
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    out = {
        "uniform": (b > r + 0.06) & (b > g + 0.04) & (lum < 0.45) & (sat > 0.25),
        "black gear": (sat < 0.22) & (lum < 0.28),
        "tan": (r > b + 0.06) & (lum > 0.18) & (lum < 0.7),
        "white": (lum > 0.6) & (sat < 0.15),
    }

    return out, lum, sat


def stats(img, mask):
    a = np.asarray(Image.open(img).convert("RGB"), np.float32) / 255
    m = np.asarray(Image.open(mask).convert("L")) > 127
    rgb = a[m]
    cls, lum, sat = classes(rgb)

    return {k: {"share": round(float(v.mean()), 3), "lum": round(float(lum[v].mean()), 3) if v.any() else None, "sat": round(float(sat[v].mean()), 3) if v.any() else None} for k, v in cls.items()}


if __name__ == "__main__":
    ref = stats(sys.argv[1], sys.argv[2])
    out = {"ref": ref}

    for spec in sys.argv[3:]:
        name, img, mask = spec.split("=")[0], *spec.split("=")[1].split(":")
        out[name] = stats(img, mask)

    for k in ref:
        line = f"{k:11s} ref lum {ref[k]['lum']} sat {ref[k]['sat']} share {ref[k]['share']}"

        for n in out:
            if n == "ref":
                continue

            o = out[n][k]
            line += f" | {n} lum {o['lum']} sat {o['sat']} share {o['share']}"

        print(line)

    json.dump(out, open("/tmp/claude-1000/colorstats.json", "w"), indent=1)
