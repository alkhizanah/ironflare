"""Bake Volcano HD normal maps from the original Ironflare atlases.

Run python tools/blender/volcano_relief.py SOURCE_DIRECTORY OUTPUT_DIRECTORY.
Dependencies: NumPy and Pillow. Inputs are Volcano HD assets after the 30 Dec
atlas revision. columns_a and crust_a require their original artist normal
maps, before the relief bake. Any subset of this kit can be generated. The geometry,
first texture, vertex AO and all existing material parameters are preserved.
All height fields are measured in source texels with +V pointing down.
"""

import argparse
import hashlib
import io
import json
import struct
from pathlib import Path as P

import numpy as np
from PIL import Image, ImageDraw

# Chart indices refer to these specific source UV and index buffers.
LAYOUTS = {
    "cableway": "91103e6e78fe574d",
    "columns_a": "e10675510ccfdd29",
    "columns_b": "d415f35fc523d111",
    "crust_a": "93ae06b5ec3f027e",
    "crust_b": "1bdf93f1636380d4",
    "dome": "314d54c7cdcc667c",
    "pipe_turn": "b53848766aa53229",
    "separators": "3544667340b0c342",
    "stack_a": "fd8c90196a9d9c88",
    "stack_b": "6df782b6272ac03a",
    "steps": "8063afb041c1fe23",
    "cooling": "d434b36758405d90",
    "pipe_gate": "1b685b7888755908",
    "pipe_run": "484f243fbff1cc23",
    "silencer": "2500f112debbb132",
    "well": "96d98eb8a91d7a20",
}
ARTIST_NORMALS = {"columns_a": "f5122e5cc87751a0", "crust_a": "c35f69b00f0dc912"}


