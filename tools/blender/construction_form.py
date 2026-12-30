"""Refit HD job-site fixtures. Pass an original construction directory and a stage.

Keep the old AO files and vertex slots. On shipping containers a rear post has
two flat returns each subdivided into 128 skinny triangles. Collapse collinear
fan sections and use their freed slots for the four working door lock rods.
"""
import argparse
from pathlib import Path
import numpy as np

from islands_finish import read, get, split, METAL, ENAMEL, STONE, RUST

NAMES = "blocks box_blue box_green box_red fence framebay gravel pilewall timber vault".split()


def cargo(path, v, n, uv, c, t):
    x, y, z = v.T.copy()
    line = (abs(x + 2.839) < 0.0001) & (abs(z - 1.067) < 0.0001)
    fan = line[t].sum(1) == 2
    assert fan.sum() == 256
    # Keep separate fans where the caulk seam changes direction or the
    # original triangulation used two disjoint runs with one shared apex.
    faces = t[fan]
    apex = faces[~line[faces]]
    reduced = []
    for a in np.unique(apex):
        tris = faces[apex == a]
        edge = tris[line[tris]].reshape(-1, 2)
        edge = edge[np.argsort(y[edge].min(1))]
        pairs = np.sort(y[edge], axis=1)
        for run in np.split(edge, np.flatnonzero(pairs[1:, 0] != pairs[:-1, 1]) + 1):
            p = run.ravel()
            u, w = p[y[p].argmin()], p[y[p].argmax()]
            i, j, k = v[tris[0]]
            if np.dot(np.cross(j-i, k-i), np.cross(v[u]-v[a], v[w]-v[a])) < 0:
                u, w = w, u
            reduced.append((a, u, w))
    def areas(ix):
        a, b, d = v[ix].transpose(1, 0, 2)
        return np.linalg.norm(np.cross(b-a, d-a), axis=1).sum()
    assert np.isclose(areas(faces), areas(np.array(reduced)), rtol=1e-5)
    old_rod = ((x > 2.985) & (x < 3.05) & (abs(z) < 0.8))[t].all(1) & (np.ptp(y[t], axis=1) > 1.)
    keep = np.vstack((t[~(fan | old_rod)], reduced))
    slots = np.setdiff1d(faces.ravel(), keep.ravel())
    ao = np.fromfile(path.with_suffix(".ao"), "u1")[1:]
    assert len(ao) == len(v)
    slots = slots[np.argsort(-ao[slots].astype(int), kind="stable")]
    sides = {".hd.glb": 20, ".hd.lod1.glb": 14, ".hd.lod2.glb": 9, ".hd.lod.glb": 6}
    count = sides[path.name[path.name.index("."):]]
    added = []
    for h, centre in enumerate((-0.6919, -0.225, 0.2138, 0.6666)):
        ring = slots[2*h*count:2*(h+1)*count].reshape(2, count)
        theta = np.arange(count) * (2*np.pi/count)
        nx, nz = np.cos(theta), np.sin(theta)
        v[ring, 0] = 3.002 + 0.026 * nx
        v[ring, 1] = [[0.131], [2.38]]
        v[ring, 2] = centre + 0.026 * nz
        n[ring] = np.column_stack((nx, np.zeros_like(nx), nz))
        uv[ring, 0] = (156.24 - 42.35 * v[ring, 2]) / 288
        uv[ring, 1] = (286.0 - 42.25 * v[ring, 1]) / 288
        c[ring] = [255, 255, 255, METAL]
        for i in range(count):
            j = (i+1) % count
            a, b = ring[:, i]
            d, e = ring[:, j]
            added.extend(((a, b, d), (d, b, e)))
    added = np.array(added)
    a, b, d = v[added].transpose(1, 0, 2)
    assert (np.sum(np.cross(b-a, d-a)*n[added[:, 0]], axis=1) > 0).all()
    return np.vstack((keep, added)).astype(t.dtype)


def pieces(v, t):
    _, inverse = np.unique(v.round(5), axis=0, return_inverse=True)
    ids = split(inverse.ravel()[t])
    for label in np.unique(ids):
        k = np.unique(t[ids == label])
        low, high = v[k].min(0), v[k].max(0)
        yield k, (high + low) * 0.5, high - low


