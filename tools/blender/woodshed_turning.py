"""Build the Forest woodpile from a turned source and four radial samples.

Run after forest_cast and camp_industry_finishes. Pass the source Forest
folder and a staging directory. --master writes the dense sculpt separately,
outside the runtime kit. Regenerate the four AO sidecars from the new meshes.
"""

import argparse
import io
from pathlib import Path

import numpy as np
from PIL import Image

from alpine_frontier_relief import buf, decode, encode, get, put, texture

# Original topology, front sides, buried sides. The last level uses only faces.
TIERS = {"": (10, 21, 7), ".lod1": (9, 18, 8), ".lod2": (8, 16, 7), ".lod": (5, 9, 0)}
TAU = 2 * np.pi


def timber():
    rng = np.random.default_rng(572)
    for left, right in ((-2.21, -0.11), (0.19, 2.235)):
        pitch = (right - left) / 5
        below = []
        for row, count in enumerate((5, 4, 3, 2)):
            current = []
            for col in range(count):
                rad = pitch * rng.uniform(0.469, 0.512)
                if row == 0:
                    cx = left + (col + 0.5) * pitch
                    cy = 0.918 + rad
                else:
                    # Seat each log on both of its supports. Intersect the two
                    # support circles so smaller logs nest deeper in the stack.
                    x0, y0, r0 = below[col]
                    x1, y1, r1 = below[col + 1]
                    u, v = x1 - x0, y1 - y0
                    dist = np.hypot(u, v)
                    r0 += rad - 0.003
                    r1 += rad - 0.003
                    run = (r0 * r0 - r1 * r1 + dist * dist) / (2 * dist)
                    rise = np.sqrt(r0 * r0 - run * run)
                    cx = x0 + (run * u - rise * v) / dist
                    cy = y0 + (run * v + rise * u) / dist
                current.append((cx, cy, rad))
                cut = rng.uniform(1.125, 1.31)
                yield (
                    cx,
                    cy,
                    cut,
                    rad,
                    rng.uniform(0, TAU),
                    int(rng.integers(8)),
                    rng.uniform(0.55, 0.75),
                    rng.uniform(-0.067, 0.067),
                )
            below = current


def rings(x, y, tile):
    # Radial growth with eccentric heartwood, fine saw chatter and broken bark.
    t = np.arctan2(y, x)
    phase = tile * 2.39996
    r = np.hypot(x + 0.07 * np.cos(phase), y + 0.1 * np.sin(phase))
    year = r * (11 + tile % 4) + 0.11 * np.sin(r * 18) + 0.055 * np.cos(5 * t + phase)
    growth = (0.5 + 0.5 * np.cos(TAU * year)) ** 3
    edge = np.hypot(x, y) + 0.012 * np.cos(6 * t + phase)
    bark = np.clip((edge - 0.785) / 0.05, 0, 1)
    ridge = np.sin(24 * t + np.sin(r * 26)) + 0.46 * np.sin(53 * t + phase)
    return (
        (-0.003 * growth + 0.0009 * np.sin(109 * x + 9 * y)) * (1 - bark)
        + bark * (0.006 * ridge - 0.012)
        - 0.034 * np.clip((edge - 0.939) / 0.06, 0, 1) ** 2
    )


def shape(params, theta, depth=0):
    cx, cy, z, rad, phase, tile, age, lean = params
    angle = theta + phase
    x, y = np.cos(angle), np.sin(angle)
    # The wane is shared by every resolution, including the far stack.
    scale = 1 + 0.018 * np.sin(3 * theta + phase) + 0.011 * np.cos(5 * theta - phase)
    scale += 0.008 * np.cos(13 * theta + depth * 2) + 0.006 * np.sin(27 * theta + depth)
    point = np.array(
        [cx + rad * scale * x, cy + rad * scale * y, (z + lean * x * rad) * (1 - depth) + 0.761 * depth]
    )
    return (
        point,
        np.array([x, y, 0.0]),
        np.array([8.5 + 17 * tile + 8.11 * np.cos(theta), 247.5 + 8.11 * np.sin(theta)]) / 256,
    )


