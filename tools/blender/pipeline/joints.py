import numpy as np

PRIOR = {
    "shoulder": ((0.019, -0.071, 1.458), (0.22, 0.04, 1.43)),
    "upper_arm": ((0.22, 0.05, 1.42), (0.345, 0.07, 1.17)),
    "forearm": ((0.345, 0.07, 1.17), (0.37, 0.0, 0.94)),
    "hand": ((0.37, 0.0, 0.94), (0.372, -0.005, 0.91)),
    "thigh": ((0.1, 0.02, 0.92), (0.19, -0.01, 0.55)),
    "shin": ((0.19, -0.01, 0.55), (0.24, 0.06, 0.105)),
    "foot": ((0.24, 0.06, 0.105), (0.24, -0.089, 0.016)),
    "toe": ((0.24, -0.089, 0.016), (0.24, -0.26, 0.016)),
}
SEGMENTS = {"upper_arm": 0.15, "forearm": 0.15, "thigh": 0.22, "shin": 0.235}
RES = 0.006


def labels(g):
    h, w = g.shape
    lab = np.where(g, np.arange(h * w).reshape(h, w) + 1, 0)

    while True:
        m = lab.copy()
        m[1:] = np.maximum(m[1:], lab[:-1])
        m[:-1] = np.maximum(m[:-1], lab[1:])
        m[:, 1:] = np.maximum(m[:, 1:], lab[:, :-1])
        m[:, :-1] = np.maximum(m[:, :-1], lab[:, 1:])
        m = np.where(g, m, 0)

        if (m == lab).all():
            return lab

        lab = m


def blobs(S, z, thick):
    L = S[np.abs(S[:, 2] - z) < thick]

    if len(L) < 10:
        return []

    x0, y0 = L[:, 0].min() - 0.02, L[:, 1].min() - 0.02
    xi = ((L[:, 0] - x0) / RES).astype(int)
    yi = ((L[:, 1] - y0) / RES).astype(int)
    g = np.zeros((yi.max() + 3, xi.max() + 3), bool)
    g[yi, xi] = True
    d = g.copy()
    d[1:] |= g[:-1]
    d[:-1] |= g[1:]
    d[:, 1:] |= g[:, :-1]
    d[:, :-1] |= g[:, 1:]
    lab = labels(d)
    own = lab[yi, xi]
    out = []

    for k in np.unique(own):
        P = L[own == k]

        if len(P) < 8:
            continue

        lo, hi = P[:, :2].min(0), P[:, :2].max(0)
        out.append({"c": (lo + hi) / 2, "size": float(max(hi[0] - lo[0], hi[1] - lo[1])), "lo": lo, "hi": hi, "n": len(P), "P": P})

    return out


def track_arm(S, H, side, crotch):
    step = 0.01
    start = None

    for f in np.arange(0.72, 0.55, -0.01):
        found = [b for b in blobs(S, f * H, 0.005) if b["c"][0] * side > 0.12 * H and 0.05 * H < b["size"] < 0.16 * H]

        if found:
            start = (f * H, max(found, key=lambda b: b["c"][0] * side))
            break

    if start is None:
        return None

    z0, b0 = start
    path = [(z0, b0)]
    ref = b0["size"]
    z = z0

    while z > crotch - 0.12 * H:
        z -= step
        prev = path[-1][1]
        found = [b for b in blobs(S, z, 0.005) if np.linalg.norm(b["c"] - prev["c"]) < 0.05 * H and b["size"] < 0.2 * H]

        if not found:
            if path[-1][0] - z < 0.045:
                continue

            break

        b = min(found, key=lambda b: np.linalg.norm(b["c"] - prev["c"]))

        if b["size"] < 0.45 * ref:
            break

        path.append((z, b))
        ref = max(ref, b["size"]) if len(path) < 6 else ref

    held = []
    hz = path[-1][0]
    reach = path[-1][1]

    while z > 0.12 * H:
        z -= step
        bs = blobs(S, z, 0.005)
        legs = [b for b in bs if abs(b["c"][0]) < 0.14 * H and b["c"][0] * side > -0.02]
        edge = max([(b["hi"][0] if side > 0 else -b["lo"][0]) for b in legs], default=0.15 * H)
        found = [b for b in bs if (b["lo"][0] if side > 0 else -b["hi"][0]) > edge + 0.01 and abs(b["c"][1] - reach["c"][1]) < 0.15 * H and b["size"] < 0.14 * H]

        if hz - z > 0.3 * H or (not found and (z < hz - 0.05 if not held else held[-1][0] - z > 0.05)):
            break

        held.extend((z, b) for b in found)

    z = z0

    while z < 0.85 * H:
        z += step
        prev = path[0][1]
        found = [b for b in blobs(S, z, 0.005) if np.linalg.norm(b["c"] - prev["c"]) < 0.05 * H and b["size"] < 0.2 * H]

        if not found:
            break

        path.insert(0, (z, min(found, key=lambda b: np.linalg.norm(b["c"] - prev["c"]))))

    return path, held