def load(p):
    d = p.read_bytes()
    n = struct.unpack_from("<I", d, 12)[0]
    j = json.loads(d[20 : 20 + n])
    b = d[n + 28 :]
    chunks = [b[v.get("byteOffset", 0) :][: v["byteLength"]] for v in j["bufferViews"]]
    pos, norm, uv, col, tri = [
        np.frombuffer(
            chunks[a["bufferView"]], dtype={5126: "<f4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
        ).reshape(a["count"], -1)
        for a in j["accessors"]
    ]
    img = Image.open(io.BytesIO(chunks[j["images"][0]["bufferView"]]))
    return j, chunks, pos, norm, uv, col, tri.reshape(-1, 3), img


def groups(uv, tri):
    lookup = {}
    uids = []
    for p in uv:
        k = tuple((p * 1e6).round().astype(int))
        if k not in lookup:
            lookup[k] = len(lookup)
        uids.append(lookup[k])
    ids = np.array(uids)
    conn = np.arange(len(lookup))
    for t in tri:
        g = conn[ids[t]]
        a = g.min()
        for v in g:
            if v != a:
                conn[conn == v] = a
    return [np.where(conn[ids] == v)[0] for v in np.unique(conn)]


def save(path, j, out):
    data = bytearray()
    for v, d in zip(j["bufferViews"], out):
        data += b"\0" * (-len(data) % 4)
        v["byteOffset"] = len(data)
        v["byteLength"] = len(d)
        data += d
    j["buffers"][0]["byteLength"] = len(data)
    data += b"\0" * (-len(data) % 4)
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    final = (
        struct.pack("<4sIII4s", b"glTF", 2, len(js) + len(data) + 28, len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(final)


def ramp(d):
    return np.clip(d, 0, 1)


def face(d, a, b):
    return ramp((b - np.abs(d)) / (b - a))


def period(x, p):
    return x % p - p * 0.5


def nut(x, y, r):
    s = np.maximum(abs(y), 0.8660254 * abs(x) + 0.5 * abs(y)) / r
    d = np.hypot(x, y) / r
    return r * (0.20 * face(d, 1.26, 1.58) + 0.49 * face(s, 0.68, 1.01) - 0.17 * face(s, 0.13, 0.39))


def lip(x):
    return 1.7 * face(x, 1, 5) - 0.65 * face(abs(x) - 6, 0.35, 2)


def lap(x):
    return 1.42 * face(x, 4, 7) - 1.27 * face(x, 0.3, 2.1)


def cast(x, y, w, h):
    n = max(2, round(w / 250))
    p = w / n
    tx = abs(period(x, p))
    ty = abs(y - h * 0.5)
    r = np.hypot(tx - 0.33 * p, ty - 0.31 * h)
    return (
        -0.92 * face(p * 0.5 - tx, 0.5, 2.8)
        - 2.0 * face(r, 3.2, 6)
        + 0.6 * face(r - 6, 0, 2)
        - 1.9 * face(h * 0.5 - ty, 1, 5.4)
    )


def jacket(x, y, w, h):
    s = period(x, w / max(2, round(w / 250)))
    j = y - 0.29 * h
    return (
        lap(s)
        + 1.12 * face(j, 6, 9)
        - 0.96 * face(j + 4, 0.3, 2.3)
        + nut(period(x, w / round(w / 52)), j - 1, 3.6)
    )


def strap(x, y, w, h):
    m = abs(y - h * 0.5)
    return lip(h * 0.5 - m - 5) + nut(period(x, w / max(8, round(w / 57))), m, 5.3)


def silo_band(x, y, w, h):
    m = abs(y - h * 0.5)
    return 0.8 * lip(h * 0.5 - m - 4) + nut(period(x - 31.5 + w / 16, w / 8), m, 5.8)


def gate_band(x, y, w, h):
    m = abs(y - h * 0.5)
    return (
        0.8 * lip(h * 0.5 - m - 3) + nut(period(x + w / 24, w / 12), m - 26, 5.4) - 1.4 * face(m, 0.7, 3.8)
    )


def drum(x, y, w, h):
    m = abs(y - h * 0.5)
    return 0.68 * lip(h * 0.5 - m - 5) + nut(period(x, w / 8), m, 4.2)


def footing(x, y, w, h):
    return nut(abs(x - w / 2) - w * 0.415, abs(y - h / 2) - h * 0.30, 8) + lip(
        np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) - 6
    )


def folded(x, y, w, h):
    p = w / round(w / 26)
    s = period(x, p)
    return (
        1.86 * face(s, 2, 6.5)
        - 0.91 * face(p * 0.5 - abs(s), 0.21, 2)
        + nut(period(x, 4 * p), abs(y - 0.5 * h) - (0.5 * h - 14), 3.5)
    )


def blade(x, y, w, h):
    return lip(y - 6) + 1.14 * face(y - h + 7, 1, 5) + nut(period(x, w / 5), y - 17, 3.7)


def reel(x, y, w, h):
    dx = x - w * 0.5
    dy = y - h * 0.5
    rad = np.hypot(dx, dy)
    wire = face(period(x - 206.5 + 6.1, 12.2), 0.3, 1.9)
    bars = face(period(y - 206.5 + 22.45, 44.9), 0.9, 2.5)
    return (
        0.72 * lip(rad - w * 0.479)
        + (0.65 * wire + 1.21 * bars) * ramp((w * 0.47 - rad) / 3)
        + lip(rad - 28)
    )


def tank(x, y, w, h):
    return lap(period(x, w / 3)) + 0.88 * lap(y - h * 0.5) + nut(period(x, w / 11), y - h * 0.5 - 12, 3.6)


def flange(x, y, w, h):
    m = abs(y - h * 0.5)
    return 1.63 * face(m - 12, 2.8, 6.1) - 1.75 * face(m, 1, 3.4) + nut(period(x, w / 10), m - 10, 2.98)


def base(x, y, w, h):
    r = np.hypot(x - w * 0.5, y - h * 0.5)
    a = np.arctan2(y - h * 0.5, x - w * 0.5)
    return 1.55 * face(np.hypot(period(a + np.pi, np.pi / 4) * 37, r - 37) - 4, 0.4, 2.4) + 1.13 * face(
        r - 29, 0.75, 3
    )


def stem(x, y, w, h):
    return 0.84 * lip(np.minimum(y, h - y) - 4)


def branch(x, y, w, h):
    return lip(x - w * 0.34)


def pump(x, y, w, h):
    return lip(abs(y - h * 0.5) - h * 0.365) + nut(period(x, w / 8), abs(y - h * 0.5) - h * 0.23, 4.1)


def wire_rope(x, y, w, h):
    # Six helically wound strands with a second lay in each strand.
    outer = period(y + 0.43 * x, h / 6)
    strand = np.sqrt(np.maximum(0, 1 - (2 * outer / (h / 6)) ** 2))
    return 3.3 * strand + 0.36 * np.sin((y + 0.65 * x) * 2 * np.pi * 24 / h) * strand


def timber(x, y, w, h):
    # Routed timber corners, longitudinal split and iron tie-bolts at the ends.
    end = np.minimum(x, w - x)
    rim = np.minimum(y, h - y)
    return (
        -2.1 * face(rim, 1, 6)
        + nut(end - 32, abs(y - h * 0.5) - 0.26 * h, 6.7)
        - 0.95 * face(y - 0.35 * h - 1.5 * np.sin(x * 0.04), 0, 2) * ramp((130 - end) / 45)
    )


def tower_foot(x, y, w, h):
    return -1.9 * face(np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)), 1, 7) + nut(
        abs(x - w * 0.5) - 0.38 * w, abs(y - h * 0.5) - 0.38 * h, 13
    )


