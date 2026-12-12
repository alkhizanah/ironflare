import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import grid

Image.MAX_IMAGE_PIXELS = None


def box_mask(boxes, x, z, grow=0.0):
    inside = np.zeros(x.shape, bool)

    for b in boxes:
        a = math.radians(b["yaw"])
        dx = x - b["x"]
        dz = z - b["z"]
        lx = dx * math.cos(a) + dz * math.sin(a)
        lz = -dx * math.sin(a) + dz * math.cos(a)
        inside |= (np.abs(lx) <= b["hx"] + grow) & (np.abs(lz) <= b["hz"] + grow)

    return inside


def fill_shift(img, mask):
    out = img.copy()
    ys, xs = np.nonzero(mask)

    if len(ys) == 0:
        return out

    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    h, w = y1 - y0, x1 - x0
    pad = 12
    ring = np.zeros_like(mask)
    ring[max(0, y0 - pad):y1 + pad, max(0, x0 - pad):x1 + pad] = True
    ring &= ~mask
    best = None

    for ang in np.linspace(0, 2 * np.pi, 24, endpoint=False):
        for dist in (1.15, 1.5, 2.0):
            sy = int(round(np.sin(ang) * h * dist))
            sx = int(round(np.cos(ang) * w * dist))
            ry, rx = np.nonzero(ring)
            ty, tx = ry + sy, rx + sx
            my, mx = ys + sy, xs + sx

            if min(ty.min(), my.min()) < 0 or max(ty.max(), my.max()) >= img.shape[0] or min(tx.min(), mx.min()) < 0 or max(tx.max(), mx.max()) >= img.shape[1]:
                continue

            if mask[my, mx].any() or img[my, mx, 3].min() < 200:
                continue

            cost = np.abs(img[ty, tx, :3].astype(int) - img[ry, rx, :3].astype(int)).mean()

            if best is None or cost < best[0]:
                best = (cost, sy, sx)

    if best is None:
        return out

    _, sy, sx = best
    out[ys, xs] = img[ys + sy, xs + sx]
    ry, rx = np.nonzero(ring)
    diff = img[ry, rx, :3].astype(np.float32) - img[ry + sy, rx + sx, :3].astype(np.float32)
    known = np.zeros(mask.shape, bool)
    vals = np.zeros(mask.shape + (3,), np.float32)
    sub = (slice(max(0, y0 - pad), y1 + pad), slice(max(0, x0 - pad), x1 + pad))
    known[ry, rx] = True
    vals[ry, rx] = diff

    for ch in range(3):
        corr = grid.fill(vals[sub][..., ch], known[sub], 40)
        m = mask[sub]
        o = out[sub][..., ch].astype(np.float32)
        o[m] += corr[m]
        block = out[sub]
        block[..., ch] = np.clip(o, 0, 255).astype(np.uint8)
        out[sub] = block

    return out


