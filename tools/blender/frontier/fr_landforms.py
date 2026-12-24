"""Finish Frontier Racing after fr_polyhaven.py, fr_section_scans.py and fr_bend.py.

Run on a clean export, before vertex AO. Arguments are input and output
asset roots. The input must contain the original scan meshes. The final
mesh budgets and LOD distances are inherited from these exports.
Pass --far-uv before the roots to update only the three distant charts
on an already finished kit. Vertex order and AO sidecars stay valid.
"""

import argparse
import os
from pathlib import Path
import sys

import numpy as np

import fr_strata

os.environ.setdefault("MESHOPT_LIB", os.path.expanduser("~/.cache/battle/libmeshopt.so"))
TOOLS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(TOOLS / "meshlod"))
sys.path.insert(0, str(TOOLS / "foliage"))
import meshlod as mesh
from gltf import write_glb

# Model dimensions set the scale of the shared weathering fields. The same
# point on adjacent sheets, or a point retained in a lower LOD, moves once.
HEIGHT = {"escarpment": 14.9, "mesa": 23.6, "bend_cliff": 9.72, "bend_shelf": 3.42,
          "broken_cliff": 7.5, "shelf": 4.06}


def edge_loop(tri):
    edges = np.column_stack((tri.ravel(), np.roll(tri, -1, axis=1).ravel()))
    _, first, count = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    return edges[first[count == 1]]


def close_scan(name, p, rgba, tri):
    # These cliff scans end at the ridge, leaving isolated slivers when seen
    # against sky from the opposite approach. Reserve triangles for the return.
    # Pin the original toe and reconnect the high boundary to a recessed spine.
    cap = len(tri)
    keep = np.ascontiguousarray(p[:, 1] < 0.29, dtype=np.uint8)
    boundary = len(edge_loop(tri))
    if not boundary:
        raise ValueError(f"{name} is already closed. Use the original scan export.")
    for allowance in range(boundary, cap, 5):
        idx, _ = mesh.simplify(p, rgba, np.ascontiguousarray(tri.ravel(), np.uint32),
                               3 * (cap - allowance), 50, keep, prune=False)
        front = idx.reshape(-1, 3)
        edges = edge_loop(front)
        if len(front) + len(edges) <= cap:
            break
    else:
        raise ValueError(f"{name} cannot fund its reverse")
    y = HEIGHT[name]
    base = np.array([[0, y * 0.097, -1.72 if name == "shelf" else -2.18]], np.float32)
    back = np.column_stack((edges[:, ::-1], np.full(len(edges), len(p), np.uint32)))
    p = np.vstack((p, base))
    rgba = np.vstack([rgba, np.mean(rgba, axis=0)])
    tri = np.vstack([front, back])
    assert not len(edge_loop(tri))
    return p, rgba, tri


def weather(name, p, rgba):
    # Recess soft rock, leave a hard brow above it and let gullies work
    # back into the skyline. The original floor and below-grade apron stay fixed.
    height = HEIGHT[name]
    x, y, z = p.T
    f = np.clip(y / height, 0, 1)
    above = np.clip((f - 0.11) * 3, 0, 1)
    above = above * above * (3 - 2 * above)
    phase = fr_strata.ROCK_TILES[name][2] * 6.28
    broad = name in ("mesa", "escarpment")
    q = (x * 0.95 + z * 0.37) / height
    fissure = np.sin(q * 11.7 + phase + 0.55 * f) + np.sin(q * 23.4 + 0.45 * phase) * 0.32
    cleft = np.clip(1.1 * fissure - 0.26, 0, 1) ** 2
    crown = np.clip((f - 0.4) / 0.6, 0, 1)
    side = 0.5 + 0.5 * np.sin(3.15 * q + 1.4 * phase + z / height * 2.1)
    notch = (0.17 if broad else 0.096) * cleft + (0.11 if broad else 0.071) * side
    py = y * (1 - crown * notch)
    bed = (y + fr_strata.dip(x, z)) / height
    ledge = np.clip(0.5 + 0.64 * np.sin(bed * 27.1 + phase + 0.3 * side), 0, 1)
    recess = (0.095 * cleft + 0.036 * ledge + 0.019 * side) * above
    if not broad:
        recess *= 0.48
    pos = np.column_stack((x * (1 - recess * 0.72), py, z * (1 - recess)))
    # Warm ochre on hard ridges, cooler iron-rich patches in the gullies.
    stain = np.clip(0.4 + 0.54 * np.cos(18.4 * q + f * 1.9 + phase), 0, 1)
    light = (1.08 - 0.15 * ledge - 0.21 * cleft + 0.07 * side + 0.074 * f)
    rgba[:, :3] *= light[:, None]
    rgba[:, :3] *= 1 + stain[:, None] * np.array([-0.028, 0.014, 0.089])
    return pos.astype(np.float32), np.clip(rgba, 0, 1)


