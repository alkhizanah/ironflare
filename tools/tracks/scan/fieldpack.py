import json
import math
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from field import nearest
from route import normals, resample


def rail_grid(f, pts, nrm, lim, half, cfg):
    step = cfg.get("rail_step", 0.5)
    n = len(pts)
    signed = f["signed"]
    axis = f["axis"]
    fstep = float(axis[1] - axis[0])
    a_list, b_list, n_list = [], [], []

    for side, sign in ((0, -1), (1, 1)):
        line = pts + nrm * (sign * lim[:, side])[:, None]

        for i in range(n):
            j = (i + 1) % n
            a = line[i]
            b = line[j]
            mid = (a + b) * 0.5
            gi = int(round((mid[0] + half) / fstep))
            gj = int(round((mid[1] + half) / fstep))

            other = abs(int(f["seg"][gj, gi]) - i)
            other = min(other, n - other)

            if np.linalg.norm(b - a) > 3 or signed[gj, gi] < -0.2 or (signed[gj, gi] < 0.6 and other > 25):
                continue

            if any(c[0] <= mid[0] <= c[2] and c[1] <= mid[1] <= c[3] for c in cfg.get("rail_cut", [])):
                continue

            a_list.append(a)
            b_list.append(b)
            n_list.append(-sign * (nrm[i] + nrm[j]) * 0.5)

    for closure in cfg.get("closures", []):
        line = np.array(closure["points"], float)
        flip = 1 if closure.get("road", "left") == "left" else -1

        for a, b in zip(line[:-1], line[1:]):
            d = (b - a) / np.linalg.norm(b - a)
            a_list.append(a)
            b_list.append(b)
            n_list.append(flip * np.array([d[1], -d[0]]))

    A = np.array(a_list)
    B = np.array(b_list)
    N = np.array(n_list)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    count = int(round(2 * half / step)) + 1
    ax = -half + np.arange(count) * step
    gx, gz = np.meshgrid(ax, ax)
    q = np.stack([gx.ravel(), gz.ravel()], 1).astype(np.float32)
    near = np.abs(signed[np.clip(((q[:, 1] + half) / fstep).round().astype(int), 0, len(axis) - 1), np.clip(((q[:, 0] + half) / fstep).round().astype(int), 0, len(axis) - 1)]) < 30
    out = np.full(len(q), 99.0, np.float32)
    idx = np.nonzero(near)[0]
    AB = (B - A).astype(np.float32)
    L = (AB ** 2).sum(1)

    for s0 in range(0, len(idx), 2048):
        sel = idx[s0:s0 + 2048]
        p = q[sel]
        d = p[:, None, :] - A[None].astype(np.float32)
        t = np.clip((d * AB[None]).sum(2) / L[None], 0, 1)
        c = A[None] + AB[None] * t[..., None]
        diff = p[:, None, :] - c
        dist = np.sqrt((diff ** 2).sum(2))
        along = (diff * N[None]).sum(2)
        inside = (t > 0.0) & (t < 1.0)
        sds = np.where(inside, np.sign(along) * dist, dist)
        valid = (dist < 4.0) & (sds > -1.5)
        k = np.where(valid, sds, 1e9).argmin(1)
        r = np.arange(len(k))
        sd = np.where(valid[r, k], sds[r, k], 99.0)
        out[sel] = sd

    data = np.clip(np.round(out * 100), -32000, 32000).astype("<i2")
    head = b"RAIL" + struct.pack("<Iff", count, half, step)
    print("rail segments", len(A), "grid", count)

    return head + data.tobytes()


