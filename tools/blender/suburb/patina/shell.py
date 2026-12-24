import glob
import os
import sys

import numpy as np

import core


def depth(path, o, d):
    m = core.load(path)

    return core.Scene(m["p"], m["tri"]).front(o, d)[0]


def compare(a, b, count=24000):
    m = core.load(a)
    lo, hi = m["p"].min(0), m["p"].max(0)
    o, d = core.rays(lo, hi, count, 4)
    x, y = depth(a, o, d), depth(b, o, d)
    scale = max((hi - lo).max() * 0.012, 0.02)
    seen = x < 999

    return ((y > x + scale) & seen).sum() / max(seen.sum(), 1), ((y < x - scale)).sum() / max(seen.sum(), 1), ((y > 999) & seen).sum() / max(seen.sum(), 1)


if __name__ == "__main__":
    for path in sorted(glob.glob(os.path.join(sys.argv[2], "*.glb"))):
        name = os.path.basename(path)

        if len(sys.argv) > 3 and name.split(".")[0] not in sys.argv[3:]:
            continue

        lost, filled, through = compare(os.path.join(sys.argv[1], name), path)
        flag = "  <<<" if lost > 0.004 or through > 0.001 else ""
        print(f"{name:22} deeper {lost:.4f} see-through {through:.4f} filled {filled:.4f}{flag}", flush=True)

    sys.stdout.flush()
    os._exit(0)
