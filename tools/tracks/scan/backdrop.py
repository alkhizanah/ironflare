import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import grid


def noise(x, z, scale, seed):
    rng = np.random.default_rng(seed)
    n = 64
    table = rng.random((n, n)).astype(np.float32)
    gx = x / scale
    gz = z / scale
    i = np.floor(gx).astype(int)
    j = np.floor(gz).astype(int)
    fx = gx - i
    fz = gz - j
    fx = fx * fx * (3 - 2 * fx)
    fz = fz * fz * (3 - 2 * fz)
    a = table[j % n, i % n]
    b = table[j % n, (i + 1) % n]
    c = table[(j + 1) % n, i % n]
    d = table[(j + 1) % n, (i + 1) % n]
    return (a * (1 - fx) + b * fx) * (1 - fz) + (c * (1 - fx) + d * fx) * fz


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    work = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text())
    tile_path = Path(sys.argv[3]).resolve()
    bd = cfg.get("backdrop", {})
    extent = bd.get("extent", 650.0)
    step = bd.get("step", 5.0)
    tile_m = bd.get("tile", 34.0)
    dm = json.loads((work / "dsm.json").read_text())
    inside = np.load(work / "inside.npy")
    f = np.load(work / "field.npz")
    axis = f["axis"]
    half = float(-axis[0])
    fstep = float(axis[1] - axis[0])
    k = 8
    coarse = inside[: inside.shape[0] // k * k, : inside.shape[1] // k * k].reshape(inside.shape[0] // k, k, inside.shape[1] // k, k).mean((1, 3))
    ccell = dm["cell"] * k
    cin = coarse > 0.5
    edge = cin & ~(grid.minfilt(cin.astype(np.float32), 1) > 0.5)
    ey, ex = np.nonzero(edge)
    bx = dm["x0"] + (ex + 0.5) * ccell
    bz = dm["z0"] + (ey + 0.5) * ccell
    eroded = grid.minfilt(cin.astype(np.float32), 2) > 0.5
    count = int(2 * extent / step) + 1
    ax = -extent + np.arange(count) * step
    X, Z = np.meshgrid(ax, ax)
    qx = X.ravel()
    qz = Z.ravel()
    dist = np.full(len(qx), 1e9)

    for s in range(0, len(qx), 4096):
        d = np.hypot(qx[s:s + 4096, None] - bx[None], qz[s:s + 4096, None] - bz[None])
        dist[s:s + 4096] = d.min(1)

    ci = np.clip(((qx - dm["x0"]) / ccell).astype(int), 0, cin.shape[1] - 1)
    ri = np.clip(((qz - dm["z0"]) / ccell).astype(int), 0, cin.shape[0] - 1)
    inbox = (qx > dm["x0"]) & (qx < dm["x0"] + cin.shape[1] * ccell) & (qz > dm["z0"]) & (qz < dm["z0"] + cin.shape[0] * ccell)
    is_in = inbox & cin[ri, ci]
    deep = inbox & eroded[ri, ci]
    out_d = np.where(is_in, 0.0, dist)
    cx = np.clip(qx, -half + 1, half - 1)
    cz = np.clip(qz, -half + 1, half - 1)
    base = grid.sample(f["field"], -half - fstep * 0.5, -half - fstep * 0.5, fstep, cx, cz)
    n1 = noise(qx, qz, 90, 1)
    n2 = noise(qx, qz, 23, 2)
    n3 = noise(qx, qz, 15, 3)
    wall = bd.get("wall", 12.0) * smooth(1.0, 8.0, out_d) * (0.75 + 0.5 * n2) + 2.0 * n3 * smooth(2, 12, out_d)
    hills = bd.get("hills", 45.0) * smooth(40, 520, out_d) * (0.45 + 0.9 * n1)
    h = base - 0.6 + wall + hills
    h = np.where(is_in, base - 0.6, h)
    H = h.reshape(count, count)
    gz_, gx_ = np.gradient(H, step)
    nrm = np.stack([-gx_, np.ones_like(H), -gz_], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    pos = np.stack([qx, h, qz], 1).astype(np.float32)
    rise = (wall + hills)
    soft = grid.gauss(rise.reshape(count, count).astype(np.float32), 3)
    sz, sx = np.gradient(soft, step)
    slope = np.hypot(sx, sz)
    fade = np.clip(slope / 0.08, 0, 1) / np.maximum(slope, 1e-6)
    ux = (sx * fade).ravel()
    uz = (sz * fade).ravel()
    uv = np.stack([(qx + ux * rise) / tile_m, (qz + uz * rise) / tile_m], 1).astype(np.float32)
    deepg = deep.reshape(count, count)
    tris = []
    ii, jj = np.meshgrid(np.arange(count - 1), np.arange(count - 1))
    ii = ii.ravel()
    jj = jj.ravel()
    keep = ~(deepg[jj, ii] & deepg[jj, ii + 1] & deepg[jj + 1, ii] & deepg[jj + 1, ii + 1])
    ii = ii[keep]
    jj = jj[keep]
    v00 = jj * count + ii
    v10 = v00 + 1
    v01 = v00 + count
    v11 = v01 + 1
    idx = np.concatenate([np.stack([v00, v11, v10], 1), np.stack([v00, v01, v11], 1)])
    used = np.unique(idx)
    remap = np.full(len(pos), -1)
    remap[used] = np.arange(len(used))
    idx = remap[idx]
    data = dict(np.load(work / "clean.npz"))
    meta = json.loads((work / "clean.json").read_text())
    parts = meta["parts"]
    textures = meta["textures"]

    if bd.get("texture_index") is not None:
        tex_i = bd["texture_index"]
    elif str(tile_path) in textures:
        tex_i = textures.index(str(tile_path))
    else:
        textures.append(str(tile_path))
        tex_i = len(textures) - 1

    existing = [i for i in range(parts) if int(data[f"mat{i}"][0]) == tex_i]

    for i in existing:
        for key in ("pos", "uv", "idx", "mat", "nrm", "road"):
            data.pop(f"{key}{i}", None)

    remaining = [i for i in range(parts) if i not in existing]
    out = {}

    for n, i in enumerate(remaining):
        for key in ("pos", "uv", "idx", "mat", "nrm", "road"):
            if f"{key}{i}" in data:
                out[f"{key}{n}"] = data[f"{key}{i}"]

    p = len(remaining)
    out[f"pos{p}"] = pos[used]
    out[f"uv{p}"] = uv[used]
    out[f"nrm{p}"] = nrm.reshape(-1, 3)[used].astype(np.float32)
    out[f"idx{p}"] = idx.astype(np.uint32)
    out[f"mat{p}"] = np.array([tex_i])
    np.savez(work / "clean.npz", **out)
    meta["parts"] = p + 1
    meta["textures"] = textures
    meta["repeat"] = [i == tex_i for i in range(len(textures))]
    (work / "clean.json").write_text(json.dumps(meta))
    print("backdrop verts", len(used), "tris", len(idx), "texture", tex_i)


if __name__ == "__main__":
    main()