def insulator(x, y, w, h):
    return 0.85 * lip(np.minimum(y, h - y) - 6) + 1.15 * face(y - 0.5 * h, 1, 6)


def separator(x, y, w, h):
    # Separate axial jackets and a folded overlap along the side of each shell.
    return 0.9 * lap(period(x, w / 4)) + lip(y - 0.5 * h) + nut(period(x, w / 11), y - 0.5 * h - 12, 4)


def dome_panel(mask):
    # Follow the taper of each dome gore, so the standing seam converges
    # on the crown without cutting across the roof or the service hatch.
    m = mask if mask.shape[0] < mask.shape[1] else mask.T
    h, w = m.shape
    x = np.arange(w, dtype="f4")[None, :]
    y = np.arange(h, dtype="f4")[:, None]
    bottom = h - 1 - np.argmax(m[::-1], axis=0)
    top = np.argmax(m, axis=0)
    d = np.minimum(y - top, bottom - y)
    width = bottom - top
    if width[:6].sum() < width[-6:].sum():
        x = w - 1 - x
    a = lip(d - 4.7) + nut(period(x, 80), d - 11, 3.5) * ramp((width - 32) / 15)
    a += 0.63 * lap(period(x, 320)) * ramp((d - 9) / 8)
    a *= ramp((width - 12) / 12) * ramp(d / 2)
    return a if mask.shape[0] < mask.shape[1] else a.T


def fracture(x, y, nx, ny, rng):
    """Return the distance to a warped, periodic fracture network and the
    radius from the centre of each individual cooling cell. Units are cells."""
    if len(x) > 256:
        state = rng.bit_generator.state
        outputs = []
        for row in range(0, len(x), 256):
            rng.bit_generator.state = state
            outputs.append(fracture(x[row : row + 256], y[row : row + 256], nx, ny, rng))
        return tuple(np.vstack(items) for items in zip(*outputs))
    x = x * nx
    y = y * ny
    ix = np.floor(x).astype("i4")
    iy = np.floor(y).astype("i4")
    x = x - ix.astype("f4")
    y = y - iy.astype("f4")
    grid = rng.uniform(0.13, 0.87, (ny, nx, 2)).astype("f4")
    near = np.full_like(x, 100.0)
    other = near.copy()
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            p = grid[(iy + i) % ny, (ix + k) % nx]
            d = (x - k - p[:, :, 0]) ** 2 + (y - i - p[:, :, 1]) ** 2
            other = np.minimum(other, np.maximum(near, d))
            near = np.minimum(near, d)
    return np.sqrt(other) - np.sqrt(near), np.sqrt(near)


