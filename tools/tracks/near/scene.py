import struct

import numpy as np

ROAD, GROUND, SOLID, CUTOUT, DECAL = range(5)
LODS = 3
CELL = 48.0
UV_SCALE = 512.0
UV_LIMIT = 63.0


class Grid:
    def __init__(self, data, x0, z0, cell):
        self.data = data
        self.x0 = x0
        self.z0 = z0
        self.cell = cell

    def sample(self, x, z):
        d = self.data
        gx = np.clip((x - self.x0) / self.cell, 0, d.shape[1] - 1.001)
        gz = np.clip((z - self.z0) / self.cell, 0, d.shape[0] - 1.001)
        i = gx.astype(np.int64)
        j = gz.astype(np.int64)
        fx = gx - i
        fz = gz - j

        if d.ndim == 3:
            fx = fx[..., None]
            fz = fz[..., None]

        top = d[j, i] * (1 - fx) + d[j, i + 1] * fx
        bottom = d[j + 1, i] * (1 - fx) + d[j + 1, i + 1] * fx

        return top * (1 - fz) + bottom * fz


class Occluders:
    def __init__(self, height, x0, z0, cell):
        self.solid = Grid(height.copy(), x0, z0, cell)
        self.canopy = Grid(np.full(height.shape, -1e4, np.float32), x0, z0, cell)

    def box(self, cx, cz, ax, az, half_a, half_b, top):
        g = self.solid
        r = float(np.hypot(half_a, half_b)) + g.cell
        i0 = max(int((cx - r - g.x0) / g.cell), 0)
        i1 = min(int((cx + r - g.x0) / g.cell) + 2, g.data.shape[1])
        j0 = max(int((cz - r - g.z0) / g.cell), 0)
        j1 = min(int((cz + r - g.z0) / g.cell) + 2, g.data.shape[0])

        if i1 <= i0 or j1 <= j0:
            return

        x = g.x0 + np.arange(i0, i1) * g.cell - cx
        z = g.z0 + np.arange(j0, j1)[:, None] * g.cell - cz
        inside = (np.abs(x * ax + z * az) <= half_a) & (np.abs(-x * az + z * ax) <= max(half_b, g.cell * 0.6))
        sub = g.data[j0:j1, i0:i1]
        sub[inside] = np.maximum(sub[inside], top)

    def crown(self, cx, cz, radius, base, top):
        g = self.canopy
        i0 = max(int((cx - radius - g.x0) / g.cell), 0)
        i1 = min(int((cx + radius - g.x0) / g.cell) + 2, g.data.shape[1])
        j0 = max(int((cz - radius - g.z0) / g.cell), 0)
        j1 = min(int((cz + radius - g.z0) / g.cell) + 2, g.data.shape[0])

        if i1 <= i0 or j1 <= j0:
            return

        x = g.x0 + np.arange(i0, i1) * g.cell - cx
        z = g.z0 + np.arange(j0, j1)[:, None] * g.cell - cz
        d = np.sqrt(x * x + z * z) / radius
        h = np.where(d < 1, base + (top - base) * (1 - d), -1e4)
        sub = g.data[j0:j1, i0:i1]
        np.maximum(sub, h.astype(np.float32), out=sub)


