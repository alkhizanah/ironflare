"""Bake hard edges, pottery, masonry and exposed rock into desktop prop atlases.

Run with the input and output props directories as arguments. Input is the
colour-only HD export. Only opaque surfaces receive an embedded tangent map.
Use the same glTF accessor and convex dihedral projection as Construction.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from construction_relief import bevel
from PIL import Image, ImageFilter

# Each recipe describes a distinct relief profile. For sandstone, keep strata
# continuous across repeated UVs. Never bevel an atlas seam on a tiled face.
SETS = {
    "desert_race_road": {"beds": "mesa_a", "rock": "mesa_b"},
    "forest_race_road": {"wall": "wall"},
    "forest": {"machine": "cooler", "pad": "lily", "gills": "toadstool"},
    "frontier_bend": {"pear": "bend_cactus"},
    "frontier": {
        "spines": "cactus saguaro",
        "pear": "pear",
        "beds": "mesa_0 mesa_1 mesa_2 rock_2",
        "rock": "gravel pillar rock_0 rock_1 rock_3 rock_4 spoil",
        "grain": "deadtree",
        "frame": "watertower windmill",
    },
    "frontier_ph": {"beds": "spire"},
    "frontier_sections": {"rock": "cut"},
    "frontier_study": {"rock": "ledge"},
    "islands": {
        "wall": "block parapet quay stair swall",
        "rock": "rock",
        "machine": "ac bollard lamp pipes solar tank wire",
        "stucco": "cube1 cube1p cube2c light windmill",
        "clay": "pot jar",
        "grain": "chair kafe taverna",
        "canvas": "awning laundry parasol",
    },
}


def texture(image, recipe, name):
    size = image.width
    repeat = recipe == "beds"
    pad = 32 if repeat else 0
    luma = np.asarray(image.convert("L"))
    if repeat:
        luma = np.pad(luma, pad, mode="wrap")
    field = Image.fromarray(luma)

    def smooth(radius):
        return (
            np.asarray(field.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)
            / 255
        )

    light = smooth(0.58)
    middle = smooth(2.3)
    ground = smooth(7.0)
    grain = light - middle
    ledge = middle - ground
    y, x = np.mgrid[: luma.shape[0], : luma.shape[1]].astype("f")
    x /= size
    y /= size
    if recipe == "beds":
        # Friable seams retreat between resistant sedimentary beds. Use
        # periodic distortion so the layer ends match at the texture edge.
        t = 2 * np.pi
        phase = t * (12 * y + 0.042 * np.sin(t * x) + 0.013 * np.sin(7 * t * x))
        seam = np.maximum(0, np.cos(phase)) ** 20
        height = (
            1.50 * grain + 3.30 * ledge - seam * (0.33 + 1.8 * np.maximum(-ledge, 0))
        )
    elif recipe == "rock":
        # Crevices carry the long-range shape, not every grain of sand.
        strength = 0.65 if name in ("gravel", "spoil") else 1.0
        height = strength * (1.18 * grain + 3.65 * ledge + 1.50 * np.minimum(ledge, 0))
    elif recipe == "wall":
        # Embedded mortar stays below the worn faces of the cap stones.
        joint = np.clip((ground - light - 0.026) * 6, 0, 1)
        height = 1.45 * grain + 2.00 * ledge - joint * 0.48
    elif recipe == "spines":
        # Raking light should follow the flutes in the opaque stem. The
        # transparent spines share this atlas but use a separate material.
        height = np.clip(2.65 * ledge + 1.05 * grain, -0.48, 0.48) * (x < 0.69)
    elif recipe == "pear":
        # Irregular sockets recessed under each paler cluster of thorns.
        height = 1.2 * ledge - np.maximum(grain - 0.03, 0) * 1.65
    elif recipe == "pad":
        # Veining radiates from the centre of each of the three pad charts.
        height = 2.0 * grain + 1.95 * ledge
        for cx, cy, radius in (
            (0.30, 0.30, 0.29),
            (0.79, 0.19, 0.18),
            (0.80, 0.54, 0.16),
        ):
            f = np.hypot(x - cx, y - cy) / radius
            height += 0.55 * np.maximum(1 - f * f, 0) ** 2
    elif recipe == "gills":
        under = (x < 0.5) & (y > 0.5)
        height = np.where(under, 1.2 * grain, 1.45 * grain + 1.60 * ledge)
    elif recipe == "clay":
        wheel = np.sin((y + 0.001 * np.sin(20 * x)) * 2 * np.pi * 61)
        height = 1.28 * grain + 1.5 * ledge + wheel * 0.048
    elif recipe == "canvas":
        # Keep printed stripes flat. Only low-contrast folds and hems lift.
        height = np.clip(ledge, -0.045, 0.045) * 1.55 + np.clip(grain, -0.03, 0.03)
    elif recipe == "grain":
        height = np.clip(2.0 * grain + 1.64 * ledge, -0.40, 0.40)
    elif recipe == "stucco":
        # An open shutter casts a shadow in the colour bake. Large dark
        # regions are not holes. Retain chips, render and shallow trim.
        height = 2.6 * np.clip(grain, -0.06, 0.06) + 1.9 * np.clip(ledge, -0.085, 0.085)
    else:
        # Rolled steel ribs and the lips of service panels.
        height = np.clip(
            (1.0 if recipe == "machine" else 1.65) * grain + 1.85 * ledge, -0.45, 0.45
        )
    dy, dx = np.gradient(height)
    if repeat:
        dy, dx = (a[pad:-pad, pad:-pad] for a in (dy, dx))
    slopes = np.stack((-dx, -dy), axis=-1)
    return np.clip(slopes, -0.5, 0.5)


def erode(doc, source, name):
    """Cut shallow bedding notches on existing densely tessellated landforms.

    Displace coincident vertices together. Transport split normals using the
    change in area-weighted incident face normals, keeping the authored creases.
    """
    data = bytearray(source)
    part = doc["meshes"][0]["primitives"][0]

    def stream(key, dtype, width):
        accessor = doc["accessors"][key]
        view = doc["bufferViews"][accessor["bufferView"]]
        stride = np.dtype(dtype).itemsize
        return np.ndarray(
            (accessor["count"], width),
            dtype=dtype,
            buffer=data,
            offset=view.get("byteOffset", 0) + accessor.get("byteOffset", 0),
            strides=(view.get("byteStride", stride * width), stride),
        )

    pos = stream(part["attributes"]["POSITION"], "<f4", 3)
    normals = stream(part["attributes"]["NORMAL"], "<f4", 3)
    tri = stream(part["indices"], "<u2", 1).reshape(-1, 3)
    p = pos.astype("f8")
    low, high = p.min(0), p.max(0)
    unit = (p - low) / (high - low)
    x, y, z = unit.T
    # Horizontal beds cut across existing vertical fluting. Protect crest,
    # buried skirt and the extrema used for placement and occlusion.
    phase = {"mesa_0": 0.07, "mesa_1": 0.29, "mesa_2": 0.71, "spire": 0.51}[name]
    courses = y * (6 if name == "mesa_2" else 5) + phase + 0.10 * x - 0.085 * z
    distance = np.abs(courses - np.rint(courses))
    shelf = np.exp(-((distance / 0.135) ** 2))
    ledge = np.sin(courses * 2 * np.pi)
    mask = np.clip(np.minimum(y - 0.08, 1 - y) * 10, 0, 1)
    pressure = mask * ((0.052 if len(pos) > 2000 else 0.033) * shelf - 0.009 * ledge)
    sign = np.array([1, 0, 1])
    move = -pressure[:, None] * (unit - 0.5) * sign
    move *= np.clip(np.minimum(unit, 1 - unit) * 16, 0, 1)

    def area(q):
        a, b, c = q[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    def norm(a):
        return a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-15)

    before = area(p)
    for _ in range(10):
        q = (p + move * (high - low)).astype("f4")
        after = area(q.astype("f8"))
        if np.all(
            np.sum(before * after, axis=1) >= 0.35 * np.sum(before * before, axis=1)
        ):
            break
        move *= 0.75
    else:
        raise ValueError(f"Unstable bed on {name}")
    assert np.array_equal(q.min(0), low) and np.array_equal(q.max(0), high)
    _, ids = np.unique(p, axis=0, return_inverse=True)

    def ring(faces):
        total = np.zeros_like(p)
        for column in tri.T:
            np.add.at(total, ids[column], faces)
        return norm(total[ids])

    axis, tilted = ring(before), ring(after)
    cross = np.cross(axis, tilted)
    delta = np.cross(cross, normals)
    denom = np.maximum(1 + np.sum(axis * tilted, axis=1, keepdims=True), 0.1)
    normals[:] = norm(normals + delta + np.cross(cross, delta) / denom)
    pos[:] = q
    print(name, "shaped", np.count_nonzero(np.any(q != p, axis=1)), end=" ")
    return data


def bake(src, dst, recipe, name):
    raw = src.read_bytes()
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + length])
    data = raw[28 + length :]
    if recipe == "beds" and name in ("mesa_0", "mesa_1", "mesa_2", "spire"):
        data = erode(doc, data, name)
    mats = doc["materials"]
    assert not any("normalTexture" in mat for mat in mats), src
    idx = mats[0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    view = doc["bufferViews"][
        doc["images"][doc["textures"][idx]["source"]]["bufferView"]
    ]
    start = view.get("byteOffset", 0)
    size = (
        768
        if recipe in ("stucco", "wall", "frame")
        or name in ("cut", "ledge", "pillar", "mesa_b")
        else 512
    )
    albedo = Image.open(io.BytesIO(data[start : start + view["byteLength"]]))
    assert albedo.width == albedo.height
    albedo = (
        albedo.convert("RGBA")
        .convert("RGB")
        .resize((size, size), Image.Resampling.LANCZOS)
    )
    normal = texture(albedo, recipe, name)
    if recipe in ("wall", "machine", "frame", "grain", "stucco", "canvas"):
        # Never stamp cutout vine cards over the house's plaster.
        mesh = doc["meshes"][0]
        parts = [p for p in mesh["primitives"] if p.get("material", 0) == 0]
        geometry = dict(doc, meshes=[dict(mesh, primitives=parts)])
        edges = Image.new("RGB", albedo.size, (128, 128, 255))
        bevel(geometry, data, (albedo, edges), 1.9 if size == 512 else 2.2)
        normal += (np.asarray(edges, dtype="f")[:, :, :2] - 128) / 127
    nz = np.sqrt(1 + np.sum(normal * normal, axis=2))
    packed = np.dstack((normal, np.ones_like(nz))) / nz[:, :, None]
    encoded = io.BytesIO()
    pixels = np.rint((packed + 1) * 127.5).astype("u1")
    Image.fromarray(pixels).save(
        encoded, "JPEG", quality=88, subsampling=0, optimize=True
    )
    jpg = encoded.getvalue()
    for mat in mats:
        color = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        if mat.get("alphaMode", "OPAQUE") == "OPAQUE" and color == idx:
            mat["normalTexture"] = {"index": len(doc["textures"])}
    doc["textures"].append({"source": len(doc["images"])})
    doc["images"].append(
        {"bufferView": len(doc["bufferViews"]), "mimeType": "image/jpeg"}
    )
    doc["bufferViews"].append(
        {"buffer": 0, "byteOffset": len(data), "byteLength": len(jpg)}
    )
    payload = data + jpg
    doc["buffers"][0]["byteLength"] = len(payload)
    payload += bytes(-len(payload) % 4)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    total = 28 + len(payload) + len(meta)
    out = struct.pack("<4sIII4s", b"glTF", 2, total, len(meta), b"JSON") + meta
    out += struct.pack("<I4s", len(payload), b"BIN\0") + payload
    assert len(out) == total
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(out)
    print(src.stem, recipe, len(out) - len(raw), flush=True)


if __name__ == "__main__":
    origin, target = map(Path, sys.argv[1:])
    assert origin.resolve() != target.resolve()
    for kit, groups in SETS.items():
        for recipe, names in groups.items():
            for name in names.split():
                asset = Path(kit) / (name + ".hd.glb")
                bake(origin / asset, target / asset, recipe, name)