def profile(name, v, n, c, t):
    for k, (x, y, z), (w, h, d) in pieces(v, t):
        finish = None
        rgb = None
        if name.startswith("box_"):
            if x > 2.94 and w < 0.13 and h < 0.32 and d < 0.36 and abs(z) < 1.2:
                finish = METAL
                # Forge a taper on the forged lock knuckles and hinges.
                if w > 0.001 and 0.04 < d < 0.19 and 0.055 < h < 0.19:
                    front = np.clip((v[k, 0] - x) / w + 0.5, 0, 1)
                    v[k, 1] -= (v[k, 1] - y) * front * 0.14
                    v[k, 2] -= (v[k, 2] - z) * front * 0.16
        elif name == "blocks":
            if h > 0.01 and 0.25 < w < 0.4 and 0.25 < d < 0.4:
                # Cast-in stacking studs have draft so they release cleanly.
                tip = np.clip((v[k, 1] - y) / h + 0.5, 0, 1)
                v[k, 0] -= (v[k, 0] - x) * tip * 0.115
                v[k, 2] -= (v[k, 2] - z) * tip * 0.115
                rgb = [0.86, 0.855, 0.85]
        elif name == "gravel":
            finish = STONE
            if w < 0.4 and d < 0.4:
                phase = np.sin(54*x + 33*z)
                v[k, 1] *= 0.96 + 0.23 * phase
                v[k, 0] += v[k, 1] * 0.26 * np.cos(83*z)
                rgb = [0.90 + 0.09*phase, 0.89 + 0.09*phase, 0.87 + 0.10*phase]
        elif name == "timber":
            if w > 3 and h < 0.18:
                # Saw drift on the exposed ends of individual boards.
                phase = 53*y + 17*z
                v[k, 0] += 0.044*np.sin(phase) + 0.13*(v[k, 2]-z)*np.cos(phase)
                rgb = np.array([0.92, 0.90, 0.86]) + 0.075*np.sin(phase)
            elif w < 0.19 and d > 2 and h > 0.6:
                finish = METAL
                v[k, 0] -= (v[k, 0] - x) * 0.18
        elif name == "fence":
            if d > 1 and h < 0.2:
                finish = STONE
                v[k, 0] -= (v[k, 0] - x) * np.clip(v[k, 1]/0.145, 0, 1) * 0.16
            elif h > 1.8 and w < 0.14:
                finish = ENAMEL
            elif w > 1.75 and h < 0.025:
                v[k, 1] -= 0.009 * np.maximum(0, 1 - (2*(v[k, 0]-x)/w)**2)
        elif name == "framebay":
            if y < 0.1 and w > 0.48:
                finish = STONE
                height = np.clip(v[k, 1]/0.13, 0, 1)
                v[k, 0] -= (v[k, 0]-x)*height*0.055
                v[k, 2] -= (v[k, 2]-z)*height*0.055
            elif max(w, h, d) < 0.11:
                finish = METAL
            elif w > 2 and d > 3 and h < 0.11:
                finish = ENAMEL
        elif name == "pilewall":
            if z > 0.70 and w < 0.095 and h < 0.095:
                finish = METAL
                v[k, 0] = x + (v[k, 0]-x) * 1.17
                v[k, 1] = y + (v[k, 1]-y) * 1.17
            elif h > 7 and w > 7:
                finish = ENAMEL
        elif name == "vault":
            if y < 0.12 and d > 1:
                finish = RUST
            elif abs(x) > 0.88 and d > 0.36 and h < 0.10:
                finish = METAL
                v[k, 1] += (v[k, 1]-y) * 0.30
            elif abs(z) > 0.54 and 0.27 < w < 0.31:
                finish = METAL
                v[k, 0] -= (v[k, 0]-x) * 0.09
            elif abs(z) > 0.54 and w < 0.17:
                finish = METAL
        if finish is not None and (c[k, 3] == 255).all():
            c[k, 3] = finish
        if rgb is not None:
            c[k, :3] = np.rint(c[k, :3] * rgb)


def bake(path, target):
    import json
    import struct
    name = path.name.split(".")[0]
    doc, data, raw = read(path)
    pr, = doc["meshes"][0]["primitives"]
    attrs = pr["attributes"]
    v, n, uv, c = [get(doc, data, attrs[a]) for a in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    t = get(doc, data, pr["indices"]).reshape(-1, 3)
    original = v.copy()
    low, high = v.min(0), v.max(0)
    profile(name, v, n, c, t)
    np.clip(v, low, high, out=v)
    fixed = (original == low) | (original == high)
    v[fixed] = original[fixed]
    def areas(pos):
        a, b, d = pos[t].transpose(1,0,2)
        return np.cross(b-a,d-a)
    pre = areas(original)
    bad = (np.sum(pre * areas(v), axis=1) < 0.25 * np.sum(pre**2, axis=1))
    if bad.any():
        for k, _, _ in pieces(original, t):
            if np.isin(t[bad], k).any():
                v[k] = original[k]
        assert (np.sum(pre * areas(v), axis=1) >= 0.25 * np.sum(pre**2, axis=1)).all()
    out = t
    if name.startswith("box_"):
        out = cargo(path, v, n, uv, c, t)
        assert len(out) <= len(t)
        t[:len(out)] = out
        ac = doc["accessors"][pr["indices"]]
        ac["count"] = 3 * len(out)
        # Unused bytes in the old view are retained to keep all offsets stable.
        encoded = json.dumps(doc, separators=(",", ":")).encode()
        length = struct.unpack_from("<I", raw, 12)[0]
        assert len(encoded) <= length
        raw[20:20+length] = encoded.ljust(length)
    assert np.array_equal(low, v.min(0)) and np.array_equal(high, v.max(0)), (low,high,v.min(0),v.max(0))
    assert not np.ptp(c[out, 3], axis=1).any()
    if raw != path.read_bytes():
        target.write_bytes(raw)
        print(path.name, len(t), len(out), np.any(v != original, axis=1).sum(), (c[:, 3] != 255).sum())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    args = parser.parse_args()
    if args.src.resolve() == args.dst.resolve():
        parser.error("Stage in a separate folder")
    args.dst.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        for path in sorted(args.src.glob(name+".hd*.glb")):
            bake(path, args.dst / path.name)
