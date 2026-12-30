"""Forest picnic set. Run on the textured kit after forest_cast.py.

Keep the original footprint. Trade two lower chamfers per plank for actual
forged carriage heads, maintain the seating clearance and soften the molded
corners of the cooler. Re-bake AO for the two full-resolution models.
"""

from pathlib import Path
import argparse

import numpy as np

from alpine_frontier_relief import buf, decode, encode, get, put


def picnic(p, n, uv, c, tri):
    assert (len(p), len(tri)) == (972, 844)
    assert tri[:300].max() == 259 and tri[300:].min() == 260
    rows = [[], [], [], []]
    faces = []
    arrays = p, n, uv, c

    def add(x, normal, chart, color):
        for a, b in zip(rows, (x, normal, chart, color)):
            a.append(b)

    for i in range(5):
        start = len(rows[0])
        s = 52 * i
        mid = (p[s + 9, 2] + p[s + 13, 2]) / 2
        # Keep the highest bolt at the former tabletop height.
        top = p[s + 11, 1] - 0.011
        weather = (0.59, 0.69, 0.63, 0.55, 0.65)[i]
        cut = [0.0, 0.027, 0.009, 0.016, 0.002][i]
        for k in range(6):
            for a in [0, 1, 2, 3, 4, 5, 8] if k < 4 else range(6):
                index = s + (k * 9 if k < 4 else 36 + (k - 4) * 8) + a
                x, y, z = p[index]
                x -= np.sign(x) * (cut if x < 0 else 0.027 - cut)
                z = mid + (z - mid) * 0.965
                y -= 0.011 if a in (1, 2, 3, 4) else 0.015
                tint = weather * (0.81 if k >= 4 else 1.0)
                normal = n[index].copy()
                if k < 4 and a in (0, 5, 8):
                    normal[1] = -0.40
                    normal /= np.linalg.norm(normal)
                add([x, y, z], normal, uv[index], [round(q * tint) for q in (238, 232, 229)] + [250])
        for ring in range(3):
            for a in range(start + ring * 7, start + ring * 7 + 6):
                faces.extend(((a + 7, a + 8, a + 1), (a + 7, a + 1, a)))
        for cap in (start + 28, start + 34):
            for k in range(1, 5):
                face = (cap, cap + k, cap + k + 1)
                faces.append(face if cap == start + 28 else face[::-1])
        # Eight-sided dome. The same iron swatch drives the old leg hardware.
        for sign in (-1, 1):
            head = len(rows[0])
            for k in range(9):
                angle = k * np.pi / 4
                u, v = (np.cos(angle), np.sin(angle)) if k < 8 else (0.0, 0.0)
                x = sign * (0.777 + 0.004 * np.sin(7 * i + sign)) + 0.021 * u
                add(
                    [x, top + (0.011 if k == 8 else -0.0006), mid + 0.021 * v],
                    [0.75 * u, np.sqrt(1 - 0.75**2) if k < 8 else 1.0, 0.75 * v],
                    [0.541 + 0.006 * u, 0.080 + 0.006 * v],
                    [220, 225, 229, 254],
                )
            for k in range(8):
                faces.append((head + 8, head + (k + 1) % 8, head + k))
    assert len(faces) == 300
    faces.extend(tri[300:].astype(int) - 260 + len(rows[0]))
    # Tanned log seats, darker end grain and a continuous splash stain at
    # ground level. Keep the old metal studs out of the timber stain.
    for i in range(260, len(p)):
        x, y, z = p[i]
        is_metal = (abs(x) > 0.855 and abs(z) < 0.5 and y > 0.30) or (
            abs(z) > 0.895 and abs(x) < 0.84 and abs(x) > 0.75 and i < 686
        )
        tone = 0.71 if i < 704 else (0.56 if abs(x) > 1.07 else 0.635)
        tone *= 0.73 + 0.27 * np.clip(y / 0.23, 0, 1)
        rgb = [round(q * tone) for q in (242, 228, 215)]
        add(p[i], n[i], uv[i], ([210, 215, 220] if is_metal else rgb) + [250])
    out = [np.asarray(v, dtype=a.dtype) for v, a in zip(rows, arrays)]
    return (*out, np.array(faces, dtype=tri.dtype))


