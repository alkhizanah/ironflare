import math

import numpy as np

KITS = {
    "frostline": {
        "edge": [("snowbank", 4, (0.9, 1.3)), ("stone", 2, (0.8, 1.3)), ("stump", 1, (0.8, 1.2)), ("marker", 2, (0.9, 1.1)), ("log", 1, (0.8, 1.0)), ("cordwood", 1, (0.9, 1.1))],
        "forest": [("fir", 6, (0.75, 1.1)), ("sapling", 4, (0.8, 1.2)), ("boulder", 1, (0.9, 1.6)), ("stone", 1, (1.0, 1.6))],
        "open": [("fir", 3, (0.7, 1.05)), ("sapling", 3, (0.8, 1.15)), ("boulder", 2, (1.0, 1.9)), ("crag", 1, (0.8, 1.4)), ("stone", 2, (1.0, 1.8)), ("log", 1, (0.9, 1.1))],
        "rocks": [("cliff", 2, (0.55, 0.9)), ("crag", 3, (1.0, 1.8)), ("slabrock", 3, (0.8, 1.5)), ("boulder", 3, (1.2, 2.4)), ("stone", 2, (1.4, 2.4)), ("sapling", 1, (0.8, 1.1))],
        "village": [("chalet_big", 2, (1.0, 1.0)), ("chalet_small", 3, (1.0, 1.0)), ("hut", 2, (1.0, 1.0))],
        "props": [("snowfence", 2, (1.0, 1.0)), ("cordwood", 2, (1.0, 1.0)), ("logs", 1, (1.0, 1.0)), ("skirack", 1, (1.0, 1.0)), ("sled", 1, (1.0, 1.0)), ("picnic", 1, (1.0, 1.0))],
        "landmark": [("cliff", 3, (1.0, 1.6)), ("avalanche", 2, (1.0, 1.0)), ("lookout", 1, (1.2, 1.2)), ("pylon", 1, (1.3, 1.6))],
        "start": [("flood", 1, (1.0, 1.0)), ("starthut", 1, (1.0, 1.0)), ("patrol", 1, (1.0, 1.0))],
        "far": [("cliff", 2, (1.4, 2.6)), ("fir", 5, (0.9, 1.3)), ("sapling", 2, (1.0, 1.4)), ("crag", 1, (2.0, 3.5))],
        "sectors": [(0.0, "start"), (0.05, "forest"), (0.28, "open"), (0.35, "forest"), (0.43, "village"), (0.52, "rocks"), (0.62, "forest"), (0.78, "open"), (0.85, "forest"), (0.97, "start")],
        "chance": (0.95, 0.8),
        "cluster": 1.6,
        "line": [("snowbank", 4.2, -1, 2.2), ("snowbank", 4.2, 1, 2.2)],
        "sink": {"boulder": 0.18, "stone": 0.2, "crag": 0.12, "slabrock": 0.12, "cliff": 0.1, "snowbank": 0.05},
    },
    "mesa": {
        "edge": [("drift", 3, (1.0, 1.8)), ("gravel", 3, (1.0, 1.6))],
        "forest": [("drift", 2, (1.2, 2.2)), ("gravel", 1, (1.2, 2.0))],
        "open": [("drift", 3, (1.4, 2.4)), ("gravel", 2, (1.2, 2.0))],
        "rocks": [("drift", 3, (1.4, 2.6)), ("gravel", 2, (1.2, 2.0))],
        "village": [("barrel", 2, (1.0, 1.0)), ("crate", 2, (1.0, 1.0))],
        "props": [("barrel", 3, (1.0, 1.0)), ("crate", 3, (1.0, 1.0)), ("box", 1, (1.0, 1.0)), ("bench", 1, (1.0, 1.0))],
        "landmark": [("drift", 1, (2.0, 3.0))],
        "start": [("barrel", 1, (1.0, 1.0)), ("crate", 1, (1.0, 1.0))],
        "far": [],
        "sectors": [(0.0, "start"), (0.06, "open"), (0.18, "rocks"), (0.32, "forest"), (0.43, "village"), (0.52, "rocks"), (0.62, "open"), (0.80, "forest"), (0.97, "start")],
        "line": ("pole", 32.0, -1),
    },
    "canopy": {
        "edge": [("fern", 6, (1.0, 1.8)), ("bush", 3, (1.0, 1.6)), ("roots", 1, (0.8, 1.2)), ("stump", 1, (0.8, 1.2)), ("tuft", 3, (1.0, 1.6)), ("flower", 1, (1.0, 1.4)), ("rock", 1, (0.8, 1.4))],
        "forest": [("oak", 4, (1.6, 2.4)), ("maple", 3, (1.5, 2.3)), ("young", 2, (1.3, 2.0)), ("bush", 4, (1.4, 2.4)), ("fern", 6, (1.4, 2.4)), ("fallen", 1, (1.0, 1.3)), ("roots", 1, (1.0, 1.4))],
        "open": [("oak", 2, (1.4, 2.2)), ("maple", 2, (1.4, 2.2)), ("bush", 4, (1.4, 2.4)), ("fern", 5, (1.4, 2.4)), ("boulder", 2, (1.0, 2.0)), ("rock", 1, (1.2, 2.0))],
        "rocks": [("boulder", 4, (1.4, 3.0)), ("spire", 2, (1.4, 2.6)), ("rock", 3, (1.4, 2.6)), ("fern", 4, (1.4, 2.4)), ("bush", 2, (1.4, 2.2)), ("roots", 1, (1.0, 1.5))],
        "village": [("ranger", 1, (1.0, 1.0)), ("hiproof", 1, (1.0, 1.0)), ("logcabin", 1, (1.0, 1.0)), ("leanto", 1, (1.0, 1.0)), ("woodshed", 1, (1.0, 1.0)), ("porch", 1, (1.0, 1.0)), ("kiosk", 1, (1.0, 1.0))],
        "props": [("walltent", 2, (1.0, 1.0)), ("dome", 2, (1.0, 1.0)), ("tent", 2, (1.0, 1.0)), ("firewood", 1, (1.0, 1.0)), ("barrel", 2, (1.0, 1.0)), ("table", 1, (1.0, 1.0)), ("lantern", 2, (1.0, 1.0)), ("sign", 1, (1.0, 1.0))],
        "landmark": [("lookout", 2, (1.1, 1.3)), ("spire", 2, (2.5, 4.0)), ("well", 1, (1.0, 1.0))],
        "start": [("lights", 1, (1.0, 1.0)), ("kiosk", 1, (1.0, 1.0)), ("lantern", 1, (1.0, 1.0))],
        "far": [("oak", 3, (2.2, 3.2)), ("maple", 3, (2.2, 3.2)), ("spire", 1, (4.0, 7.0)), ("boulder", 1, (3.0, 6.0))],
        "sectors": [(0.0, "start"), (0.06, "forest"), (0.43, "village"), (0.52, "rocks"), (0.60, "forest"), (0.97, "start")],
        "line": None,
    },
}