def sculpt(out):
    # Cross-sections all the way down the bark and across the end grain.
    sections, steps, radius_steps = 168, 16, 56
    positions, faces = [], []
    angle = np.arange(sections) * TAU / sections
    for log in timber():
        cx, cy, z, rad, phase, tile, age, lean = log
        center = np.array([cx, cy, z])
        begin = len(positions)
        positions.append(center)
        outer = np.array([shape(log, t)[0] for t in angle])
        for layer in range(1, steps + radius_steps + 1):
            if layer <= radius_steps:
                r = layer / radius_steps
                v = center + (outer - center) * r
                v[:, 2] += rad * rings(r * np.cos(angle), r * np.sin(angle), tile)
            else:
                v = [shape(log, t, (layer - radius_steps) / steps)[0] for t in angle]
            base = len(positions)
            positions.extend(v)
            for i in range(sections):
                a, b = base + i, base + (i + 1) % sections
                if layer == 1:
                    faces.append((begin, a, b))
                else:
                    faces.extend(((a - sections, a, b), (a - sections, b, b - sections)))
    vs = np.asarray(positions, "<f4")
    fs = np.asarray(faces, "<u4")
    data = vs.tobytes() + fs.tobytes()
    doc = dict(
        asset=dict(version="2.0"),
        scene=0,
        scenes=[dict(nodes=[0])],
        nodes=[dict(mesh=0)],
        meshes=[dict(name="Turned timber", primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
        buffers=[dict(byteLength=len(data))],
        bufferViews=[
            dict(buffer=0, byteLength=vs.nbytes),
            dict(buffer=0, byteOffset=vs.nbytes, byteLength=fs.nbytes),
        ],
        accessors=[
            dict(
                bufferView=0,
                type="VEC3",
                componentType=5126,
                count=len(vs),
                min=vs.min(0).tolist(),
                max=vs.max(0).tolist(),
            ),
            dict(bufferView=1, type="SCALAR", componentType=5125, count=fs.size),
        ],
    )
    out.write_bytes(encode(doc, [vs.tobytes(), fs.tobytes()]))
    print("Master woodpile", len(fs), "triangles")


def layer(doc, data, chunks):
    # Sample the sculpt on each individual growth-ring tile. Work in tangent
    # space so the bark shoulder catches a different highlight as the sun moves.
    m = doc["materials"][0]
    src = doc["textures"][m["normalTexture"]["index"]]["source"]
    im = np.array(texture(doc, data, src).convert("RGB"))
    assert im.shape == (512, 512, 3)
    y, x = (np.indices((34, 34)) - 16.5) / 16.22
    for k in range(8):
        h = rings(x, y, k)
        dy, dx = np.gradient(h * 11)
        patch = im[-34:, 34 * k : 34 * (k + 1)]
        n = (patch.astype(float) - 127.5) / 127.5
        n[..., 0] -= dx
        n[..., 1] -= dy
        patch[:] = np.rint(127.5 + 127.5 * n / np.linalg.norm(n, axis=2, keepdims=True))
    out = io.BytesIO()
    Image.fromarray(im).save(out, "JPEG", quality=87, subsampling=0)
    chunks[doc["images"][src]["bufferView"]] = out.getvalue()


def rebuild(src, dst, tier):
    old, front, rear = TIERS[tier]
    doc, data = decode(src.read_bytes())
    chunks = [buf(i, doc, data) for i in range(len(doc["bufferViews"]))]
    pr = doc["meshes"][0]["primitives"][0]
    attr = pr["attributes"]
    keys = [attr[k] for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    arrays = [get(i, doc, data) for i in keys]
    p, n, uv, c = arrays
    triangles = get(pr["indices"], doc, data).reshape(-1, 3)
    caps = np.where((uv[:, 0] < 136 / 256) & (uv[:, 1] > 239 / 256))[0]
    assert len(caps) == 44 * (old + 2)
    delete = np.zeros(len(p), bool)
    for i in caps[:: old + 2]:
        delete[i : i + old + 2 + (2 * old + 2 if rear else 0)] = True
    assert not np.ptp(delete[triangles].astype(int), axis=1).any()
    keep = ~delete
    mapping = np.cumsum(keep) - 1
    faces = mapping[triangles[keep[triangles[:, 0]]]].tolist()
    # Taper the occluding board behind the two upper courses.
    backing = np.isclose(p[:, 2], 0.775) & np.isclose(p[:, 1], 2.26)
    p[backing, 1] = 2.268
    p[backing, 0] += np.where(abs(p[backing, 0]) > 1, -0.68, 0.68) * np.sign(p[backing, 0])
    rows = [list(v[keep]) for v in arrays]

    def add(xyz, normal, chart, color):
        for row, value in zip(rows, (xyz, normal, chart, color)):
            row.append(value)

    for log in timber():
        start = len(rows[0])
        cx, cy, z, rad, phase, tile, age, lean = log
        for i in range(front):
            xyz, norm, chart = shape(log, i * TAU / front)
            normal = np.array([-lean, 0, 1]) + 0.097 * norm
            add(xyz, normal / np.linalg.norm(normal), chart, [round(q * age) for q in (235, 238, 239)] + [250])
        # Zig-zag triangulation keeps the aspect ratio reasonable without a
        # fan centre, freeing two triangles for each exposed silhouette.
        a, b = start, start + front - 1
        while b - a > 1:
            faces.append((a, a + 1, b))
            a += 1
            if b - a > 1:
                faces.append((a, b - 1, b))
                b -= 1
        if not rear:
            continue
        a = len(rows[0])
        for depth, count in enumerate((front, rear)):
            for i in range(count + 1):
                xyz, normal, _ = shape(log, i * TAU / count, depth)
                chart = np.array([230.5 + 24.75 * depth, 126.5 + 7.5 * i / count]) / 256
                add(xyz, normal, chart, [147, 145, 144, 250])
        b = a + front + 1
        i = j = 0
        while i < front or j < rear:
            if (i + 1) * rear <= (j + 1) * front:
                faces.append((a + i, b + j, a + i + 1))
                i += 1
            else:
                faces.append((a + i, b + j, b + j + 1))
                j += 1
    assert len(faces) <= len(triangles)
    for k, v, oldarray in zip(keys, rows, arrays):
        put(doc, chunks, k, np.asarray(v, dtype=oldarray.dtype))
    put(doc, chunks, pr["indices"], np.asarray(faces, dtype=triangles.dtype).reshape(-1, 1))
    if tier == "":
        layer(doc, data, chunks)
    mesh = np.array(rows[0])[np.array(faces)]
    norm = np.array(rows[1])[np.array(faces)].mean(1)
    cross = np.cross(mesh[:, 1] - mesh[:, 0], mesh[:, 2] - mesh[:, 0])
    assert np.all(np.sum((cross * norm)[-28 * (front - 2 + (front + rear if rear else 0)) :], axis=1) > 0)
    assert np.allclose(mesh.min((0, 1)), p.min(0)) and np.allclose(mesh.max((0, 1)), p.max(0))
    dst.write_bytes(encode(doc, chunks))
    print(src.name, len(triangles), len(faces), len(p), len(rows[0]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("staging", type=Path)
    ap.add_argument("--master", type=Path)
    opt = ap.parse_args()
    assert opt.source.resolve() != opt.staging.resolve()
    opt.staging.mkdir(parents=True, exist_ok=True)
    for tier in TIERS:
        name = "woodshed.hd" + tier + ".glb"
        rebuild(opt.source / name, opt.staging / name, tier)
    if opt.master:
        sculpt(opt.master)
