import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import grid
from backdrop import noise, smooth
from pack import planes, unplanes, unzig, zigzag, delta


def rise_field(work, cfg):
    bd = cfg.get("backdrop", {})
    extent = bd.get("extent", 650.0)
    step = bd.get("step", 5.0)
    dm = json.loads((work / "dsm.json").read_text())
    inside = np.load(work / "inside.npy")
    k = 8
    coarse = inside[: inside.shape[0] // k * k, : inside.shape[1] // k * k].reshape(inside.shape[0] // k, k, inside.shape[1] // k, k).mean((1, 3))
    ccell = dm["cell"] * k
    cin = coarse > 0.5
    edge = cin & ~(grid.minfilt(cin.astype(np.float32), 1) > 0.5)
    ey, ex = np.nonzero(edge)
    bx = dm["x0"] + (ex + 0.5) * ccell
    bz = dm["z0"] + (ey + 0.5) * ccell
    count = int(2 * extent / step) + 1
    ax = -extent + np.arange(count) * step
    X, Z = np.meshgrid(ax, ax)
    qx = X.ravel()
    qz = Z.ravel()
    dist = np.full(len(qx), 1e9)

    for s in range(0, len(qx), 4096):
        dist[s : s + 4096] = np.hypot(qx[s : s + 4096, None] - bx[None], qz[s : s + 4096, None] - bz[None]).min(1)

    ci = np.clip(((qx - dm["x0"]) / ccell).astype(int), 0, cin.shape[1] - 1)
    ri = np.clip(((qz - dm["z0"]) / ccell).astype(int), 0, cin.shape[0] - 1)
    inbox = (qx > dm["x0"]) & (qx < dm["x0"] + cin.shape[1] * ccell) & (qz > dm["z0"]) & (qz < dm["z0"] + cin.shape[0] * ccell)
    out_d = np.where(inbox & cin[ri, ci], 0.0, dist)
    n1 = noise(qx, qz, 90, 1)
    n2 = noise(qx, qz, 23, 2)
    n3 = noise(qx, qz, 15, 3)
    wall = bd.get("wall", 12.0) * smooth(1.0, 8.0, out_d) * (0.75 + 0.5 * n2) + 2.0 * n3 * smooth(2, 12, out_d)
    hills = bd.get("hills", 45.0) * smooth(40, 520, out_d) * (0.45 + 0.9 * n1)
    rise = (wall + hills).reshape(count, count).astype(np.float32)
    soft = grid.gauss(rise, 3)
    sz, sx = np.gradient(soft, step)
    slope = np.hypot(sx, sz)
    fade = np.clip(slope / 0.08, 0, 1) / np.maximum(slope, 1e-6)

    return -extent, step, rise, sx * fade, sz * fade, bd.get("tile", 34.0)


def main():
    work = Path(sys.argv[1])
    cfg = json.loads(Path(sys.argv[2]).read_text())
    src = Path(sys.argv[3])
    dst = Path(sys.argv[4])
    canopy = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    x0, step, rise, ux, uz, tile = rise_field(work, cfg)
    b = bytearray(src.read_bytes())
    version, tex_count, chunk_count = struct.unpack_from("<III", b, 4)
    at = 16
    patched = 0

    for _ in range(chunk_count):
        levels, groups = struct.unpack_from("<II", b, at + 16)
        at += 24 + 4 * levels

        for _ in range(groups):
            vc, tex = struct.unpack_from("<II", b, at)
            f = np.array(struct.unpack_from("<10f", b, at + 8), np.float64)
            head = at
            at += 48
            q, at = unplanes(b, at, vc, "<u2", 3)
            at += vc * 2
            uv_at = at
            at += vc * 4 + vc

            if tex == canopy:
                q = np.cumsum(unzig(q, 16), axis=0) & 0xFFFF
                pos = f[:3] + q * f[3:6]
                r = grid.sample(rise, x0 - step * 0.5, x0 - step * 0.5, step, pos[:, 0], pos[:, 2])
                gx = grid.sample(ux, x0 - step * 0.5, x0 - step * 0.5, step, pos[:, 0], pos[:, 2])
                gz = grid.sample(uz, x0 - step * 0.5, x0 - step * 0.5, step, pos[:, 0], pos[:, 2])
                uv = np.stack([(pos[:, 0] + gx * r) / tile, (pos[:, 2] + gz * r) / tile], 1)
                ulo = uv.min(0)
                uspan = np.maximum(uv.max(0) - ulo, 1e-6)
                uq = np.round((uv - ulo) / uspan * 65535).astype(np.int64)
                struct.pack_into("<4f", b, head + 8 + 24, *ulo, *(uspan / 65535))
                b[uv_at : uv_at + vc * 4] = planes(zigzag(delta(uq), 16).astype("<u2"))
                patched += vc

            for level in range(levels):
                (parts,) = struct.unpack_from("<I", b, at)
                at += 4

                for _ in range(parts):
                    (ic,) = struct.unpack_from("<I", b, at)
                    at += 4 + ic * 4

    assert at == len(b)
    dst.write_bytes(bytes(b))
    print("backdrop uv vertices", patched)


if __name__ == "__main__":
    main()