def slice_mean(S, z, h, sel=None):
    m = np.abs(S[:, 2] - z) < h

    if sel is not None:
        m &= sel

    if m.sum() < 20:
        return None

    return S[m].mean(0)


def detect(S, H):
    k = H / 1.85
    warns = []
    info = {}
    core = np.abs(S[:, 0]) < 0.012
    above = S[core & (S[:, 2] > 0.15 * H)]
    crotch = float(above[:, 2].min()) if len(above) else 0.45 * H

    if not 0.33 * H < crotch < 0.56 * H:
        warns.append(f"crotch {crotch:.3f} out of range, prior used")
        crotch = 0.45 * H

    hip_z = min(max(crotch + 0.05 * H, 0.47 * H), 0.54 * H)
    prior = {n: (np.array(h) * k, np.array(t) * k) for n, (h, t) in PRIOR.items()}
    legs = []

    for side in (1, -1):
        L = S[(S[:, 2] < crotch - 0.01) & (S[:, 0] * side > 0.01)]
        foot = L[L[:, 2] < 0.05 * H]
        tip, heel = foot[:, 1].min(), foot[:, 1].max()
        ankle_z = 0.057 * H
        shaft = slice_mean(L, 0.11 * H, 0.02 * H)
        ankle = np.array([shaft[0] * side, shaft[1] + 0.06 * k, ankle_z])
        top = slice_mean(L, crotch - 0.045 * H, 0.015 * H)
        hip = np.array([top[0] * side * 0.92, top[1] + 0.04 * k, hip_z])
        knee_z = ankle_z + 0.517 * (hip_z - ankle_z)
        kc = slice_mean(L, knee_z, 0.012 * H)
        knee = np.array([kc[0] * side, kc[1] + 0.018 * k, knee_z])
        ball = np.array([ankle[0], heel + 0.62 * (tip - heel), 0.009 * H])
        legs.append((hip, knee, ankle, ball, ball + np.array([0, -0.095 * H, 0])))

    J = {}

    for side, (hip, knee, ankle, ball, toe) in zip((1, -1), legs):
        J[side] = {"thigh": (hip, knee), "shin": (knee, ankle), "foot": (ankle, ball), "toe": (ball, toe)}

    arms = []
    regions = {}

    for side in (1, -1):
        path, held = track_arm(S, H, side, crotch) or (None, None)

        if not path or len(path) < 8:
            warns.append(f"arm {side}: not separable in slices, prior used")
            continue

        zs = np.array([p[0] for p in path])
        cs = np.array([p[1]["c"] for p in path])
        pit, bottom = zs.max(), zs.min()
        shoulder_z = min(max(pit + 0.03 * H, 0.75 * H), 0.8 * H)
        wrist_z = min(max(bottom + 0.055 * H, shoulder_z - 0.34 * H), shoulder_z - 0.2 * H)
        elbow_z = (shoulder_z + wrist_z) / 2
        A = np.stack((zs, np.ones(len(zs))), 1)
        fx = np.linalg.lstsq(A, cs[:, 0] * side, rcond=None)[0]
        fy = np.linalg.lstsq(A, cs[:, 1], rcond=None)[0]

        def at(zz):
            near = np.abs(zs - zz) < 0.012

            if near.any():
                c = cs[near].mean(0)

                return np.array([c[0] * side, c[1], zz])

            return np.array([fx[0] * zz + fx[1], fy[0] * zz + fy[1], zz])

        shoulder = at(shoulder_z)
        shoulder[0] = min(max(shoulder[0], 0.09 * H), 0.15 * H)
        shoulder[1] = cs[0, 1] + 0.02 * k
        arms.append((side, shoulder, at(elbow_z), at(wrist_z), len(path)))
        info[f"arm{side}"] = {"slices": len(path), "pit": float(pit), "bottom": float(bottom), "held": len(held)}
        regions[side] = ([(z, b["P"]) for z, b in path], [(z, b["P"]) for z, b in held], pit, bottom)


    best_arm = max(arms, key=lambda a: a[4]) if arms else None

    for side in (1, -1):
        mine = [a for a in arms if a[0] == side]

        if mine:
            shoulder, elbow, wrist = mine[0][1:4]
        elif best_arm:
            shoulder, elbow, wrist = best_arm[1:4]
        else:
            shoulder, elbow, wrist = prior["upper_arm"][0], prior["forearm"][0], prior["hand"][0]

        if arms:
            shoulder = shoulder.copy()
            shoulder[1] = np.mean([a[1][1] for a in arms])
            shoulder[2] = np.mean([a[1][2] for a in arms])

        d = wrist - elbow
        d /= max(np.linalg.norm(d), 1e-6)
        Js = J[side]
        Js["shoulder"] = (np.array([0.019 * k, -0.071 * k, shoulder[2] + 0.02 * k]), shoulder + np.array([-0.01 * k, -0.01 * k, 0.01 * k]))
        Js["upper_arm"] = (shoulder, elbow)
        Js["forearm"] = (elbow, wrist)
        Js["hand"] = (wrist, wrist + d * 0.03 * k)

        for name, (h, t) in list(Js.items()):
            ph, pt = prior[name]

            if np.linalg.norm(h - ph) > 0.2 * H or np.linalg.norm(t - pt) > 0.2 * H:
                warns.append(f"{name} side {side} far from prior, prior used")
                Js[name] = (ph, pt)

        for name, frac in SEGMENTS.items():
            h, t = Js[name]
            r = np.linalg.norm(t - h) / (frac * H)
            info[f"{name}{side}_ratio"] = round(float(r), 3)

            if not 0.6 < r < 1.5:
                warns.append(f"{name} side {side} length {r:.2f} x SWAT, prior used")
                Js[name] = prior[name]

    best, neck = 1e9, 0.85 * H

    for zz in np.arange(0.8 * H, 0.9 * H, 0.005):
        bs = [b for b in blobs(S, zz, 0.004) if abs(b["c"][0]) < 0.1 * H]

        if bs:
            w = max(b["hi"][0] - b["lo"][0] for b in bs)

            if w < best:
                best, neck = w, float(zz)

    info["crotch"] = crotch
    info["neck"] = neck
    info["regions"] = regions

    return J, neck, info, warns


if __name__ == "__main__":
    import sys

    S = np.load(sys.argv[1])
    J, neck, info, warns = detect(S, float(sys.argv[2]) if len(sys.argv) > 2 else 1.85)

    for side in J:
        for n, (h, t) in J[side].items():
            print(side, n, np.round(h, 3), np.round(t, 3))

    info.pop("regions")
    print(info, warns)
