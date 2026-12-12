import math

import numpy as np

CORNERS = [
    (-310.0, 230.0, 160.0),
    (300.0, 230.0, 190.0),
    (350.0, -10.0, 260.0),
    (190.0, -235.0, 210.0),
    (-110.0, -205.0, 240.0),
    (-345.0, -70.0, 170.0),
]
STEP = 0.5


def fillets(corners=CORNERS):
    n = len(corners)
    pts = np.array([(c[0], c[1]) for c in corners], float)
    out = []

    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        d0 = (p1 - p0) / np.linalg.norm(p1 - p0)
        d1 = (p2 - p1) / np.linalg.norm(p2 - p1)
        cross = d0[0] * d1[1] - d0[1] * d1[0]
        turn = math.atan2(cross, d0 @ d1)
        radius = corners[i][2]
        tangent = radius * math.tan(abs(turn) / 2)
        out.append({"a": p1 - d0 * tangent, "b": p1 + d1 * tangent, "turn": turn, "radius": radius, "d0": d0, "d1": d1, "tangent": tangent})

    return out


def centreline(corners=CORNERS):
    f = fillets(corners)
    n = len(f)
    points = []
    kinds = []

    for i in range(n):
        c = f[i]
        nxt = f[(i + 1) % n]
        length = np.linalg.norm(nxt["a"] - c["b"])

        if length < 1:
            raise ValueError(f"corner {i} and {(i + 1) % n} overlap")

        m = max(int(length / STEP), 1)

        side = 1 if c["turn"] > 0 else -1
        normal = np.array([-c["d0"][1], c["d0"][0]]) * side
        centre = c["a"] + normal * c["radius"]
        start = math.atan2(c["a"][1] - centre[1], c["a"][0] - centre[0])
        steps = max(int(abs(c["turn"]) * c["radius"] / STEP), 1)
        ang = start + np.linspace(0, c["turn"], steps, endpoint=False)
        arc = centre + c["radius"] * np.stack([np.cos(ang), np.sin(ang)], 1)
        points.append(arc)
        kinds.append(np.full(len(arc), side))
        t = np.linspace(0, 1, m, endpoint=False)[:, None]
        seg = c["b"] + (nxt["a"] - c["b"]) * t
        points.append(seg)
        kinds.append(np.zeros(len(seg)))

    return np.concatenate(points), np.concatenate(kinds)


def resample_closed(pts, kinds, spacing=2.0):
    closed = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    total = cum[-1]
    n = int(round(total / spacing))
    s = np.arange(n) * total / n
    x = np.interp(s, cum, closed[:, 0])
    z = np.interp(s, cum, closed[:, 1])
    k = kinds[np.minimum(np.searchsorted(cum, s, side="right") - 1, len(kinds) - 1)]

    return np.stack([x, z], 1), k, total / n


if __name__ == "__main__":
    f = fillets()

    for i, c in enumerate(f):
        print(i, "turn", round(math.degrees(c["turn"]), 1), "R", c["radius"], "tangent", round(c["tangent"], 1))

    p, k, sp = resample_closed(*centreline())
    print("length", len(p) * sp, "n", len(p), "spacing", sp, "x", p[:, 0].min(), p[:, 0].max(), "z", p[:, 1].min(), p[:, 1].max())

    for i in range(len(f)):
        nxt = f[(i + 1) % len(f)]
        print("straight", i, round(float(np.linalg.norm(nxt["a"] - f[i]["b"])), 1))
