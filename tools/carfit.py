import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))

PARAMS = {
    "diffuse": (1.0, 0.2, 0.2, 3.0),
    "spec": (1.0, 0.2, 0.0, 3.0),
    "ao": (1.0, 0.3, 0.0, 1.0),
    "exposure": (1.0, 0.2, 0.3, 3.0),
    "floor": (0.5, 0.2, 0.0, 1.0),
    "floor_h": (0.6, 0.2, 0.05, 1.5),
    "down": (0.6, 0.2, 0.0, 1.0),
    "aces": (0.0, 0.3, 0.0, 1.0),
    "coat": (0.5, 0.3, 0.0, 1.5),
    "coat_lod": (2.5, 1.0, 0.0, 6.0),
    "paint_rough": (0.1, 0.15, 0.03, 0.9),
    "rough_b": (0.0, 0.05, -0.2, 0.4),
    "metal": (0.85, 0.2, 0.0, 0.95),
    "horizon": (2.0, 1.0, 0.0, 6.0),
}


SPACES = {
    "b10": {"t0": (1.4, 0.3, 0.0, 4.0), "t1": (1.0, 0.3, 0.0, 4.0), "t3": (0.72, 0.1, 0.3, 0.98)},
}


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def load(path, size):
    im = Image.open(path).convert("RGBA")

    if im.size != size:
        im = im.resize(size, Image.BOX)

    a = np.asarray(im, np.float64) / 255

    return lin(a[..., :3]), a[..., 3]