def project(name, p, tri, rgba, max_vertices):
    # Rebuild normals on the sculpted surface, sharing coordinates and
    # projection planes across the two faces of each continuous bed.
    face = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    plane = np.argmax(np.abs(face), axis=1)
    axis = np.repeat(plane, 3)
    corner = tri.ravel()
    previous = mesh.CREASE
    for crease in (44, 58, 76, 92, 116, 180):
        mesh.CREASE = crease
        normal = mesh.crease_normals(p, tri)
        compressed = np.round(normal * 512).astype(np.int16)
        key = np.column_stack([corner, axis, compressed])
        _, first, indices = np.unique(key, axis=0, return_index=True, return_inverse=True)
        if len(first) <= max_vertices:
            break
    else:
        mesh.CREASE = previous
        raise ValueError(f"{name} needs more than {max_vertices} vertices")
    mesh.CREASE = previous
    n = compressed[first].astype(np.float32)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    source = corner[first]
    p = p[source]
    axis = axis[first]
    x, y, z = p.T
    u = np.where(axis == 0, -z if name.startswith("bend_") else z, x)
    v = np.where(axis == 1, z, -y)
    uv = fr_strata.race_uv(name, p, np.column_stack((u, v)))
    return dict(pos=p, nrm=n, col=rgba[source], uv=uv, idx=indices.reshape(-1, 3), material=0)


def finish(name, src, dst):
    doc, blob = mesh.read_glb(src)
    prim = doc["meshes"][0]["primitives"][0]
    attrs = prim["attributes"]
    pos = mesh.accessor(doc, blob, attrs["POSITION"])
    colour = mesh.accessor(doc, blob, attrs["COLOR_0"])
    idx = mesh.accessor(doc, blob, prim["indices"]).reshape(-1, 3)
    if name == "escarpment":
        # Retain the escarpment profile, authored normals and UV islands. Its
        # shallow cap catches harsh glints when the exposed rim is lowered.
        _, rgba = weather(name, pos, colour)
        result = dict(pos=pos, nrm=mesh.accessor(doc, blob, attrs["NORMAL"]), col=rgba,
                      uv=mesh.accessor(doc, blob, attrs["TEXCOORD_0"]), idx=idx, material=0)
        dst.parent.mkdir(exist_ok=True, parents=True)
        write_glb(dst, [result], doc["materials"], [])
        return
    p, first, inv = np.unique(pos, axis=0, return_index=True, return_inverse=True)
    rgba = colour[first]
    tri = inv.ravel()[idx].astype(np.uint32)
    if name in ("shelf", "broken_cliff"):
        p, rgba, tri = close_scan(name, p, rgba, tri)
    p, rgba = weather(name, p, rgba)
    result = project(name, p, tri, rgba, len(pos))
    assert len(tri) <= len(idx)
    assert np.all(result["pos"].min(0) >= pos.min(0) - 1e-5)
    assert np.all(result["pos"].max(0) <= pos.max(0) + 1e-5)
    dst.parent.mkdir(exist_ok=True, parents=True)
    write_glb(dst, [result], doc["materials"], [])
    print(src.name, len(result["pos"]), "vertices", len(tri), "triangles")



