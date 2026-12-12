import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import studioenv
import truth

FREE = ["zenith", "horizon", "gexp", "below", "nadir", "warm", "key", "key_az", "key_el", "key_size", "top", "top_size"]
STEP = {"zenith": 0.3, "horizon": 0.3, "gexp": 0.5, "below": 0.15, "nadir": 0.1, "warm": 0.03, "key": 1.5, "key_az": 40.0, "key_el": 15.0, "key_size": 10.0, "top": 1.0, "top_size": 10.0, "floor": 0.2}
LIMIT = {"zenith": (0, 8), "horizon": (0, 8), "gexp": (0.1, 6), "below": (0, 3), "nadir": (0, 3), "warm": (-0.2, 0.3), "key": (0, 40), "key_az": (-360, 720), "key_el": (-10, 90), "key_size": (4, 80), "top": (0, 30), "top_size": (5, 80), "floor": (0, 0.9)}


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def read_png(path):
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)

    return px.reshape(h, w, 4)[::-1]


def region_means(img, regions, scale):
    out = {}

    for name, rects in regions.items():
        acc = []

        for x0, y0, x1, y1 in rects:
            patch = img[int(y0 * scale):int(y1 * scale), int(x0 * scale):int(x1 * scale)]
            rgb = srgb_to_linear(patch[..., :3].reshape(-1, 3))

            if patch.shape[-1] == 4:
                rgb = rgb[patch[..., 3].reshape(-1) > 0.9]

            acc.append(rgb)

        a = np.concatenate(acc)
        out[name] = a.mean(0) if len(a) else np.zeros(3)

    return out


def grid(img, alpha, cell):
    h, w = img.shape[0] // cell * cell, img.shape[1] // cell * cell
    rgb = srgb_to_linear(img[:h, :w, :3]).reshape(h // cell, cell, w // cell, cell, 3).mean(axis=(1, 3))
    a = alpha[:h, :w].reshape(h // cell, cell, w // cell, cell).mean(axis=(1, 3))

    return rgb, a


def nelder_mead(f, x0, step, iters):
    n = len(x0)
    pts = [np.array(x0, float)]

    for i in range(n):
        p = np.array(x0, float)
        p[i] += step[i]
        pts.append(p)

    vals = [f(p) for p in pts]

    for _ in range(iters):
        order = np.argsort(vals)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        c = np.mean(pts[:-1], 0)
        xr = c + (c - pts[-1])
        fr = f(xr)

        if fr < vals[0]:
            xe = c + 2 * (c - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c) if fr >= vals[-1] else c + 0.5 * (xr - c)
            fc = f(xc)

            if fc < min(fr, vals[-1]):
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    vals[i] = f(pts[i])

    i = int(np.argmin(vals))

    return pts[i], vals[i]


def main():
    a = truth.args()
    truth.reset()
    truth.load_car(a.get("car", "trevita"), a.get("model", "game"), a.get("src"))
    regions = json.load(open(a["regions"]))
    ref = read_png(a["ref"])
    ref_mask = read_png(a["mask"])[..., 0] if "mask" in a else np.ones(ref.shape[:2])
    target = region_means(ref, regions, 1.0)
    weight = {k: 1.0 for k in regions}
    weight.update(json.loads(a.get("weights", "{}")))
    cam = json.load(open(a["cams"]))[a.get("view", "rear")]
    w, h = int(a.get("w", "400")), int(a.get("h", "280"))
    scale = w / ref.shape[1]
    truth.setup_camera(cam["eye"], cam["target"], cam["fovy"], w, h)
    truth.setup_render(int(a.get("samples", "16")))
    params = dict(studioenv.DEFAULT)
    params["floor"] = 0.0
    cell = int(a.get("cell", "16"))
    small = ref[::int(round(1 / scale)), ::int(round(1 / scale))] if scale < 1 else ref
    ref_grid, ref_alpha = grid(small, ref_mask[::int(round(1 / scale)), ::int(round(1 / scale))] if scale < 1 else ref_mask, cell)
    grid_w = float(a.get("grid", "1.0"))

    if "env" in a:
        params.update(json.load(open(a["env"])))

    free = a.get("free", ",".join(FREE)).split(",")
    tmp = os.path.join(a.get("out", "/tmp"), "calib_tmp.png")
    log = open(os.path.join(a.get("out", "/tmp"), "calib_log.txt"), "a")
    best = [1e9]

    def evaluate(x):
        p = dict(params)

        for k, v in zip(free, x):
            lo, hi = LIMIT[k]
            p[k] = float(np.clip(v, lo, hi))

        truth.setup_world(p, 256)
        truth.render(tmp)
        shot = read_png(tmp)
        got = region_means(shot, regions, scale)
        got_grid, got_alpha = grid(shot, shot[..., 3], cell)
        both = (got_alpha > 0.95) & (ref_alpha > 0.95)
        err = grid_w * float(np.mean(np.abs(np.log(got_grid[both] + 0.02) - np.log(ref_grid[both] + 0.02)))) * len(regions)

        for k in regions:
            err += weight[k] * float(np.sum((np.log(got[k] + 0.01) - np.log(target[k] + 0.01)) ** 2))

        if err < best[0]:
            best[0] = err
            log.write(json.dumps({"err": err, "params": p, "got": {k: v.tolist() for k, v in got.items()}}) + "\n")
            log.flush()
            json.dump(p, open(os.path.join(a.get("out", "/tmp"), "env_best.json"), "w"), indent=1)

        return err

    x0 = [params[k] for k in free]
    step = [STEP[k] for k in free]
    x, err = nelder_mead(evaluate, x0, step, int(a.get("iters", "150")))
    print("@@CALIB", err, json.dumps({"target": {k: v.tolist() for k, v in target.items()}}))


if __name__ == "__main__":
    main()
