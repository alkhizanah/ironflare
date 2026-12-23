import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from ortho import ortho

PX = 0.008


def look(path, axis, sign):
    model, depth, hit, mix, u0, v0 = ortho(path, axis, sign, PX)
    weight = np.dstack([mix, 1 - mix.sum(2)])
    way = (model.normal[model.tri[hit]].astype(float) * weight[..., None]).sum(2)[:, :, axis] * sign

    return depth, hit >= 0, way, round(u0 / PX), round(v0 / PX)


def frame(a, b):
    u, v = min(a[3], b[3]), min(a[4], b[4])
    high = max(a[4] + a[0].shape[0], b[4] + b[0].shape[0]) - v
    wide = max(a[3] + a[0].shape[1], b[3] + b[0].shape[1]) - u
    out = []

    for depth, hit, way, x, y in (a, b):
        z, h = np.full((high, wide), -1e9), np.zeros((high, wide), bool)
        z[y - v : y - v + depth.shape[0], x - u : x - u + depth.shape[1]] = depth
        h[y - v : y - v + depth.shape[0], x - u : x - u + depth.shape[1]] = hit
        w = np.zeros((high, wide))
        w[y - v : y - v + depth.shape[0], x - u : x - u + depth.shape[1]] = way
        out += [z, h, w]

    return out


def thick(mask):
    core = mask.copy()

    for axis in (0, 1):
        for step in (-2, -1, 1, 2):
            core &= np.roll(mask, step, axis)

    return core.sum() * PX * PX


def work(job):
    before, after = job
    worst = []

    for axis, sign in ((0, 1), (0, -1), (2, 1), (2, -1)):
        za, ha, wa, zb, hb, wb = frame(look(before, axis, sign), look(after, axis, sign))
        both = ha & hb
        worst.append([thick(hb & ~ha), thick(ha & ~hb), thick(both & (zb > za + 0.03)), thick(both & (zb < za - 0.03)), thick(both & (np.abs(wa - wb) > 0.3))])

    return Path(after).name, np.array(worst).max(0)


if __name__ == "__main__":
    a, b = map(Path, sys.argv[1:3])
    jobs = [(str(f), str(b / f.name)) for f in sorted(a.glob("*.glb")) if (b / f.name).exists()]

    with ProcessPoolExecutor(6) as pool:
        for name, bad in pool.map(work, jobs):
            if bad.max() > 0.002:
                print(name, "grown %.3f lost %.3f covered %.3f opened %.3f turned %.3f" % tuple(bad), flush=True)

    print("checked", len(jobs))
