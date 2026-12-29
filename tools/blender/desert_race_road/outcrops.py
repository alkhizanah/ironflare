"""Finish the clean, weathered circuit scans, including nested distance meshes.

    python3 strata.py <stage>/textures --outcrops-only
    python3 outcrops.py <unmodified props tree> <stage>/props

Uses the same MESHOPT_LIB as tools/meshlod.sh. Run before vertex AO.

The projection is evaluated in object metres so the same return, ledge or
failed bed falls at the same height on every mesh. Keep UV seams coincident,
vertex alpha, collision data and pivots intact. Only open scans change
connectivity, reusing their original vertex buffer allocations.
"""
import ctypes
import io
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from terrace import TOP, smooth, view

KITS = {
    "frontier_bend": ("bend_cliff",),
    "frontier_ph": ("escarpment", "shelf", "slab", "spire", "talus"),
    "frontier_sections": ("cut", "debris"),
    "frontier_study": ("boulder_01", "fallen_block", "ledge", "strata"),
}


def peak(distance, width):
    return np.maximum(0., 1. - np.abs(distance) / width)


def blend(a, b, t):
    return a + (b - a) * t[:, None]


def sculpt(name, pos, facing, tint, uv, far):
    moved = pos.copy()
    x, y, z = pos.T
    up = facing[:, 1]
    vx, vy, vz = moved.T
    sky = smooth(0.13, 0.77, up)
    if name == "bend_cliff":
        # Joint left of the tallest knob. Withdraw the central beds and
        # expose a collapsed, sloping end to the resistant upper course.
        joint = x - 1.26 + 0.12 * (y - 4) + 0.16 * np.sin(y * 1.7)
        notch = peak(joint, 2.22)
        cut = notch * smooth(-0.85, 3.9, y)
        slump = smooth(2.4, 6.8, x) * smooth(0.0, 5.0, y)
        vy -= cut * (0.28 + 1.70 * smooth(5.8, 8.8, y)) + slump * 0.82
        # Project the bed onto the moved height so it breaks at the
        # fissure instead of forming a painted V over the exposed face.
        uv[:, 1] -= (vy - y) / 6.6 * smooth(.82, .34, abs(up))
        vz *= 1 - cut * 0.56 - 0.14 * slump
        vx -= 0.52 * slump * smooth(4.8, 8.0, y)
        split = peak(y - 3.6 + 0.34 * (x - 3.6), 1.17) * peak(x - 4.2, 3.6)
        vz *= 1 - split * 0.22
        vy -= split * (0.31 + 0.18 * np.sin(x * 4.4))
        tint = blend(tint, np.array([.82, .70, .57]), 0.22 * sky)
        tint *= (1.07 - 0.31 * cut - 0.23 * split)[:, None]
    elif name == "escarpment":
        # The original parent contains the same toe vertices. The coarse
        # triangle spans across two of its intermediate bends at x = 15.
        # Ease the full family together, leaving the crest untouched.
        toe = smooth(12.4, 16.6, x) * smooth(3.7, 0.1, y)
        vx -= toe * (0.62 + 0.43 * smooth(-1, -4, z))
        vy -= 0.22 * toe
        tint *= (1.0 - 0.13 * toe)[:, None]
    elif name == "shelf":
        # The original crest runs down to the positive-Z toe. Keep its
        # steep hanging lip while reducing contrast on the broad sun plate.
        lip = peak(y + z * .19 - 2.52, .46) * smooth(.67, -.11, up)
        foot = smooth(1.05, .08, y)
        vy -= foot * (.29 + .21 * smooth(3., 4.9, abs(x)))
        # Pull the common back cap below the steep sand bank. The side
        # returns need to meet grade even where the shelf spans a hollow.
        back = smooth(-.58, -1.57, z) * smooth(1.2, .52, y)
        vy -= 2.3 * back + .32 * smooth(3.4, 5.06, abs(x)) * smooth(3.5, .45, y)
        vz += .49 * back - .13 * peak(y + z * .19 - 2.52, .48)
        uv[:, 1] += .36 * back
        tint = blend(tint, np.array([.87, .79, .67]), (.48 if far else .41) * sky)
        tint *= (1.02 - .24 * lip - .14 * foot)[:, None]
    elif name == "slab":
        foot = smooth(.22, .037, y)
        edge = smooth(.59, .94, np.maximum(abs(x) / 1.26, abs(z) / .61))
        vy -= foot * (.042 + .12 * edge)
        # Raise three existing valley fans as scales of detached stone.
        chips = sum(peak(x - a, .14) * peak(z - b, .13) for a, b in
                    ((-.47, .34), (-.27, .06), (.31, .41)))
        vy += chips * .16 * foot
        tint *= (1.0 - .13 * foot + .22 * chips)[:, None]
    elif name == "spire":
        # Plane a continuous western face through the concentric ribs,
        # inclining the summit and breaking the taper at the deposit.
        shaft = smooth(.1, 2.8, y)
        foot = smooth(2.6, .05, y)
        trim = np.maximum(0, 1.03 - .036 * y - x - 2.44 + z * .17) * shaft
        vx += .83 * trim + .19 * shaft
        vy -= smooth(6.4, 9.6, y) * (.44 + .23 * x - .16 * z)
        vz *= 1 - .13 * shaft + .042 * foot * np.sin(4 * x + 1.6 * z)
        vy -= foot * (.19 + .16 * np.sin(3 * x - 4 * z))
        tint *= (1.0 + .15 * trim - .12 * foot)[:, None]
        uv[:, 1] += .08 * shaft * (x + .22 * z)
    elif name == "talus":
        # The scan is one continuous surface. Fold two ridges edgewise
        # about their feet, then grade the fines away from the cliff.
        dist = np.hypot(x / 2.31, z / 1.92)
        edge = smooth(.5, 1.02, dist)
        hinge = peak(x + .88 - .29 * z, .34) - peak(x - .54 + .33 * z, .39)
        weight = smooth(.01, .28, y)
        vx += .14 * hinge * weight
        vy += (.19 * abs(hinge) + .09 * smooth(.49, -.51, z)) * weight
        vy -= edge * (.065 + .39 * np.maximum(y, 0))
        tint = blend(tint, np.array([.91, .81, .65]), .46 * edge)
    elif name == "cut":
        crack = peak(x - 0.28 + .13 * z, 2.04)
        end = smooth(8.1, 13.5, abs(x))
        vy -= 1.05 * crack * smooth(5., 8.3, y)
        vy -= end * (.61 + .34 * np.sin(1.18 * z + .3 * y))
        vx *= 1 - end * (.051 + .024 * np.sin(1.68 * y - .32 * z))
        # Same vertical coordinate around the return. Preserve the
        # top-projected UVs on horizontal faces.
        wall = smooth(.81, .33, abs(up))
        uv[:, 1] += end * wall * (-vy / 6. - uv[:, 1])
        tint *= (1.0 - .21 * crack + .06 * end)[:, None]
    elif name == "debris":
        run = np.hypot(x / 2.28, z / 1.91)
        fringe = smooth(.56, .96, run + .07 * np.sin(5 * x + 3 * z))
        vy -= fringe * (.22 + .05 * np.sin(4 * x - 2.2 * z))
        vy -= .035 * smooth(.09, .01, y) + .07 * smooth(.13, .31, y)
        chips = sum(peak(x - a, .26) * peak(z - b, .25) for a, b in
                    ((-.87, .46), (.34, -.6), (.95, .60), (.14, -.14)))
        vy += .115 * chips
        tint = blend(tint, np.array([1., .85, .64]), .46 + .4 * fringe)
        tint *= (1 - .08 * chips)[:, None]
    elif name == "boulder_01":
        fracture = np.maximum(0, .53 * x + .72 * y + .41 * z - .54)
        moved -= fracture[:, None] * [.46, .61, .35]
        vy -= .075 * smooth(.25, .0, y)
        tint *= [1.12, .83, .78]
        tint *= (1 + .20 * fracture)[:, None]
    elif name == "fallen_block":
        # The scan is an inclined surface, open beneath. Tip the high back
        # edge down about the front and sink the exposed left corner.
        vy -= .38 * smooth(.95, -1.05, z) + .12 * smooth(.35, -.06, y)
        vy -= .26 * smooth(-.63, -1.29, x) * smooth(1.3, .33, y)
        tint *= [1.07, .85, .78]
    elif name == "ledge":
        recess = peak(y + .09 * x - 2.40, .46)
        sides = smooth(2.19, 3.2, abs(x))
        foot = smooth(1.14, .14, y)
        vy -= foot * (.29 + .27 * sides) + .13 * sides
        vz -= .14 * recess
        vx *= 1 - .044 * recess * sides
        tint *= [1.08, .84, .76]
        tint *= (1 - .34 * recess - .18 * foot)[:, None]
    elif name == "strata":
        bed = y + .106 * x - .055 * z
        angle = bed * 4.42
        crease = smooth(.38, .98, np.cos(angle)) * smooth(5.2, .7, y)
        vy -= .087 * np.sin(angle) + .16 * smooth(.98, .07, y)
        vz -= .094 * np.cos(angle)
        tint *= [1.08, .82, .74]
        tint *= (.94 + .095 * np.sin(angle - .78))[:, None]
        tint = blend(tint, np.array([1., .87, .73]), .56 * crease)
    else:
        raise ValueError(name)
    return moved, tint