class Lab:
    def __init__(self, out, kind, runner, env):
        self.out = out
        self.kind = kind
        self.req = os.path.join(out, "req.txt")
        self.n = 0
        os.makedirs(out, exist_ok=True)

        for f in os.listdir(out):
            if f.endswith(".done") or f.startswith("e"):
                os.remove(os.path.join(out, f))

        e = dict(os.environ)
        e.update(env)
        e["DF_LABREQ"] = self.req
        e["KIND"] = str(kind)
        self.proc = subprocess.Popen([runner], env=e, stdout=open(os.path.join(out, "game.log"), "w"), stderr=subprocess.STDOUT)

    def shoot(self, fit, cams, size=(1600, 1120), tag=None):
        self.n += 1
        tag = tag or f"e{self.n}"
        fit = {"track": 0.0, **fit}
        lines = [f"out={self.out}", f"tag={tag}", f"kind={self.kind}", f"size={size[0]},{size[1]}", "fit=" + ",".join(f"{k}={v:.5f}" for k, v in fit.items())]

        for name, c in cams.items():
            lines.append(f"cam={name}:" + ",".join(f"{x:.5f}" for x in list(c["eye"]) + list(c["target"]) + [c["fovy"]]))

        lines.append("end=1")
        tmp = self.req + ".tmp"

        with open(tmp, "w") as f:
            f.write("\n".join(lines) + "\n")

        os.replace(tmp, self.req)
        done = os.path.join(self.out, f"{tag}.done")
        t0 = time.time()

        while not os.path.exists(done):
            if self.proc.poll() is not None:
                raise RuntimeError("game exited")

            if time.time() - t0 > 240:
                raise RuntimeError("lab timeout")

            time.sleep(0.05)

        os.remove(done)

        return {name: os.path.join(self.out, f"{tag}_{name}.png") for name in cams}

    def close(self):
        self.proc.terminate()

        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def pool(a, k=4):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    shape = (h // k, k, w // k, k) + a.shape[2:]

    return a[:h, :w].reshape(shape).mean(axis=(1, 3))


def region_means(rgb, alpha, regions):
    out = {}

    for name, rects in regions.items():
        px = [rgb[y0:y1, x0:x1][alpha[y0:y1, x0:x1] > 0.9] for x0, y0, x1, y1 in rects]
        p = np.concatenate(px)
        out[name] = p.mean(0) if len(p) else np.zeros(3)

    return out


def score(shots, truth, regions, size):
    total = 0.0
    parts = {}

    for name, path in shots.items():
        g, ga = load(path, size)
        t, ta = truth[name]
        gs, gas, ts, tas = pool(g), pool(ga), pool(t), pool(ta)
        m = (gas > 0.99) & (tas > 0.99)
        mae = float(np.abs(gs[m] - ts[m]).mean() / max(ts[m].mean(), 1e-3))
        parts[name] = mae
        total += mae

        if name in regions:
            gm = region_means(g, ga, regions[name])
            tm = region_means(t, ta, regions[name])
            r = float(np.mean([np.abs(np.log(gm[k] + 0.01) - np.log(tm[k] + 0.01)).mean() for k in gm]))
            parts[name + "_regions"] = r
            total += r

    return total, parts


def nelder_mead(f, x0, step, iters, lo, hi):
    n = len(x0)
    clip = lambda p: np.clip(p, lo, hi)
    pts = [clip(np.array(x0, float))]

    for i in range(n):
        p = np.array(x0, float)
        p[i] += step[i] if p[i] + step[i] <= hi[i] else -step[i]
        pts.append(clip(p))

    vals = [f(p) for p in pts]

    for _ in range(iters):
        order = np.argsort(vals)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        c = np.mean(pts[:-1], 0)
        xr = clip(c + (c - pts[-1]))
        fr = f(xr)

        if fr < vals[0]:
            xe = clip(c + 2 * (c - pts[-1]))
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = clip(c + 0.5 * (pts[-1] - c) if fr >= vals[-1] else c + 0.5 * (xr - c))
            fc = f(xc)

            if fc < min(fr, vals[-1]):
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = clip(pts[0] + 0.5 * (pts[i] - pts[0]))
                    vals[i] = f(pts[i])

        if np.std(vals) < 1e-5:
            break

    i = int(np.argmin(vals))

    return pts[i], vals[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--truth", required=True)
    ap.add_argument("--cams", required=True)
    ap.add_argument("--regions", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--runner", required=True)
    ap.add_argument("--kind", type=int, default=1)
    ap.add_argument("--car", default="trevita")
    ap.add_argument("--prefix", default="source")
    ap.add_argument("--free", default=",".join(PARAMS))
    ap.add_argument("--start", default="")
    ap.add_argument("--iters", type=int, default=300)
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("--space", default="")
    ap.add_argument("--bin", default="")
    a = ap.parse_args()

    size = (800, 560)
    cams = json.load(open(a.cams))
    regions = {"rear": json.load(open(a.regions))} if a.regions else {}
    truth = {name: load(os.path.join(a.truth, f"{a.prefix}_{a.car}_{name}.png"), size) for name in cams}
    space = SPACES[a.space] if a.space else PARAMS
    fit = {k: v[0] for k, v in space.items()}

    if a.start:
        fit.update(json.load(open(a.start)))

    free = a.free.split(",") if not a.space else list(space)
    lab = Lab(a.out, a.kind, a.runner, {"BIN": a.bin} if a.bin else {})
    log = open(os.path.join(a.out, "fit_log.txt"), "a")
    best = [1e9, None]

    def evaluate(x):
        p = dict(fit)
        p.update(dict(zip(free, (float(v) for v in x))))
        err, parts = score(lab.shoot(p, cams), truth, regions, size)

        if err < best[0]:
            best[0] = err
            best[1] = p
            log.write(json.dumps({"err": err, "parts": parts, "fit": p}) + "\n")
            log.flush()
            json.dump(p, open(os.path.join(a.out, "fit_best.json"), "w"), indent=1)
            print(f"{err:.4f}", {k: round(v, 4) for k, v in parts.items()}, flush=True)

        return err

    try:
        if a.eval:
            evaluate([fit[k] for k in free])
        else:
            nelder_mead(evaluate, [fit[k] for k in free], [space[k][1] for k in free], a.iters, np.array([space[k][2] for k in free]), np.array([space[k][3] for k in free]))
            lab.shoot(best[1], cams, tag="best")
    finally:
        lab.close()

    print("@@FIT", best[0], json.dumps(best[1]))


if __name__ == "__main__":
    main()