def basalt(name, w, img):
    """Carve periodic, chipped plate boundaries into tileable rock surfaces.
    Keep column ends distinct from the elongated shear marks of tall cliffs."""
    seed, cols, rows = {
        "crust_a": (24, 7, 9),
        "crust_b": (67, 6, 7),
        "stack_a": (44, 8, 13),
        "stack_b": (17, 7, 10),
        "columns_a": (18, 23, 17),
        "columns_b": (52, 25, 18),
        "steps": (46, 9, 6),
    }[name]
    rng = np.random.default_rng(seed)
    y, x = np.meshgrid(
        (np.arange(w, dtype="f4") + 0.5) / w, (np.arange(w, dtype="f4") + 0.5) / w, indexing="ij"
    )
    u = 2 * np.pi * x
    v = 2 * np.pi * y
    # Periodic distortion keeps cracks continuous through repeated UVs.
    p = (
        x
        + (
            0.055 * np.sin(v * 4 + np.sin(5 * u))
            + 0.013 * np.sin(17 * v + 3 * u)
            + 0.008 * np.sin(62 * v + 35 * u)
        )
        / cols
    )
    q = (
        y
        + (
            0.092 * np.sin(u * 3 + np.sin(5 * v))
            + 0.022 * np.sin(21 * u + 10 * v)
            + 0.007 * np.sin(53 * u + 63 * v)
        )
        / rows
    )
    joint, r = fracture(p, q, cols, rows, rng)
    chip, r2 = fracture(p, q, cols * 3, rows * 3, rng)
    edge = ramp(1 - joint * 3)
    # A steep fissure, broken lower lip, sloping shoulder and plate crown.
    carve = 2.75 * face(joint, 0, 0.067) + 1.86 * edge + 1.1 * face(chip, 0, 0.098) * edge
    h = 1.7 * face(r, 0, 0.69) - carve * (0.62 + 0.68 * r2)
    if name.startswith("crust"):
        # Buckled lava skin follows curved pressure ridges. The incandescent
        # channel on the atlas edges is lower and smoother than the solid crust.
        flow = 7 * v + 4 * np.sin(2 * u + np.sin(v)) + 0.48 * np.sin(7 * u - 3 * v)
        flow += 0.51 * np.sin(11 * u + 4 * v) + 0.53 * r2 + 0.41 * chip
        ridges = 0.87 * np.cos(flow * 4) + 0.37 * np.cos(flow * 8 + 0.75)
        molten = np.asarray(img, dtype="f4")
        melt = ramp((molten[:, :, 0] - molten[:, :, 2] - 21) / 125)
        h = h * 1.09 + ridges * ramp(0.94 - r) * ramp(1.27 - 1.3 * r2) * 1.53
        h = h * (1 - 0.89 * melt) - 3.1 * melt
    elif name.startswith("stack"):
        # Wave erosion leaves shelves with an undercut below the harder stone.
        ledge = np.sin(2 * np.pi * (q * 11 + 0.22 * np.sin(u * 3 + v * 2)))
        h += 1.75 * ramp(ledge * 2.4) * ramp(1.25 - chip * 2.2) - 1.1 * face(chip, 0, 0.087)
    elif name == "steps":
        # Trace the original dark cracks on the basalt cap and riser textures.
        from PIL import ImageFilter

        grey = img.convert("L")
        depression = np.asarray(grey.filter(ImageFilter.GaussianBlur(4)), dtype="f4") - np.asarray(
            grey, dtype="f4"
        )
        h = 0.69 * h - 2.15 * ramp((depression - 5.0) / 21)
    else:
        h = 0.68 * h - 1.25 * face(chip, 0.01, 0.09) * ramp((r2 - 0.21) * 4)
    return h.astype("f4")


def crossbeam(x, y, w, h):
    # The rectangular unwrap runs bottom, back, top, front. Put the ends of
    # the mounting screws on the vertical walls and wrap the collars around it.
    side = np.abs(period(y, h / 2) - 0.30 * (h / 2))
    joint = np.minimum(abs(abs(x - w * 0.5) - 48), abs(np.minimum(x, w - x) - 67))
    corner = np.minimum.reduce([abs(y - i) for i in (0, 84, 141, 225, 282)])
    return 1.65 * face(joint, 16, 20) + lip(joint - 18) + nut(joint, side, 7.2) - 1.8 * face(corner, 0, 4)


def upright(x, y, w, h):
    t = period(y, h * 0.25)
    return -1.5 * face(h * 0.125 - abs(t), 0, 3.3) + nut(np.minimum(x, w - x) - 19, t, 4.6)


plans = {
    "cooling": [
        (cast, [0, 1, 2, 5, 6, 7]),
        (folded, [18, 24, 30, 49]),
        (blade, range(33, 48)),
        (drum, range(61, 69)),
        (reel, [73]),
    ],
    "pipe_gate": [(jacket, range(5)), (gate_band, [21]), (cast, [23, 34]), (footing, [31, 42])],
    "pipe_run": [(jacket, range(4)), (strap, [4, 5, 6]), (cast, [37, 44, 51]), (footing, [42, 49, 56])],
    "silencer": [(cast, [0, 1]), (tank, [8, 9, 10, 11]), (silo_band, [16, 17]), (jacket, [53, 56])],
    "well": [
        (cast, [0, 1, 2, 6]),
        (stem, [12, 21, 22, 37]),
        (flange, [15, 18]),
        (branch, [25, 26]),
        (pump, [35]),
        (base, [11]),
    ],
}

plans.update(
    {
        "cableway": [
            (wire_rope, [34, 35]),
            (insulator, [37, 38, 39, 40]),
            (timber, [2]),
            (upright, [0, 29]),
            (crossbeam, [26]),
            (tower_foot, [10, 16, 20]),
            (cast, [7, 9, 12, 14, 17, 19, 22, 24]),
        ],
        "dome": [(dome_panel, range(24)), (folded, [28, 29])],
        "pipe_turn": [(jacket, [1]), (cast, [0]), (strap, [2])],
        "separators": [
            (separator, [8, 12, 50, 54]),
            (jacket, [94, 99]),
            (cast, [0, 1]),
            (strap, [91]),
            (footing, [128]),
        ],
    }
)


