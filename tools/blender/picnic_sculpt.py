"""Sculpt and project the plank tops of the fitted Forest table.

Pass the fitted table from camp_fittings.py, a staged GLB and an offline
master GLB. Run this last. The runtime vertex, UV, AO and index data stay fixed.
"""

import argparse
import io
from pathlib import Path

import numpy as np
from PIL import Image

from alpine_frontier_relief import decode, encode, buf, get, texture


def cut(i, x, z, color, bolts):
    """Carve in metres on the plank, independent of its orientation in the atlas."""
    rng = np.random.default_rng(917 + 307 * i)
    end = np.minimum(x - x.min(), x.max() - x)
    side = np.minimum(z - z.min(), z.max() - z)
    edge = np.minimum(end, side)
    s = z - z.mean()
    # Follow the existing dark latewood, with separate longer growth lines
    # deflected around a buried knot. Leave the central board less marked.
    seed = rng.uniform(-0.58, 0.56)
    knot = np.hypot(0.57 * (x - seed), s - rng.uniform(-0.06, 0.06))
    path = s + 0.003 * np.sin(7 * x + i) + 0.013 * np.exp(-knot * 20)
    grain = np.sin(385 * path + 1.4 * np.sin(147 * path + 0.8 * x))
    fiber = (color.mean(2) - color.mean()) / 105
    h = 0.0008 * fiber + 0.00039 * grain
    h += 0.00047 * np.sin(810 * path + np.sin(13 * x))
    h -= 0.0038 * np.exp(-((knot / 0.012) ** 2))
    h -= 0.0014 * np.exp(-(((knot - 0.019) / 0.003) ** 2))
    patina = np.ones_like(x) - 0.40 * np.exp(-((knot / 0.013) ** 2))
    # A small lip of displaced wood and iron oxide below each carriage head.
    for bx, bz in bolts:
        r = np.hypot(x - bx, z - bz)
        h -= 0.0042 * np.exp(-((r / 0.025) ** 4))
        h += 0.0010 * np.exp(-(((r - 0.029) / 0.005) ** 2))
        patina -= 0.41 * np.exp(-((r / 0.035) ** 2))
        patina -= 0.16 * np.exp(-(((r - 0.024) / 0.0035) ** 2))
    # Tapered checks open at the ends. Each branches off the grain and dies
    # away before the unsupported portion of the board.
    for sign in (-1, 1):
        for _ in range(rng.integers(1, 4)):
            run = x - x.min() if sign < 0 else x.max() - x
            length = rng.uniform(0.13, 0.49)
            fade = np.clip(1 - run / length, 0, 1)
            line = path - rng.uniform(-0.081, 0.081) + 0.0009 * np.sin(87 * x + 18 * s)
            fissure = np.exp(-((line / (0.0015 + 0.003 * fade)) ** 2)) * fade**0.52
            h -= 0.008 * fissure
            patina -= 0.66 * fissure
        for _ in range(3):
            w = rng.uniform(0.014, 0.052)
            zn = (z - z.min()) if sign < 0 else (z.max() - z)
            chip = np.exp(-(((x - rng.uniform(-1, 1)) / w) ** 4)) * np.clip(1 - zn / 0.015, 0, 1)
            h -= chip * 0.007
            patina -= 0.27 * chip
    h -= 0.0023 * np.exp(-edge / 0.005)
    patina -= 0.28 * np.exp(-edge / 0.011)
    # Keep the boundary welded to the rolled edges of the actual plank.
    h *= np.clip(edge / 0.004, 0, 1)
    return h, np.clip(patina, 0.29, 1.0)