def faces(points, indices):
    a, b, c = points[indices].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def normalize(vectors):
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


def boundary(points, tris):
    _, weld = np.unique(points, axis=0, return_inverse=True)
    edges = np.column_stack([tris.ravel(), np.roll(tris, -1, axis=1).ravel()])
    ids = weld.ravel()[edges]
    _, first, count = np.unique(np.sort(ids, axis=1), axis=0, return_counts=True, return_index=True)
    return edges[first[count == 1]]


def simplify(points, triangles, budget):
    # Same native dependency as tools/meshlod.sh. Lock the rim so that
    # the silhouette matches the source and the new return meets it.
    lib = ctypes.CDLL(os.environ.get("MESHOPT_LIB", str(Path.home() / ".cache/battle/libmeshopt.so")))
    fn = lib.meshopt_simplify
    ptr, size = ctypes.c_void_p, ctypes.c_size_t
    fn.restype = size
    fn.argtypes = [ptr, ptr, size, ptr, size, size, size, ctypes.c_float, ctypes.c_uint, ptr]
    indices = np.ascontiguousarray(triangles, np.uint32)
    result = np.empty_like(indices)
    count = fn(result.ctypes.data, indices.ctypes.data, indices.size,
               points.ctypes.data, len(points), points.strides[0], budget * 3, 1.0, 1, None)
    return result[:count // 3]


def return_faces(name, points, normals, colour, uv, tris, ns):
    # The survey views behind these three scans see straight through their
    # upturned edges. Use a continuous recessed footing under the whole lip.
    edges = boundary(points, tris)
    ring, inverse = np.unique(points[edges.ravel()], axis=0, return_inverse=True)
    rim = inverse.reshape(-1, 2)
    n = len(ring)
    height = {"ledge": 3.45, "strata": 6.7, "fallen_block": 1.6}[name]
    angle = np.arctan2(ring[:, 2] / np.max(abs(ring[:, 2])), ring[:, 0] / np.max(abs(ring[:, 0])))
    count = max(6, min(24, n // 4))
    regions = np.floor((angle / (2 * np.pi) + .5) * count).astype(int) % count
    _, label = np.unique(regions, return_inverse=True)
    label = label.ravel()
    foot = np.array([ring[label == j].mean(0) for j in range(label.max() + 1)])
    foot[:, 1] = -height * (.22 + .065 * np.cos(foot[:, 0] * 2.72))
    foot[:, 0] *= .76 + .055 * np.sin(3.2 * foot[:, 2])
    foot[:, 2] = foot[:, 2] * .61 - .034 * height
    side = np.vstack((ring, foot))
    skirts = []
    for a, b in rim:
        j, k = n + label[a], n + label[b]
        skirts.append((b, a, j))
        if j != k:
            skirts.append((b, j, k))
    skirts = np.array(skirts)
    # Reclaim enough low-curvature triangles to fund both the side and
    # its UV seam. No expansion of the vertex buffers or AO tables.
    for budget in range(len(tris) - len(skirts), 0, -4):
        front = simplify(points, tris, budget)
        spare = np.setdiff1d(np.arange(len(points)), front.ravel())
        if len(spare) >= len(side):
            break
    else:
        raise ValueError(f"{name}: no room for return")
    idx = spare[:len(side)]
    points[idx] = side
    area = faces(side, skirts)
    nrm = np.zeros_like(side)
    for k in range(3):
        np.add.at(nrm, skirts[:, k], area)
    norm = normalize(nrm)
    normals[idx] = np.rint(norm * ns) if ns > 1 else norm
    # Map around the rim in a continuous strip. Put the UV seam at
    # the downhill toe, where the faces lie below the sand.
    x, y, z = side.T
    uv[:, 1] *= 13 / 16
    uv[idx, 0] = .5 + .48 * np.arctan2(x / np.max(abs(x)), -z / np.max(abs(z))) / np.pi
    uv[idx, 1] = .955 - .12 * y / height
    relief = .85 + .087 * np.sin((y + .1 * x - .08 * z) * 5.1) + .07 * np.cos(1.3 * x - z)
    relief *= .74 + .26 * smooth(-.12, .49, y / height)
    colour[idx, :3] = np.rint(relief[:, None] * [251, 217, 191]).clip(0, 255)
    joined = np.vstack((front, idx[skirts]))
    assert len(joined) <= len(tris) and np.all(np.isfinite(points))
    assert np.max(points[boundary(points, joined)][:, :, 1], initial=-1) < 0, name
    tris[:len(joined)] = joined
    return len(joined)


def back_material(doc, data, sheet):
    # Repack the original scan and its normal map in place. A narrow strip
    # of the circuit sandstone gives the new back a continuous projection.
    parts = []
    images = {img["bufferView"]: j for j, img in enumerate(doc.get("images", []))}
    for k, page in enumerate(doc["bufferViews"]):
        offset = page.get("byteOffset", 0)
        src = data[offset:offset + page["byteLength"]]
        if k in images:
            scan = Image.open(io.BytesIO(src)).convert("RGB")
            w, h = scan.size
            at = h * 13 // 16
            strip = sheet.resize((w, h // 2), Image.Resampling.LANCZOS).crop((0, h // 6, w, h // 6 + h - at))
            if images[k] == 1:
                dy, dx = np.gradient(np.array(strip).mean(2) / 112)
                normal = np.stack([-dx, dy, np.ones_like(dx)], axis=2)
                normal /= np.linalg.norm(normal, axis=2, keepdims=True)
                strip = Image.fromarray(np.uint8(127.5 + 127.5 * normal))
            else:
                # Keep the colour close to the photographic faces.
                rgb = np.array(strip).astype(float)
                rgb = (rgb - rgb.mean((0, 1))) * .76 + [157, 133, 109]
                strip = Image.fromarray(np.uint8(np.clip(rgb, 0, 255)))
            page_image = Image.new("RGB", (w, h))
            page_image.paste(scan.resize((w, at), Image.Resampling.LANCZOS))
            page_image.paste(strip, (0, at))
            out = io.BytesIO()
            page_image.save(out, "JPEG", quality=91, optimize=True)
            src = out.getvalue()
        parts.append(src)
    blob = bytearray()
    for page, part in zip(doc["bufferViews"], parts):
        blob += b"\0" * (-len(blob) % 4)
        page.update(byteOffset=len(blob), byteLength=len(part))
        blob += part
    blob += b"\0" * (-len(blob) % 4)
    doc["buffers"][0]["byteLength"] = len(blob)
    return blob


def finish(src, dst, sheet):
    name = src.stem.split('.')[0]
    raw = bytearray(src.read_bytes())
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20:20 + size])
    data = memoryview(raw)[28 + size:]
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            points, bounds = view(doc, data, attrs["POSITION"])
            normals, nt = view(doc, data, attrs["NORMAL"])
            colour, ct = view(doc, data, attrs["COLOR_0"])
            uv, _ = view(doc, data, attrs["TEXCOORD_0"])
            tris = view(doc, data, prim["indices"])[0].reshape(-1, 3)
            pos = points.astype(float)
            n = normals.astype(float) / TOP[nt["componentType"]]
            limit = TOP[ct["componentType"]]
            target, rgb = sculpt(name, pos, n, colour[:, :3].astype(float) / limit, uv, "." in src.stem)
            before = faces(pos, tris)
            # Limit displacement locally on sliver triangles. Always move both
            # copies of a welded vertex together across a hard edge or UV seam.
            _, weld = np.unique(pos, axis=0, return_inverse=True)
            weld = weld.ravel()
            strength = np.ones(weld.max() + 1)
            for _ in range(48):
                result = (pos + (target - pos) * strength[weld, None]).astype(points.dtype)
                after = faces(result.astype(float), tris)
                bad = (before * after).sum(1) < .07 * (before * before).sum(1)
                if not bad.any():
                    break
                strength[np.unique(weld[tris[bad]])] *= .77
            assert not bad.any(), src
            turns = np.zeros_like(n)
            original = np.zeros_like(n)
            for j in range(3):
                np.add.at(original, tris[:, j], before)
                np.add.at(turns, tris[:, j], after)
            n = normalize(n + normalize(turns) - normalize(original))
            points[:] = result
            bounds.update(min=points.min(0).tolist(), max=points.max(0).tolist())
            scale = TOP[nt["componentType"]]
            normals[:] = np.rint(n * scale) if scale > 1 else n
            colour[:, :3] = np.rint(np.clip(rgb, 0, 1) * limit) if limit > 1 else np.clip(rgb, 0, 1)
            count = len(tris)
            if name in ("ledge", "fallen_block", "strata"):
                count = return_faces(name, points, normals, colour, uv, tris, scale)
                doc["accessors"][prim["indices"]]["count"] = count * 3
                bounds.update(min=points.min(0).tolist(), max=points.max(0).tolist())
            print(src.name, count, "tri, mean shift %.3fm, kept %.1f%%" %
                  (np.linalg.norm(result - pos, axis=1).mean(), strength.mean() * 100))
    if name in ("ledge", "fallen_block", "strata"):
        data = back_material(doc, data, sheet)
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    head = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(text) + len(data), len(text), b"JSON")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(head + text + struct.pack("<I4s", len(data), b"BIN\0") + data)


if __name__ == "__main__":
    source, target = map(Path, sys.argv[1:])
    if source.resolve() == target.resolve():
        raise SystemExit("Stage the finished GLBs into a separate directory")
    sheet = Image.open(target.parent / "textures/frontier_rock.jpg")
    for kit, group in KITS.items():
        for asset in group:
            for path in sorted((source / kit).glob(asset + ".*glb")):
                finish(path, target / kit / path.name, sheet)