def finish_section(name, src, dst):
    # The cut and buttress use photo UVs and normal maps. Keep their atlas
    # islands on the front, with a recessed return for reverse approaches.
    doc, blob = mesh.read_glb(src)
    prim = doc["meshes"][0]["primitives"][0]
    p, n, uv, col = [mesh.accessor(doc, blob, prim["attributes"][key])
                     for key in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    tri = mesh.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.uint32)
    _, ids, welded = np.unique(p, axis=0, return_index=True, return_inverse=True)
    if not len(edge_loop(welded.ravel()[tri])):
        raise ValueError(f"{name} is already closed. Use the original scan export.")
    keep = np.ascontiguousarray(p[:, 1] < 0.22, dtype=np.uint8)
    for allowance in range(12, len(tri), 4):
        idx, _ = mesh.simplify(p, col, tri.ravel(), 3 * (len(tri) - allowance), 50, keep, prune=False)
        live, front = np.unique(idx, return_inverse=True)
        front = front.reshape(-1, 3)
        edges = edge_loop(welded.ravel()[idx].reshape(-1, 3))
        rim, ends = np.unique(edges[:, ::-1], return_inverse=True)
        ends = ends.reshape(-1, 2)
        if len(front) + 3 * len(edges) <= len(tri) and len(live) + 2 * len(rim) + 1 <= len(p):
            break
    else:
        raise ValueError(f"{name} cannot fund its reverse")
    # Match the contact plane at all LODs. A few simplified toes had lifted
    # clear of the ground even though the full-detail footing stayed planted.
    toe = -0.21 if name == "cut" else -0.50
    bottom = p[:, 1].min()
    if bottom > 0:
        p[:, 1] -= (bottom - toe) * np.clip(1 - (p[:, 1] - bottom) * 0.84, 0, 1)
    center = np.array([0, toe, -2.98 if name == "cut" else -1.91])
    # Break up the reverse silhouette with a second, lower bench below
    # the scan rim. Keep all of its points inside the model footprint.
    border = p[ids[rim]]
    shoulder = border.copy()
    shoulder[:, 0] *= 0.88
    shoulder[:, 1] = toe + (border[:, 1] - toe) * (0.47 + 0.11 * np.sin(border[:, 0] * 1.36))
    shoulder[:, 2] = center[2] + (border[:, 2] - center[2]) * 0.42
    cover = np.vstack((border, shoulder, center))
    a, b = ends.T
    i, j = a + len(rim), b + len(rim)
    back = np.vstack((np.column_stack((a, b, j)), np.column_stack((a, j, i)),
                      np.column_stack((i, j, np.full(len(ends), 2 * len(rim))))))
    q = cover[back]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    bn = np.zeros_like(cover)
    for i in range(3):
        np.add.at(bn, back[:, i], fn)
    bn /= np.linalg.norm(bn, axis=1, keepdims=True).clip(1e-9)
    px, py, pz = cover.T
    span = 13.7 if name == "cut" else 5.8
    h = 10.16 if name == "cut" else 6.82
    # Stay in a clean inner patch of the corresponding CC0 rock photograph.
    buv = np.column_stack((0.456 + px * (0.214 / span) + 0.01 * pz, 0.697 - 0.455 * py / h))
    gain = 0.80 + 0.10 * np.sin(8.3 * px / span + py * 0.32) + 0.09 * py / h
    bc = np.column_stack((gain, gain * 0.95, gain * 0.97, np.ones(len(cover))))
    model = dict(pos=np.vstack((p[live], cover)), nrm=np.vstack((n[live], bn)),
                 uv=np.vstack((uv[live], buv)), col=np.vstack((col[live], bc)),
                 idx=np.vstack((front, back + len(live))), material=0)
    _, welded = np.unique(model["pos"], axis=0, return_inverse=True)
    assert not len(edge_loop(welded.ravel()[model["idx"]]))
    images = []
    for image in doc.get("images", []):
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        images.append(blob[start:start + view["byteLength"]])
    dst.parent.mkdir(exist_ok=True, parents=True)
    write_glb(dst, [model], doc["materials"], images)
    print(src.name, len(model["pos"]), "vertices", len(model["idx"]), "triangles")


def talus(src, dst):
    # Direct LOD2 placements dominate the roadside. Raise the dark buried
    # stone ribs within the same shallow gravel patch, retaining all x/z and
    # below-ground samples, then give their sunward facets a lighter tone.
    doc, blob = mesh.read_glb(src)
    prim = doc["meshes"][0]["primitives"][0]
    p, uv, col = [mesh.accessor(doc, blob, prim["attributes"][key])
                  for key in ("POSITION", "TEXCOORD_0", "COLOR_0")]
    tri = mesh.accessor(doc, blob, prim["indices"]).reshape(-1, 3)
    x, y, z = p.T
    rib = np.sin(4.7 * x + 1.4 * z + 0.43) * np.cos(4.1 * z - 0.4 * x)
    h = np.clip(y * 11, 0, 1)
    p[:, 1] += (0.387 - y) * h * (0.36 + 0.23 * rib)
    shade = 0.70 + 0.21 * h + 0.13 * rib
    col[:, :3] *= shade[:, None] * (1.0, 0.94, 0.91)
    face = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    n = np.zeros_like(p)
    for i in range(3):
        np.add.at(n, tri[:, i], face)
    n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-8)
    write_glb(dst, [dict(pos=p, nrm=n, col=col, uv=uv, idx=tri, material=0)], doc["materials"], [])