def save_sculpt(path, vs, fs):
    pos = np.concatenate(vs).astype("<f4")
    idx = np.concatenate(fs).astype("<u4")
    doc = dict(
        asset=dict(version="2.0"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(mesh=0)],
        meshes=[dict(name="Forest picnic table", primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
        buffers=[dict(byteLength=pos.nbytes + idx.nbytes)],
        bufferViews=[dict(buffer=0), dict(buffer=0)],
        accessors=[
            dict(
                bufferView=0,
                type="VEC3",
                componentType=5126,
                count=len(pos),
                min=pos.min(0).tolist(),
                max=pos.max(0).tolist(),
            ),
            dict(bufferView=1, type="SCALAR", componentType=5125, count=idx.size),
        ],
    )
    path.write_bytes(encode(doc, [pos.tobytes(), idx.tobytes()]))
    print("Source triangles", len(idx))


def generate(src, dst, master):
    doc, data = decode(src.read_bytes())
    chunks = [buf(i, doc, data) for i in range(len(doc["bufferViews"]))]
    pr = doc["meshes"][0]["primitives"][0]
    attrs = pr["attributes"]
    p, n, uv = [get(attrs[k], doc, data) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
    tri = get(pr["indices"], doc, data).reshape(-1, 3)
    assert len(p) == 1002 and len(tri) == 844
    base = np.array(texture(doc, data, 0).convert("RGB"))
    assert base.shape == (1024, 1024, 3)
    normal = np.array(texture(doc, data, 1).convert("RGB").resize((1024, 1024), Image.Resampling.BICUBIC))
    vs, fs = [p], []
    keep = np.ones(len(tri), bool)
    for i in range(5):
        face = np.arange(60 * i, 60 * i + 44)
        upper = face[(n[tri[face], 1] > 0.99).all(1)]
        assert len(upper) == 2
        keep[upper] = False
        # Replace each pair of flat top triangles with a relief surface. The
        # chart axis may point in either direction along the longer edge.
        vertex = np.unique(tri[upper])
        chart = 1024 * uv[vertex]
        a, b = np.rint(chart.min(0)).astype(int)
        r, t = np.rint(chart.max(0)).astype(int)
        rows, cols = t - b, r - a
        if i == 1:
            assert rows > cols
        else:
            assert rows < cols
        corners = [p[vertex[np.argmin(np.linalg.norm(chart - q, axis=1))]] for q in [(a, b), (r, b), (a, t)]]
        org, du, dv = corners[0], corners[1] - corners[0], corners[2] - corners[0]
        u, v = np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows))
        xyz = org + u[..., None] * du + v[..., None] * dv
        color = base[b:t, a:r].astype(float)
        bolts = p[[58 * i + 48, 58 * i + 57]][:, [0, 2]]
        z, shade = cut(i, xyz[..., 0], xyz[..., 2], color, bolts)
        xyz[..., 1] += z
        grid = np.arange(rows * cols).reshape(rows, cols) + sum(len(x) for x in vs)
        tl, tr, bl, br = [q.ravel() for q in (grid[:-1, :-1], grid[:-1, 1:], grid[1:, :-1], grid[1:, 1:])]
        facets = np.vstack((np.stack((tl, tr, br), 1), np.stack((tl, br, bl), 1)))
        if np.cross(du, dv)[1] < 0:
            facets = facets[:, ::-1]
        vs.append(xyz.reshape(-1, 3))
        fs.append(facets)
        # Project the actual displaced vertices back onto their original UV
        # chart. Slopes are in metres per metre and use image-row V.
        dy, dx = np.gradient(xyz[..., 1], np.linalg.norm(dv) / (rows - 1), np.linalg.norm(du) / (cols - 1))
        norm = np.stack((-dx, -dy, np.ones_like(dx)), -1)
        norm[..., :2] = np.clip(norm[..., :2], -0.84, 0.84)
        norm /= np.linalg.norm(norm, axis=2, keepdims=True)
        normal[b:t, a:r] = np.rint(127.5 + 127.5 * norm)
        base[b:t, a:r] = np.rint(color * shade[..., None])
    fs.append(tri[keep])
    save_sculpt(master, vs, fs)
    for k, (image, q) in enumerate(((base, 94), (normal, 83))):
        stream = io.BytesIO()
        Image.fromarray(image).save(stream, "JPEG", quality=q, subsampling=0)
        chunks[doc["images"][k]["bufferView"]] = stream.getvalue()
    new = encode(doc, chunks)
    hdr, payload = decode(new)
    assert all(buf(a["bufferView"], hdr, payload) == buf(a["bufferView"], doc, data) for a in doc["accessors"])
    dst.write_bytes(new)
    print("Runtime", len(tri), "triangles, byte growth", len(new) - src.stat().st_size)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "staging", "master"):
        ap.add_argument(key, type=Path)
    args = ap.parse_args()
    assert len({p.resolve() for p in vars(args).values()}) == 3
    generate(args.source, args.staging, args.master)