def cooler(p, n, uv, c, tri):
    assert (len(p), len(tri)) == (820, 770)
    # The injection mould has three facets per quarter turn. Replace the
    # broad flat diagonal with equal-angle stations and radial corner normals.
    original = p.copy()
    for start in range(0, 576, 9):
        for off in [0, 4]:
            idx = np.arange(start + off, start + off + 4)
            a, b = p[idx[0]].copy(), p[idx[-1]].copy()
            if abs(a[1] - b[1]) > 1e-5:
                continue
            d = (b - a)[[0, 2]]
            along_x = abs(p[idx[0], 0]) < abs(p[idx[-1], 0])
            t = np.linspace(0, np.pi / 2, 4)
            u, v = np.sin(t), 1 - np.cos(t)
            if not along_x:
                u, v = v, u
            p[idx, 0] = a[0] + d[0] * u
            p[idx, 2] = a[2] + d[1] * v
            for k in idx[1:3]:
                normal = n[k]
                r = np.linalg.norm(normal[[0, 2]])
                angle = t[k - idx[0]]
                normal[0] = np.sign(normal[0]) * r * (np.sin(angle) if along_x else np.cos(angle))
                normal[2] = np.sign(normal[2]) * r * (np.cos(angle) if along_x else np.sin(angle))
    for k in range(576, 592):
        nearest = np.argmin(np.linalg.norm(original[:576] - original[k], axis=1))
        assert np.allclose(original[nearest], original[k])
        p[k] = p[nearest]
    # Roll the top into a recessed tray and taper the body into its kick plate.
    p[:180, 0] *= 1 - 0.045 * np.clip(1 - p[:180, 1] / 0.39, 0, 1)
    p[:180, 2] *= 1 - 0.046 * np.clip(1 - p[:180, 1] / 0.39, 0, 1)
    for i in range(288, 592):
        if 0.526 < p[i, 1] < 0.530:
            p[i, 1] -= 0.013
    c[:180, :3] = np.rint(np.clip(0.51 + p[:180, 1, None] * 0.56, 0, 0.71) * [240, 223, 214])
    c[180:288, :3] = [125, 129, 133]
    c[288:576, :3] = [145, 149, 157]
    c[576:592, :3] = [125, 130, 137]
    c[592:644, :3] = [176, 180, 183]
    c[592:644, 3] = 252
    c[644:, :3] = [183, 188, 192]
    return p, n, uv, c, tri


def bake(src, dst, shape):
    doc, data = decode(src.read_bytes())
    chunks = [buf(i, doc, data) for i in range(len(doc["bufferViews"]))]
    pr = doc["meshes"][0]["primitives"][0]
    keys = [pr["attributes"][k] for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    arrays = [get(k, doc, data) for k in keys]
    tri = get(pr["indices"], doc, data).reshape(-1, 3)
    lo, hi = arrays[0].min(0), arrays[0].max(0)
    p, n, uv, c, faces = shape(*arrays, tri)
    assert np.allclose(p.min(0), lo) and np.allclose(p.max(0), hi)
    assert len(faces) <= len(tri) and np.ptp(c[faces, 3], axis=1).max() == 0
    xyz = p[faces]
    areas = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    assert (np.linalg.norm(areas, axis=1) > 1e-10).all()
    agreement = (areas * n[faces].mean(1)).sum(1)
    assert (agreement > 0).all(), np.where(agreement <= 0)
    for k, v in zip(keys, (p, n, uv, c)):
        put(doc, chunks, k, v)
    put(doc, chunks, pr["indices"], faces.reshape(-1, 1))
    dst.write_bytes(encode(doc, chunks))
    print(src.name, len(p), len(faces))
    # The reduced meshes keep their original charts. Transfer the calibrated
    # colour by both position and chart so the lid stays separate from its seal.
    for lod in src.parent.glob(src.name[:-4] + ".lod*.glb"):
        raw = bytearray(lod.read_bytes())
        low, body = decode(raw)
        fields = low["meshes"][0]["primitives"][0]["attributes"]
        points = get(fields["POSITION"], low, body)
        chart = get(fields["TEXCOORD_0"], low, body)
        ac = low["accessors"][fields["COLOR_0"]]
        view = low["bufferViews"][ac["bufferView"]]
        assert ac["componentType"] == 5121 and ac["type"] == "VEC4"
        assert view.get("byteStride", 4) == 4 and "min" not in ac
        offset = len(raw) - len(body) + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
        color = np.ndarray((len(points), 4), np.uint8, buffer=raw, offset=offset)
        assert (color == 255).all()
        for start in range(0, len(points), 96):
            stop = start + 96
            d2 = ((points[start:stop, None, :] - p) ** 2).sum(2)
            d2 += 0.6 * ((chart[start:stop, None, :] - uv) ** 2).sum(2)
            color[start:stop, :3] = c[d2.argmin(axis=1), :3]
        (dst.parent / lod.name).write_bytes(raw)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    opt = ap.parse_args()
    assert opt.source.resolve() != opt.output.resolve()
    opt.output.mkdir(exist_ok=True, parents=True)
    for name, shape in [("table.hd.glb", picnic), ("cooler.hd.glb", cooler)]:
        bake(opt.source / name, opt.output / name, shape)