def main():
    work = Path(sys.argv[1])
    out_bin = Path(sys.argv[2])
    out_zig = Path(sys.argv[3])
    cfg = json.loads(Path(sys.argv[4]).read_text())
    f = np.load(work / "field.npz")
    route = json.loads((work / "route.json").read_text())
    pts = np.array(route["points"])
    halfs = np.array(route["halfs"])
    lim = f["lim"]
    n = len(pts)
    _, nrm = normals(pts)
    axis = f["axis"]
    step = float(axis[1] - axis[0])
    half = float(-axis[0])
    field = f["field"]

    def height(x, z):
        gx = np.clip((x + half) / step, 0, len(axis) - 1.001)
        gz = np.clip((z + half) / step, 0, len(axis) - 1.001)
        i = gx.astype(int)
        j = gz.astype(int)
        fx = gx - i
        fz = gz - j
        return field[j, i] * (1 - fx) * (1 - fz) + field[j, i + 1] * fx * (1 - fz) + field[j + 1, i] * (1 - fx) * fz + field[j + 1, i + 1] * fx * fz

    posts = []
    radius = 0.5

    for side, sign in (() if cfg.get("rails", True) else ((0, -1), (1, 1))):
        line = pts + nrm * (sign * (lim[:, side] + radius))[:, None]
        seg = np.linalg.norm(np.diff(np.vstack([line, line[:1]]), axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seg)])
        s = np.arange(0, cum[-1], 0.9)
        closed = np.vstack([line, line[:1]])
        posts.append(np.stack([np.interp(s, cum, closed[:, 0]), np.interp(s, cum, closed[:, 1])], 1))

    posts = np.concatenate(posts) if posts else np.zeros((0, 2))
    si, tt, off = nearest(pts, posts[:, 0], posts[:, 1])
    side_half = np.where(off < 0, halfs[si, 0], halfs[si, 1])
    keep = np.abs(off) > side_half + 0.8 + radius
    posts = posts[keep]
    ys = height(posts[:, 0], posts[:, 1]) - 0.4
    count = len(axis)
    blob = bytearray(b"DFTF")
    blob += struct.pack("<Iff", count, half, step)
    blob += field.astype("<f4").tobytes()
    blob += f["signed"].astype("<f4").tobytes()
    blob += struct.pack("<I", len(posts))

    for (x, z), y in zip(posts, ys):
        blob += struct.pack("<ffff", x, z, y, radius)

    blob += rail_grid(f, pts, nrm, lim, half, cfg)
    out_bin.write_bytes(bytes(blob))
    spacing = cfg.get("route_spacing", 2.0)
    total = n * route["spacing"]
    m = int(round(total / spacing))
    closed = np.vstack([pts, pts[:1]])
    cum = np.arange(n + 1) * route["spacing"]
    start = cfg["start_sample"] * route["spacing"]
    s = (start + np.arange(m) * total / m) % total
    rx = np.interp(s, cum, closed[:, 0])
    rz = np.interp(s, cum, closed[:, 1])
    lim_closed = np.vstack([lim, lim[:1]])
    rl = np.interp(s, cum, lim_closed[:, 1]) - 1.0
    rr = np.interp(s, cum, lim_closed[:, 0]) - 1.0
    tan, _ = normals(np.stack([rx, rz], 1))
    lines = []
    lines.append('const api = @import("api.zig");\n')
    lines.append("pub const samples = [_]api.RouteSample{")

    for i in range(m):
        lines.append(f"    .{{ .x = {rx[i]:.2f}, .z = {rz[i]:.2f}, .left = {rl[i]:.2f}, .right = {rr[i]:.2f} }},")

    lines.append("};\n")
    lines.append("pub const route: api.Route = .{")
    lines.append("    .samples = &samples,")
    lines.append(f"    .spacing = {total / m:.4f},")
    lines.append("    .grid = .{")
    rt = np.stack([-tan[:, 1], tan[:, 0]], 1)

    for k in range(11):
        d = (-cfg.get("grid_first", 6.0) - k * cfg.get("grid_gap", 7.0)) % total
        x = np.interp((start + d) % total, cum, closed[:, 0])
        z = np.interp((start + d) % total, cum, closed[:, 1])
        idx = int(round(d / (total / m))) % m
        t = tan[idx]
        lat = cfg.get("grid_side", 2.6) * (1 if k % 2 == 0 else -1)
        x += rt[idx, 0] * lat
        z += rt[idx, 1] * lat
        yaw = math.atan2(t[0], t[1])
        lines.append(f"        .{{ .x = {x:.2f}, .z = {z:.2f}, .yaw = {yaw:.4f} }},")

    lines.append("    },")
    lines.append("};")
    out_zig.write_text("\n".join(lines) + "\n")
    print("posts", len(posts), "route samples", m, "lap", total)


if __name__ == "__main__":
    main()
