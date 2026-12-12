import json
import struct
import sys
from pathlib import Path

import numpy as np
import os

MARGIN = float(os.environ.get("MARGIN", "-0.8"))

sys.path.insert(0, str(Path(__file__).parent))
from route import normals


def read_track(path):
    b = Path(path).read_bytes()
    assert b[:4] == b"DFTK"
    version, tex_count, chunk_count = struct.unpack_from("<III", b, 4)

    if version == 4:
        import pack

        return pack.read_track_packed(path)

    at = 16
    lods = {}

    for _ in range(chunk_count):
        cx, cy, cz, r, nl = struct.unpack_from("<ffffI", b, at)
        at += 20

        for level in range(nl):
            if version >= 3:
                parts, err = struct.unpack_from("<If", b, at)
                at += 8
            else:
                (parts,) = struct.unpack_from("<I", b, at)
                at += 4

            for _ in range(parts):
                tex, vc, ic = struct.unpack_from("<III", b, at)
                at += 12
                pos = np.frombuffer(b, "<f4", vc * 3, at).reshape(-1, 3)
                at += vc * 12 + vc * 12 + vc * 8
                if version >= 2:
                    at += vc
                idx = np.frombuffer(b, "<u2", ic, at).astype(np.int64).reshape(-1, 3)
                at += ic * 2
                if ic % 2 and False:
                    pass
                lods.setdefault(level, []).append(pos[idx])

    return {k: np.concatenate(v) for k, v in lods.items()}


def field_height(f, x, z):
    axis = f["axis"]
    half = -axis[0]
    step = axis[1] - axis[0]
    H = f["field"]
    gx = np.clip((x + half) / step, 0, len(axis) - 1.001)
    gz = np.clip((z + half) / step, 0, len(axis) - 1.001)
    i = np.floor(gx).astype(int)
    j = np.floor(gz).astype(int)
    fx = gx - i
    fz = gz - j
    h00 = H[j, i]
    h11 = H[j + 1, i + 1]
    h01 = H[j + 1, i]
    h10 = H[j, i + 1]
    return np.where(fz > fx, h00 + (h11 - h01) * fx + (h01 - h00) * fz, h00 + (h10 - h00) * fx + (h11 - h10) * fz)


def raster(tris, x0, z0, cell, nx, nz):
    top = np.full(nx * nz, -1e9, np.float32)
    e = np.max(np.linalg.norm(tris[:, [1, 2, 0], ::2] - tris[:, :, ::2], axis=2), axis=1)
    ks = np.clip(np.ceil(e / (cell * 0.5)), 2, 300).astype(int)

    for k in np.unique(ks):
        ab = np.array([(i / k, j / k) for i in range(k + 1) for j in range(k + 1 - i)], np.float32)
        g = tris[ks == k]
        step = max(1, 3000000 // len(ab))

        for s in range(0, len(g), step):
            t = g[s:s + step]
            p = t[:, None, 0] + (t[:, None, 1] - t[:, None, 0]) * ab[None, :, :1] + (t[:, None, 2] - t[:, None, 0]) * ab[None, :, 1:]
            p = p.reshape(-1, 3)
            ix = ((p[:, 0] - x0) / cell).astype(int)
            iz = ((p[:, 2] - z0) / cell).astype(int)
            ok = (ix >= 0) & (ix < nx) & (iz >= 0) & (iz < nz)
            np.maximum.at(top, iz[ok] * nx + ix[ok], p[ok, 1])

    return top.reshape(nz, nx)


def main():
    work = Path(sys.argv[1])
    track = sys.argv[2]
    f = np.load(work / "field.npz")
    route = json.loads((work / "route.json").read_text())
    pts = np.array(route["points"])
    halfs = np.array(route["halfs"])
    _, nrm = normals(pts)
    lods = read_track(track)
    x0, z0, cell = -240.0, -240.0, 0.25
    n = int(480 / cell)
    offs = np.linspace(-1, 1, 9)
    out = {}

    for level, tris in sorted(lods.items()):
        cen = tris.mean(1)
        cr = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        flat = np.abs(cr[:, 1]) > 0.8 * np.linalg.norm(cr, axis=1)
        near = (np.abs(cen[:, 1] - field_height(f, cen[:, 0], cen[:, 2])) < 3) & flat
        top = raster(tris[near], x0, z0, cell, n, n)
        diffs = []
        where = []

        for i in range(len(pts)):
            o = np.where(offs < 0, offs * (halfs[i, 0] + MARGIN), offs * (halfs[i, 1] + MARGIN)) * 1.0
            o = np.abs(offs) * np.where(offs < 0, -(halfs[i, 0] + MARGIN), halfs[i, 1] + MARGIN)
            x = pts[i, 0] + nrm[i, 0] * o
            z = pts[i, 1] + nrm[i, 1] * o
            ci = ((x - x0) / cell).astype(int)
            ri = ((z - z0) / cell).astype(int)
            m = top[ri, ci]
            fh = field_height(f, x, z)
            d = np.where(m > -1e8, m - fh, np.nan)
            diffs.append(d)

        d = np.array(diffs)
        worst = np.nanargmax(np.nan_to_num(d, nan=-9).max(1))
        out[level] = d
        print(f"lod{level}: above field mean {np.nanmean(d) * 100:.1f} cm  p95 {np.nanpercentile(d, 95) * 100:.1f}  p99 {np.nanpercentile(d, 99) * 100:.1f}  max {np.nanmax(d) * 100:.1f} cm at sample {worst} {pts[worst].round(1)}  below min {np.nanmin(d) * 100:.1f}  holes {np.isnan(d).mean() * 100:.1f}%")

    np.savez(work / "heightcheck.npz", **{f"lod{k}": v for k, v in out.items()})


if __name__ == "__main__":
    main()