def main():
    work = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text())
    boxes = cfg["boxes"]
    near_cfg = Path(sys.argv[2]).parent / "near.json"
    near_reach = json.loads(near_cfg.read_text()).get("corridor", 22.0) - 2.5 if near_cfg.exists() else 0.0
    data = np.load(work / "scan.npz")
    meta = json.loads((work / "scan.json").read_text())
    dm = json.loads((work / "dsm.json").read_text())
    dtm = np.load(work / "dtm.npy")
    f = np.load(work / "field.npz")
    axis = f["axis"]
    half = float(-axis[0])
    step = float(axis[1] - axis[0])
    om = json.loads((work / "ortho" / "tiles.json").read_text())
    ortho = np.load(work / "ortho.npy", mmap_mode="r")
    opx = om["px"]

    def fsample(arr, x, z):
        return grid.sample(arr, -half - step * 0.5, -half - step * 0.5, step, x, z)

    clean = {}
    byname = {b["name"]: b for b in boxes}

    for b in boxes:
        a = math.radians(b["yaw"])
        r = math.hypot(b["hx"], b["hz"]) + 2
        c0 = int((b["x"] - r - om["x0"]) / opx) - 40
        r0 = int((b["z"] - r - om["z0"]) / opx) - 40
        c1 = int((b["x"] + r - om["x0"]) / opx) + 40
        r1 = int((b["z"] + r - om["z0"]) / opx) + 40
        win = np.array(ortho[max(0, r0 - 400):r1 + 400, max(0, c0 - 400):c1 + 400])
        oy = max(0, r0 - 400)
        ox = max(0, c0 - 400)
        gx = om["x0"] + (np.arange(win.shape[1]) + ox + 0.5) * opx
        gz = om["z0"] + (np.arange(win.shape[0]) + oy + 0.5) * opx
        X, Z = np.meshgrid(gx, gz)
        m = box_mask([b], X, Z, 0.6)
        clean[b["name"]] = (fill_shift(win, m), ox, oy)

    inside = np.load(work / "inside.npy")
    trim = int(cfg.get("trim", 4.0) / dm["cell"])
    trimmed = grid.minfilt(inside.astype(np.float32), trim) > 0.5
    textures = [np.array(Image.open(p).convert("RGB")) for p in meta["textures"]]
    out = {}
    stats = {"flattened": 0, "removed": 0, "repainted": 0, "near": 0}
    near_path = work / "near_mask.npz"
    near = np.load(near_path) if near_path.exists() else None

    def nsample(name, x, z):
        mask = near[name]
        i = np.clip(np.round((x + half) / step).astype(np.int64), 0, mask.shape[1] - 1)
        j = np.clip(np.round((z + half) / step).astype(np.int64), 0, mask.shape[0] - 1)

        return mask[j, i]

    for p in range(meta["parts"]):
        pos = data[f"pos{p}"].copy()
        uv = data[f"uv{p}"]
        idx = data[f"idx{p}"].astype(np.int64)
        mat = int(data[f"mat{p}"][0])
        x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
        base = grid.sample(dtm, dm["x0"], dm["z0"], dm["cell"], x, z)
        F = fsample(f["field"], x, z)
        edge = fsample(f["signed"], x, z)
        w = np.clip(1 - (edge - 1.0) / cfg.get("blend", 6.0), 0, 1)
        w = w * w * (3 - 2 * w)
        above = y - base
        inbox = box_mask(boxes, x, z)
        new_y = y + w * (F - base)
        ground = above < cfg.get("ground_tol", 0.35)
        sink = cfg.get("sink", 0.04)
        new_y = np.where((edge < 0.5) & ground, F - sink, new_y)
        new_y = np.where(inbox, base + w * (F - base), new_y)
        stats["flattened"] += int(inbox.sum())
        band = fsample(f["band"], x, z)
        runoff = (edge > 0) & (edge < band - 0.2) & ((new_y - F > cfg.get("runoff_junk", 0.12)) | ground) & ~inbox
        new_y = np.where(runoff, F - sink, new_y)
        stats["runoff"] = stats.get("runoff", 0) + int(runoff.sum())
        junk = (edge < -0.3) & (above > cfg.get("road_junk", 0.35)) & ~inbox
        new_y = np.where(junk, F - sink, new_y)
        tri_junk = np.zeros(len(idx), bool)

        if near is not None:
            core = nsample("core", x, z)
            ring = nsample("ring", x, z)
            canopy = nsample("flat", x, z) & ~core & (y - base > 1.6) & (y - base < 24)
            new_y = np.where(canopy, base + (y - base) * 0.05, new_y)
            new_y = np.where(ring & ~core, np.minimum(new_y, F - 0.15), new_y)
            tall = y - base > 0.4
            new_y = np.where(core, np.minimum(new_y, F - np.where(tall, 0.9, 0.4)), new_y)
            inner = nsample("core", x, z) & (edge < near_reach)
            tri_junk = inner[idx].all(1)
            stats["near"] += int(tri_junk.sum())
        stats["removed"] += int(junk.sum())
        pos[:, 1] = new_y
        tri = pos[idx]
        cen = tri.mean(1)
        ci = np.clip(((cen[:, 0] - dm["x0"]) / dm["cell"]).astype(int), 0, trimmed.shape[1] - 1)
        ri = np.clip(((cen[:, 2] - dm["z0"]) / dm["cell"]).astype(int), 0, trimmed.shape[0] - 1)
        e = np.linalg.norm(tri[:, [1, 2, 0]] - tri, axis=2)
        cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        area = np.linalg.norm(cross, axis=1) * 0.5
        steep = np.abs(cross[:, 1]) < 0.6 * np.linalg.norm(cross, axis=1)
        sliver = steep & (e.max(1) > cfg.get("shard_edge", 4.0)) & (e.max(1) ** 2 > cfg.get("shard_aspect", 10.0) * 2 * np.maximum(area, 1e-6))
        outside = ~trimmed[ri, ci]
        stats["trimmed"] = stats.get("trimmed", 0) + int((outside | sliver).sum())
        keep = ~tri_junk & ~outside & ~sliver
        tri_box = inbox[idx].any(1) & keep
        tex = textures[mat]
        H, W = tex.shape[:2]

        for t in np.nonzero(tri_box)[0]:
            tv = idx[t]
            puv = uv[tv] * np.array([W, H])
            wp = pos[tv]
            lo = np.floor(puv.min(0)).astype(int) - 1
            hi = np.ceil(puv.max(0)).astype(int) + 2
            lo = np.maximum(lo, 0)
            hi = np.minimum(hi, [W, H])

            if (hi - lo).min() <= 0 or (hi - lo).max() > 400:
                continue

            px_, py_ = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
            a, bb, c = puv
            den = (bb[1] - c[1]) * (a[0] - c[0]) + (c[0] - bb[0]) * (a[1] - c[1])

            if abs(den) < 1e-9:
                continue

            l1 = ((bb[1] - c[1]) * (px_ - c[0]) + (c[0] - bb[0]) * (py_ - c[1])) / den
            l2 = ((c[1] - a[1]) * (px_ - c[0]) + (a[0] - c[0]) * (py_ - c[1])) / den
            l3 = 1 - l1 - l2
            pad = 1.5 / max(1.0, np.abs(den) ** 0.5)
            sel = (l1 > -pad) & (l2 > -pad) & (l3 > -pad)

            if not sel.any():
                continue

            wx = l1 * wp[0, 0] + l2 * wp[1, 0] + l3 * wp[2, 0]
            wz = l1 * wp[0, 2] + l2 * wp[1, 2] + l3 * wp[2, 2]
            col = np.zeros(px_.shape + (3,), np.uint8)
            done = np.zeros(px_.shape, bool)

            owners = [n for n in clean if box_mask([byname[n]], np.array([wx.mean()]), np.array([wz.mean()]), 1.0)[0]] or list(clean)

            for name in owners:
                img, ox, oy = clean[name]
                ci = ((wx - om["x0"]) / opx).astype(int) - ox
                ri = ((wz - om["z0"]) / opx).astype(int) - oy
                ok = sel & ~done & (ci >= 0) & (ri >= 0) & (ci < img.shape[1]) & (ri < img.shape[0])

                if ok.any():
                    col[ok] = img[ri[ok], ci[ok], :3]
                    done |= ok

            region = tex[lo[1]:hi[1], lo[0]:hi[0]]
            region[done] = col[done]
            stats["repainted"] += 1

        mask = np.clip((0.5 - edge) / 0.5, 0, 1) * (np.abs(new_y + sink - F) < 0.25)
        if near is not None:
            mask = np.where(nsample("ring", x, z), 0.0, mask)

        out[f"road{p}"] = mask.astype(np.float32)
        out[f"pos{p}"] = pos.astype(np.float32)
        out[f"uv{p}"] = uv
        out[f"idx{p}"] = idx[keep].astype(np.uint32)
        out[f"mat{p}"] = np.array([mat])

    tex_dir = work / "clean_tex"
    tex_dir.mkdir(exist_ok=True)
    paths = []

    for i, t in enumerate(textures):
        p = tex_dir / f"m{i}.jpg"
        Image.fromarray(t).save(p, quality=93)
        paths.append(str(p.resolve()))

    np.savez(work / "clean.npz", **out)
    (work / "clean.json").write_text(json.dumps({"parts": meta["parts"], "textures": paths, "centre": meta["centre"], "scale": meta["scale"]}))
    print(stats)


if __name__ == "__main__":
    main()
