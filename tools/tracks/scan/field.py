import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import grid
from route import normals, smooth_loop


def gauss_loop(v, sigma):
    r = int(sigma * 3)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.concatenate([v[-r:], v, v[:r]])

    if v.ndim == 1:
        return np.convolve(pad, k, mode="valid")

    return np.stack([np.convolve(pad[:, j], k, mode="valid") for j in range(v.shape[1])], 1)


def nearest(points, qx, qz, chunk=2048):
    a = points
    b = np.roll(points, -1, 0)
    ab = b - a
    ll = (ab ** 2).sum(1)
    _, nrm = normals(points)
    seg_n = np.stack([ab[:, 1], -ab[:, 0]], 1) / np.sqrt(ll)[:, None]
    n = len(qx)
    best_d = np.full(n, 1e9)
    best_i = np.zeros(n, np.int64)
    best_t = np.zeros(n)
    best_off = np.zeros(n)

    for s in range(0, n, chunk):
        q = np.stack([qx[s:s + chunk], qz[s:s + chunk]], 1)
        d = q[:, None, :] - a[None]
        t = np.clip((d * ab[None]).sum(2) / ll[None], 0, 1)
        p = a[None] + ab[None] * t[..., None]
        dist = np.linalg.norm(q[:, None, :] - p, axis=2)
        i = dist.argmin(1)
        r = np.arange(len(i))
        best_d[s:s + chunk] = dist[r, i]
        best_i[s:s + chunk] = i
        best_t[s:s + chunk] = t[r, i]
        side = np.sign(((q - p[r, i]) * seg_n[i]).sum(1))
        best_off[s:s + chunk] = dist[r, i] * np.where(side == 0, 1, side)

    return best_i, best_t, best_off


def main():
    work = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text())
    half = cfg["half"]
    step = cfg.get("facet", 1.0)
    dm = json.loads((work / "dsm.json").read_text())
    dtm = np.load(work / "dtm.npy")
    dsm = np.load(work / "dsm.npy")
    objects = np.load(work / "objects.npy")
    inside = np.load(work / "inside.npy")
    route = json.loads((work / "route.json").read_text())
    pts = np.array(route["points"])
    halfs = np.array(route["halfs"])
    n = len(pts)
    tan, nrm = normals(pts)
    cell = dm["cell"]
    dtm_s = grid.gauss(dtm, 1.0 / cell)
    offs = np.linspace(-1, 1, 15)
    hs = np.zeros(n)
    slope = np.zeros(n)

    for i in range(n):
        o = np.concatenate([-offs[offs < 0] * -(halfs[i, 0] + 1), offs[offs >= 0] * (halfs[i, 1] + 1)])
        x = pts[i, 0] + nrm[i, 0] * o
        z = pts[i, 1] + nrm[i, 1] * o
        h = grid.sample(dtm, dm["x0"], dm["z0"], cell, x, z)
        A = np.stack([np.ones_like(o), o], 1)
        coef = np.linalg.lstsq(A, h, rcond=None)[0]
        hs[i], slope[i] = coef

    hs = gauss_loop(hs, cfg.get("height_sigma", 7.0))
    slope = np.clip(gauss_loop(slope, cfg.get("slope_sigma", 9.0)), -0.06, 0.06)
    count = int(round(2 * half / step)) + 1
    axis = -half + np.arange(count) * step
    gx, gz = np.meshgrid(axis, axis)
    qx = gx.ravel()
    qz = gz.ravel()
    seg, tt, off = nearest(pts, qx, qz)
    nxt = (seg + 1) % n
    h_road = hs[seg] * (1 - tt) + hs[nxt] * tt
    s_road = slope[seg] * (1 - tt) + slope[nxt] * tt
    half_side = np.where(off < 0, halfs[seg, 0] * (1 - tt) + halfs[nxt, 0] * tt, halfs[seg, 1] * (1 - tt) + halfs[nxt, 1] * tt)
    edge = np.abs(off) - half_side
    ground = grid.sample(dtm_s, dm["x0"], dm["z0"], cell, qx, qz)
    blend_out = cfg.get("blend", 6.0)
    w = np.clip(1 - (edge - 1.0) / blend_out, 0, 1)
    w = w * w * (3 - 2 * w)
    road = h_road + s_road * off
    field = (w * road + (1 - w) * ground).reshape(count, count).astype(np.float32)
    signed = edge.reshape(count, count).astype(np.float32)
    seg_grid = seg.reshape(count, count)
    lim = np.zeros((n, 2))
    real = np.zeros((n, 2), bool)
    rise = dsm - dtm

    for side, sign in ((0, -1), (1, 1)):
        for i in range(n):
            d = np.arange(0.3, cfg.get("barrier_search", 12.0), 0.25)
            o = sign * (halfs[i, side] + d)
            x = pts[i, 0] + nrm[i, 0] * o
            z = pts[i, 1] + nrm[i, 1] * o
            ci = np.clip(((x - dm["x0"]) / cell).astype(int), 0, objects.shape[1] - 1)
            ri = np.clip(((z - dm["z0"]) / cell).astype(int), 0, objects.shape[0] - 1)
            r = rise[ri, ci]
            hit = (r > cfg.get("barrier_rise", 0.4)) & (r < 3.0)
            out = ~inside[ri, ci]
            bank = (dtm[ri, ci] - dtm[ri[0], ci[0]]) > cfg.get("bank_rise", 0.7)

            if bank.any() and (not hit.any() or np.argmax(bank) < np.argmax(hit)):
                lim[i, side] = halfs[i, side] + max(0.6, d[np.argmax(bank)] - 0.6)
            elif hit.any():
                k = np.argmax(hit)
                lim[i, side] = halfs[i, side] + d[k] - 0.2
                real[i, side] = True
            elif out.any():
                lim[i, side] = halfs[i, side] + max(0.5, d[np.argmax(out)] - 2.0)
            else:
                lim[i, side] = halfs[i, side] + cfg.get("runoff", 3.5)

    for side in (0, 1):
        r = real[:, side].astype(float)
        fill_gap = smooth_loop(r, 4) > 0.3
        real[:, side] = fill_gap
        lim[:, side] = np.minimum(lim[:, side], halfs[:, side] + cfg.get("runoff_max", 10.0))
        lim[:, side] = gauss_loop(np.minimum.reduce([np.roll(lim[:, side], k) for k in range(-3, 4)]), 2.0)

    lim_side = np.where(off < 0, lim[seg, 0] * (1 - tt) + lim[nxt, 0] * tt, lim[seg, 1] * (1 - tt) + lim[nxt, 1] * tt)
    band = (lim_side - half_side).reshape(count, count).astype(np.float32)
    np.savez(work / "field.npz", field=field, signed=signed, band=band, seg=seg_grid, axis=axis, hs=hs, slope=slope, lim=lim, real=real)
    print("field", field.min(), field.max(), "road h", hs.min(), hs.max(), "slope max", np.abs(slope).max(), "real barrier share", real.mean(0), "limits", lim.mean(0))


if __name__ == "__main__":
    main()