class Scene:
    def __init__(self, occluders, light):
        self.occ = occluders
        self.light = light
        self.items = {}
        self.ground = None
        self.contact = 0.0
        self.saturation = 1.0

    def add(self, kind, lods, pos, tris, uv, tint, normal=None, layer=0, layer_b=None, weight=1.0, ao=1.0, glow=False, key=None, own=False, wet=0.0):
        pos = np.asarray(pos, np.float64).reshape(-1, 3)
        n = len(pos)
        tris = np.asarray(tris, np.int64).reshape(-1, 3)

        if n == 0 or len(tris) == 0:
            return

        if normal is None:
            normal = np.array([0.0, 1.0, 0.0])

        uv = np.broadcast_to(np.asarray(uv, np.float64), (n, 2))
        data = {
            "pos": pos,
            "uv": uv - np.floor(uv.min(0)),
            "tint": np.broadcast_to(np.asarray(tint, np.float64), (n, 3)).copy(),
            "nrm": np.broadcast_to(np.asarray(normal, np.float64), (n, 3)).copy(),
            "la": np.broadcast_to(np.asarray(layer), (n,)).copy(),
            "lb": np.broadcast_to(np.asarray(layer if layer_b is None else layer_b), (n,)).copy(),
            "w": np.broadcast_to(np.asarray(weight, np.float64), (n,)).copy(),
            "ao": np.broadcast_to(np.asarray(ao, np.float64), (n,)).copy(),
            "glow": np.full(n, bool(glow)),
            "own": np.full(n, bool(own)),
            "wet": np.broadcast_to(np.asarray(wet, np.float64), (n,)).copy(),
        }

        if key is None:
            c = (pos.min(0) + pos.max(0)) / 2
            key = (int(np.floor(c[0] / CELL)), int(np.floor(c[2] / CELL)))

        for lod in lods:
            self.items.setdefault((key, lod, kind), []).append((data, tris))

    def visibility(self, pos, nrm, kind):
        sun = np.asarray(self.light["sun_dir"], np.float64)
        sun = sun / np.linalg.norm(sun)
        flat = np.hypot(sun[0], sun[2])
        dx, dz = sun[0] / flat, sun[2] / flat
        rise = sun[1] / flat
        start = pos + nrm * 0.12
        total = np.zeros(len(pos))
        jitter = ((-0.035, 0.9), (0.0, 1.0), (0.035, 1.12))

        for turn, lift in jitter:
            cx = dx * np.cos(turn) - dz * np.sin(turn)
            cz = dx * np.sin(turn) + dz * np.cos(turn)
            hit = np.zeros(len(pos), bool)
            leaf = np.zeros(len(pos), bool)
            t = 0.35

            while t < 45:
                x = start[:, 0] + cx * t
                z = start[:, 2] + cz * t
                y = start[:, 1] + rise * lift * t + 0.05
                hit |= self.occ.solid.sample(x, z) > y

                if kind != CUTOUT:
                    leaf |= (self.occ.canopy.sample(x, z) > y) & (t > 0.8)

                t += 0.3 + t * 0.045

            total += np.where(hit, 0.0, np.where(leaf, 0.35, 1.0))

        return total / len(jitter)

    def occlusion(self, pos, nrm):
        total = np.zeros(len(pos))
        base = pos + nrm * 0.2

        for radius, weight in ((0.45, 0.5), (1.2, 0.35), (3.5, 0.25)):
            for k in range(8):
                a = k * np.pi / 4
                h = self.occ.solid.sample(base[:, 0] + np.cos(a) * radius, base[:, 2] + np.sin(a) * radius)
                total += weight * np.clip((h - base[:, 1]) / (radius * 1.5), 0, 1) / 8

        return np.clip(1 - total * 0.85, 0.45, 1)

    def shade(self, data, kind):
        light = self.light
        sun = np.asarray(light["sun_dir"], np.float64)
        sun = sun / np.linalg.norm(sun)
        nrm = data["nrm"] / np.maximum(np.linalg.norm(data["nrm"], axis=1, keepdims=True), 1e-9)
        vis = self.visibility(data["pos"], nrm, kind)
        ao = data["ao"] * (self.occlusion(data["pos"], nrm) if kind != CUTOUT else 1)

        if self.ground is not None and self.contact > 0 and kind == SOLID:
            lift = data["pos"][:, 1] - self.ground(data["pos"][:, 0], data["pos"][:, 2])
            grounded = 1 - self.contact * (1 - np.clip(lift / 3.0, 0, 1)) * (1 - np.maximum(nrm[:, 1], 0))
        else:
            grounded = np.ones(len(nrm))

        ndl = np.maximum(nrm @ sun, 0)

        if kind == CUTOUT:
            ndl = 0.35 + 0.65 * ndl

        up = nrm[:, 1] * 0.5 + 0.5
        fill = np.asarray(light["ground_fill"])[None] * (1 - up[:, None]) + np.asarray(light["sky_fill"])[None] * up[:, None]
        total = fill * ao[:, None] + np.asarray(light["sun_light"])[None] * (ndl * vis)[:, None] + 0.06 * np.maximum(nrm[:, 1], 0)[:, None]
        total = np.minimum(total, 1.14) * grounded[:, None]
        total[data["glow"]] = 1.25

        colour = data["tint"] * total
        lum = colour @ np.array([0.3, 0.59, 0.11])
        colour = np.maximum(lum[:, None] + (colour - lum[:, None]) * self.saturation, 0)

        return colour, vis * ao

    def write(self, path):
        keys = sorted({k[0] for k in self.items})
        blob = bytearray(b"DFNR")
        blob += struct.pack("<II", 1, len(keys))
        stats = np.zeros((LODS, 5), np.int64)
        shaded = {}

        for kind in range(5):
            batch = {}

            for (key, lod, k), entries in self.items.items():
                if k == kind:
                    for data, _ in entries:
                        batch[id(data)] = data

            if not batch:
                continue

            ids = list(batch)
            merged = {f: np.concatenate([batch[i][f] for i in ids]) for f in ("pos", "nrm", "tint", "ao", "glow")}
            colours = []
            vis = []

            for s in range(0, len(merged["pos"]), 200000):
                part = {f: merged[f][s : s + 200000] for f in merged}
                c, v = self.shade(part, kind)
                colours.append(c)
                vis.append(v)

            colours = np.concatenate(colours)
            vis = np.concatenate(vis)
            at = 0

            for i in ids:
                n = len(batch[i]["pos"])
                shaded[(i, kind)] = (colours[at : at + n], vis[at : at + n])
                at += n

        for key in keys:
            everything = np.concatenate([d["pos"] for (k, lod, kind), e in self.items.items() if k == key for d, _ in e])
            lo, hi = everything.min(0), everything.max(0)
            centre = (lo + hi) / 2
            radius = float(np.linalg.norm(everything - centre, axis=1).max())
            blob += struct.pack("<4f", *centre, radius)

            for lod in range(LODS):
                parts = []

                for kind in range(5):
                    entries = self.items.get((key, lod, kind))

                    if entries:
                        parts.extend(self.pack(kind, entries, shaded, stats, lod))

                blob += struct.pack("<I", len(parts))

                for p in parts:
                    blob += p

        open(path, "wb").write(blob)

        return len(keys), stats, len(blob)

    def pack(self, kind, entries, shaded, stats, lod):
        out = []
        group = []
        count = 0

        def flush():
            nonlocal group, count

            if not group:
                return

            pos = np.concatenate([g[0]["pos"] for g in group])
            uv = np.concatenate([g[0]["uv"] for g in group])
            nrm = np.concatenate([g[0]["nrm"] for g in group])
            la = np.concatenate([g[0]["la"] for g in group])
            lb = np.concatenate([g[0]["lb"] for g in group])
            w = np.concatenate([g[0]["w"] for g in group])
            col = np.concatenate([shaded[(id(g[0]), kind)][0] for g in group])
            vis = np.concatenate([shaded[(id(g[0]), kind)][1] for g in group])
            tris = []
            base = 0

            for data, t in group:
                tris.append(t + base)
                base += len(data["pos"])

            tris = np.concatenate(tris)

            if kind != CUTOUT:
                a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
                face = np.cross(b - a, c - a)
                want = nrm[tris[:, 0]] + nrm[tris[:, 1]] + nrm[tris[:, 2]]
                flip = (face * want).sum(1) < 0
                tris[flip] = tris[flip][:, [0, 2, 1]]

            origin = pos.min(0)
            scale = max(float((pos - origin).max()) / 32000.0, 1e-5)
            uvbase = np.zeros(2)
            vertex = np.zeros(len(pos), dtype=[("p", "<i2", 3), ("l", "u1", 2), ("t", "<i2", 2), ("c", "u1", 4), ("a", "u1", 4)])
            vertex["p"] = np.round((pos - origin) / scale)
            vertex["l"] = np.stack([la, lb], 1)
            scaled = np.round((uv - uvbase) * UV_SCALE)

            if np.abs(scaled).max() > 32767:
                raise ValueError(f"uv beyond {UV_LIMIT} tiles in kind {kind}")

            vertex["t"] = scaled
            vertex["c"][:, :3] = np.clip(col / 1.5 * 255 + 0.5, 0, 255)
            vertex["c"][:, 3] = np.clip(w * 255 + 0.5, 0, 255)
            vertex["a"][:, 0] = np.clip(vis * 255, 0, 255)
            vertex["a"][:, 1] = np.where(np.concatenate([g[0]["own"] for g in group]), 255, 0)
            vertex["a"][:, 2] = np.clip(np.concatenate([g[0].get("wet", np.zeros(len(g[0]["pos"]))) for g in group]) * 255 + 0.5, 0, 255)
            head = struct.pack("<I4f2fII", kind, *origin, scale, *uvbase, len(pos), tris.size)
            body = vertex.tobytes() + tris.astype("<u2").tobytes()
            body += b"\0" * (-len(body) % 4)
            out.append(head + body)
            stats[lod, kind] += len(tris)
            group = []
            count = 0

        for data, tris in entries:
            n = len(data["pos"])

            if n > 65000:
                raise ValueError("item too large")

            if count + n > 65000:
                flush()

            group.append((data, tris))
            count += n

        flush()

        return out