RADIUS = {"building": 9.0, "landmark": 7.0, "tree": 2.6, "rock": 2.4, "small": 1.2, "far": 14.0}


def pick(rng, entries):
    w = np.array([e[1] for e in entries], float)
    e = entries[int(rng.choice(len(entries), p=w / w.sum()))]

    return e[0], float(rng.uniform(*e[2]))


def dress(T, ev, theme, rng, taken, lim, half, occ):
    K = KITS[theme["tag"]]
    items = []
    grid = {}
    tunnel = T.cfg.get("tunnel")
    n = T.n

    def sector(i):
        f = (i % n) / n
        name = K["sectors"][0][1]

        for start, label in K["sectors"]:
            if f >= start:
                name = label

        return name

    def free(x, z, r):
        d = float(T.nearest(np.array([x]), np.array([z]))[0][0])

        if d < lim + 1.6 + r * 0.5:
            return False

        ci, cj = int(x // 8), int(z // 8)

        for di in (-2, -1, 0, 1, 2):
            for dj in (-2, -1, 0, 1, 2):
                for ox, oz, orr in grid.get((ci + di, cj + dj), []):
                    if (x - ox) ** 2 + (z - oz) ** 2 < (r + orr) ** 2:
                        return False

        return not any((x - p[0]) ** 2 + (z - p[1]) ** 2 < (rr + r) ** 2 for p, rr in taken)

    def claim(x, z, r):
        grid.setdefault((int(x // 8), int(z // 8)), []).append((x, z, r))

    def add(kind, x, z, yaw, scale, r, y=None):
        if not free(x, z, r):
            return False

        claim(x, z, r)

        if y is None:
            y = float(T.height(np.array([x]), np.array([z]))[0]) - K.get("sink", {}).get(kind, 0.0) * scale * 2.0

        items.append((kind, x, y, z, yaw, scale))

        if r >= 2.0:
            occ.box(x, z, 1.0, 0.0, r * 0.5, r * 0.5, y + r * 1.2)

        return True

    def in_tunnel(i):
        if not tunnel:
            return False

        a, b = tunnel

        return (i - a) % n <= (b - a) % n + 10

    def at(i, sign, e, jitter=0.0):
        c = T.pts[i] + T.nrm[i] * sign * e + T.tan[i] * jitter

        return float(c[0]), float(c[1])

    def face_road(i, sign):
        d = -T.nrm[i] * sign

        return math.atan2(d[0], d[1])

    lines = K["line"] if isinstance(K["line"], list) else ([K["line"]] if K["line"] else [])

    for entry in lines:
        kind, every, sign = entry[:3]
        gap = entry[3] if len(entry) > 3 else 4.0

        for k in range(0, n, int(every / T.spacing)):
            if in_tunnel(k):
                continue

            x, z = at(k, sign, lim + gap, rng.uniform(-0.4, 0.4))
            add(kind, x, z, math.atan2(T.tan[k, 0], T.tan[k, 1]), float(rng.uniform(0.85, 1.25)), 0.6)

    for k in range(-40, 60, 6):
        i = k % n

        for sign in (-1, 1):
            x, z = at(i, sign, lim + rng.uniform(5.0, 9.0))
            kind, s = pick(rng, K["start"])
            add(kind, x, z, face_road(i, sign), s, 2.0)

    landmark_gap = 0
    village_gap = 0
    i = 0

    while i < n:
        step = int(rng.integers(3, 7))
        i += step
        here = i % n
        sec = sector(here)
        dense = sec in ("forest", "rocks")

        if in_tunnel(here):
            continue

        for sign in (-1, 1):
            if rng.random() < 0.75:
                x, z = at(here, sign, lim + rng.uniform(2.0, 6.0), rng.uniform(-3, 3))
                kind, s = pick(rng, K["edge"])
                add(kind, x, z, rng.uniform(0, 2 * math.pi), s, RADIUS["small"])

            if sec == "village":
                village_gap -= step

                if village_gap <= 0 and rng.random() < 0.7:
                    e = rng.uniform(14.0, 26.0)
                    x, z = at(here, sign, lim + e)
                    kind, s = pick(rng, K["village"])

                    if add(kind, x, z, face_road(here, sign) + rng.choice([0, math.pi / 2, -math.pi / 2]) * 0.0, s, RADIUS["building"]):
                        village_gap = int(rng.integers(6, 12))

                        for _ in range(3):
                            px, pz = at(here, sign, lim + e - rng.uniform(7, 10), rng.uniform(-8, 8))
                            kind, s = pick(rng, K["props"])
                            add(kind, px, pz, face_road(here, sign), s, 1.0)

            chance = K.get("chance", (0.72, 0.5))[0 if dense else 1]

            if sec == "village":
                chance = 0.18

            if rng.random() < chance:
                group = "forest" if sec in ("forest", "start") else sec

                if group == "village":
                    group = "open"

                ce = rng.uniform(8.0, 26.0) if dense else rng.uniform(10.0, 45.0)
                cx, cz = at(here, sign, lim + ce)
                count = int((int(rng.integers(5, 11)) if dense else int(rng.integers(3, 7))) * K.get("cluster", 1.0))
                radius = rng.uniform(4.0, 9.0)

                for _ in range(count):
                    a = rng.uniform(0, 2 * math.pi)
                    r = radius * math.sqrt(rng.random())
                    kind, s = pick(rng, K[group])
                    add(kind, cx + math.cos(a) * r, cz + math.sin(a) * r, rng.uniform(0, 2 * math.pi), s, RADIUS["tree"] * min(s, 2.0) * 0.6)

        landmark_gap -= step

        if landmark_gap <= 0 and rng.random() < 0.08:
            sign = rng.choice([-1, 1])
            x, z = at(here, sign, lim + rng.uniform(26.0, 60.0))
            kind, s = pick(rng, K["landmark"])

            if add(kind, x, z, face_road(here, sign), s, RADIUS["landmark"]):
                landmark_gap = 60

    for _ in range(2800 if K["far"] else 0):
        x = float(rng.uniform(-900, 900))
        z = float(rng.uniform(-700, 700))
        d = float(T.nearest(np.array([x]), np.array([z]))[0][0])

        if d < 110 or d > 560:
            continue

        kind, s = pick(rng, K["far"])
        add(kind, x, z, rng.uniform(0, 2 * math.pi), s, RADIUS["far"] * (0.6 if s < 3 else 1.0))

    print("dress items", len(items))

    return items


def write_zig(items, theme, path):
    kit = theme["kit"]
    lines = [f'const kit = @import("{kit}_kit.zig");\n', "pub const Item = struct { k: kit.K, x: f32, y: f32, z: f32, yaw: f32, s: f32 };\n", "pub const items = [_]Item{"]

    for kind, x, y, z, yaw, s in items:
        lines.append(f"    .{{ .k = .{kind}, .x = {x:.2f}, .y = {y:.2f}, .z = {z:.2f}, .yaw = {yaw:.3f}, .s = {s:.2f} }},")

    lines.append("};")
    path.write_text("\n".join(lines) + "\n")