def relief(p, uv, tri, img):
    name = p.name.split(".")[0]

    w = img.width
    if name not in plans:
        return basalt(name, w, img)
    groupset = groups(uv, tri)
    heights = np.zeros((w, w), "f4")
    for f, ids in plans[name]:
        for k in ids:
            a = groupset[k]
            low, high = uv[a].min(0) * w, uv[a].max(0) * w
            x0, y0 = low.round().astype(int)
            x1, y1 = high.round().astype(int)
            W, H = x1 - x0, y1 - y0
            x = np.arange(W, dtype="f4")[None, :] + 0.5
            y = np.arange(H, dtype="f4")[:, None] + 0.5
            h = 0 if f is dome_panel else (f(x, y, W, H) if W >= H else f(y, x, H, W))
            h = h * ramp((np.minimum(np.minimum(x, W - x), np.minimum(y, H - y)) - 1.25) / 3)
            mask = Image.new("L", (W, H))
            draw = ImageDraw.Draw(mask)
            for t in tri[np.isin(tri[:, 0], a)]:
                draw.polygon([tuple(i) for i in (uv[t] * w - [x0, y0])], fill=1)
            if f is dome_panel:
                h = dome_panel(np.asarray(mask))
            heights[y0:y1, x0:x1] += np.array(mask) * h
    # Preserve a portion of the old close-range material grain.
    albedo = np.asarray(img.convert("L"), dtype="f4") / 255
    heights += np.log(0.4 + albedo) * 0.76
    return heights


def bake(p, q):
    j, chunks, _, _, uv, _, tri, img = load(p)
    mat = j["materials"][0]
    name = p.name.split(".")[0]
    if hashlib.sha256(uv.tobytes() + tri.tobytes()).hexdigest()[:16] != LAYOUTS[name]:
        raise ValueError(f"Unexpected UV layout for {p.name}. Check the source atlas revision.")
    h = relief(p, uv, tri, img)
    old = mat.get("normalTexture")
    if name not in plans and name not in ARTIST_NORMALS:
        h += np.log(0.4 + np.asarray(img.convert("L"), dtype="f4") / 255) * 1.77
    if name in plans:
        dy, dx = np.gradient(h)
    else:
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    if old is not None:
        source = j["textures"][old["index"]]["source"]
        view = j["images"][source]["bufferView"]
    if name in ARTIST_NORMALS:
        if old is None or hashlib.sha256(chunks[view]).hexdigest()[:16] != ARTIST_NORMALS[name]:
            raise ValueError(f"{p.name} requires its original normal map to avoid double baking")
        existing = np.asarray(Image.open(io.BytesIO(chunks[view])), dtype="f4") - 127.5
        # Add gradients in tangent space, retaining the existing baked relief.
        dx -= existing[:, :, 0] / np.maximum(24.0, existing[:, :, 2])
        dy -= existing[:, :, 1] / np.maximum(24.0, existing[:, :, 2])
    if old is None:
        view = len(chunks)
        mat["normalTexture"] = {"index": len(j["textures"])}
        j["textures"].append({"source": len(j["images"])})
        j["images"].append({"mimeType": "image/jpeg", "bufferView": view})
        j["bufferViews"].append({"buffer": 0})
        chunks.append(b"")
    inv = 127.5 / np.sqrt(1 + dx * dx + dy * dy)
    pix = np.stack([127.5 - dx * inv, 127.5 - dy * inv, 127.5 + inv], axis=-1)
    nm = Image.fromarray(np.rint(pix).astype("u1"))
    if nm.width > 1024 and name not in ARTIST_NORMALS:
        nm = nm.resize((1024, 1024), Image.Resampling.LANCZOS)
    dest = io.BytesIO()
    nm.save(dest, format="JPEG", quality=85 if name in plans else 76, subsampling=0, optimize=True)
    chunks[view] = dest.getvalue()
    save(q, j, chunks)
    assert load(q)[1] == chunks
    print(name, len(tri), q.stat().st_size - p.stat().st_size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=P)
    parser.add_argument("target", type=P)
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error("Use a separate output directory to retain the input assets.")
    inputs = [args.source / (name + ".hd.glb") for name in LAYOUTS]
    if not any(p.is_file() for p in inputs):
        parser.error("No matching Volcano HD files in source directory.")
    for p in inputs:
        if p.is_file():
            bake(p, args.target / p.name)