def far_section_uv(name, positions, tri):
    """Relax the simplified faces onto a continuous part of each scan.

    Decimation bridges separate photo islands. Their original UVs pull
    unrelated rock and dilated border texels across the largest triangles.
    Work on the final low mesh, including its reverse, without new seams.
    """
    p = positions.astype(np.float64)
    x, y, z = p.T
    plane = np.column_stack((x + 0.14 * z, -y + 0.46 * z))
    edges = p[tri[:, 1:]] - p[tri[:, :1]]
    area = np.linalg.norm(np.cross(edges[:, 0], edges[:, 1]), axis=1)

    # Flatten each triangle isometrically. The gradient maps vertex UVs
    # to the local two-dimensional Jacobian on each of those triangles.
    flat = np.linalg.cholesky(edges @ edges.transpose(0, 2, 1))
    basis = np.eye(len(p))
    diff = basis[tri[:, 1:]] - basis[tri[:, :1]]
    grad = (np.linalg.inv(flat) @ diff).reshape(-1, len(p))
    weighted = grad.T * np.repeat(area, 2)
    # Allow folds on oblique returns. A soft anchor to the elevation
    # keeps disconnected faces aligned and constrains overall drift.
    lock = np.bincount(tri.ravel(), np.repeat(area, 3)) * 0.014
    step = np.linalg.solve(weighted @ grad + np.diag(lock), weighted)
    uv = plane
    for _ in range(25):
        u, _, v = np.linalg.svd((grad @ uv).reshape(-1, 2, 2))
        uv = plane + step @ ((u @ v).reshape(-1, 2) - grad @ plane)

    # Footprints fitted against the valid photo islands of the base mesh.
    width, angle, center = {
        "bedrock": (0.24, 195, (0.23564, 0.65291)),
        "buttress": (0.48, 7.5, (0.53473, 0.61769)),
        "cut": (0.48, 315, (0.67273, 0.59295)),
    }[name]
    r = np.deg2rad(angle)
    rotation = np.array([[np.cos(r), np.sin(r)], [-np.sin(r), np.cos(r)]])
    uv = ((uv - uv.mean(0)) / np.ptp(uv, axis=0).max()) @ rotation * width + center
    scale = np.linalg.svd((grad @ uv).reshape(-1, 2, 2), compute_uv=False)
    if not np.all((uv > 0) & (uv < 1)) or np.any(scale[:, 0] > 2 * scale[:, 1]):
        raise ValueError(f"{name}: recheck the far chart against the current scan")
    return uv


def rechart_sections(src, dst):
    """Can also run separately on finished assets, with AO already baked."""
    for name in ("bedrock", "cut", "buttress"):
        file = Path("props/frontier_sections") / f"{name}.lod2.glb"
        doc, blob = mesh.read_glb(src / file)
        prim = doc["meshes"][0]["primitives"][0]
        p, n, col = [mesh.accessor(doc, blob, prim["attributes"][key])
                     for key in ("POSITION", "NORMAL", "COLOR_0")]
        tri = mesh.accessor(doc, blob, prim["indices"]).reshape(-1, 3)
        model = dict(pos=p, nrm=n, col=col, uv=far_section_uv(name, p, tri), idx=tri, material=0)
        (dst / file).parent.mkdir(exist_ok=True, parents=True)
        write_glb(dst / file, [model], doc["materials"], [])


def main(src, dst):
    for level in ("", ".lod1", ".lod2"):
        file = Path("props/frontier_ph") / f"talus{level}.glb"
        (dst / file).parent.mkdir(exist_ok=True, parents=True)
        talus(src / file, dst / file)
    for name in ("cut", "buttress"):
        for level in ("", ".lod1", ".lod2"):
            file = Path("props/frontier_sections") / f"{name}{level}.glb"
            finish_section(name, src / file, dst / file)
    # Bedrock has no reverse pass. Include its unchanged mesh in the
    # finished inputs so all three charts see their final topology.
    bedrock = Path("props/frontier_sections/bedrock.lod2.glb")
    (dst / bedrock).write_bytes((src / bedrock).read_bytes())
    rechart_sections(dst, dst)
    for name in HEIGHT:
        kit = "frontier_bend" if name.startswith("bend_") else "frontier_ph"
        for level in ("", ".lod1", ".lod2"):
            file = Path("props") / kit / f"{name}{level}.glb"
            finish(name, src / file, dst / file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--far-uv", action="store_true")
    parser.add_argument("src", type=Path)
    parser.add_argument("dst", type=Path)
    args = parser.parse_args()
    if args.far_uv:
        rechart_sections(args.src, args.dst)
    else:
        main(args.src, args.dst)
