"""Repair the Construction bulk bag and excavated sand pile in a separate props directory.

Pass the unmodified desktop props root, then the output root. Requires NumPy.
Only the bag POSITION stream and sand TEXCOORD_0 stream are replaced.
"""

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

original = {
    "bag.hd.glb": "76e3e927d73ec3d6553fcbeaf0011be6d33ff6a6e85ed4af274ccdbe1a1ae01f",
    "sand.hd.glb": "b157e5382a44e4ec754ec165ebf6579b4114577a78432f917ce029e8213c0f70",
}


def bag(v, uv):
    """Separate inside cloth, handles and outer skin while keeping shared seams welded."""
    verts, inv = np.unique(v, axis=0, return_inverse=True)
    inv = inv.ravel()
    u, w = (uv.astype("f8") * 1024).T
    lining = (u < 566) & (w >= 870) & (w < 981)
    ids = inv[lining]
    gain = np.clip((w[lining] - 870.5) / 12, 0, 1)
    gain *= gain * (3 - 2 * gain)
    gain *= np.clip((1006 - w[lining]) / 45, 0.33, 1)
    cent = verts[ids][:, [0, 2]]
    delta = np.zeros_like(verts)
    delta[ids[:, None], [0, 2]] = -0.017 * gain[:, None] * (cent / 0.45) ** 5
    inside = (u > 961) & (w >= 181) & (w <= 724)
    ids = inv[inside]
    p = verts[ids]
    tangent = (abs(p[:, 0]) - abs(p[:, 2])) * 0.5
    delta[ids, 0] = -0.128 * tangent * np.sign(p[:, 0])
    delta[ids, 2] = 0.128 * tangent * np.sign(p[:, 2])
    delta[ids, 1] = -0.08 * np.maximum(p[:, 1] - 1.01, 0)
    handles = (u >= 878) & ~((w < 863) & (u < 879))
    hid = np.unique(inv[handles])
    pos = verts[hid]
    off = 0.015 * np.clip((0.968 - pos[:, 1]) / 0.078, 0, 1)
    delta[hid[:, None], [0, 2]] += off[:, None] * (pos[:, [0, 2]] / 0.455) ** 5
    corners = (w >= 870) & (w < 880) & (u < 566)
    cornerids = np.unique(inv[corners])
    x, y, z = verts[cornerids].T
    s = np.clip((np.minimum(abs(x), abs(z)) - 0.306) / 0.076, 0, 1)
    delta[cornerids, 1] += 0.75 * s * np.clip(0.902 - y, 0, 0.012)
    delta[inv[2156], 2] += 0.009
    delta[inv[858], 0] -= 0.006
    delta[inv[81], 0] += 0.0015
    return (verts + delta)[inv]


def relax(v, uv, ix, rounds=250, density=236.0):
    """Fit intrinsically flattened triangles using local rotations and a weighted edge solve."""
    uv = uv.astype("f8") * 1024
    v = v.astype("f8")
    mesh = ix[(uv[ix, 1] < 960).all(1)].astype("i4")
    left = mesh[:, 0]
    right = mesh[:, 1]
    top = mesh[:, 2]
    a = v[right] - v[left]
    b = v[top] - v[left]
    length = np.linalg.norm(a, axis=1)
    dot = np.einsum("ij,ij->i", a, b)
    area = np.linalg.norm(np.cross(a, b), axis=1)
    pos = (
        np.column_stack([np.zeros(len(mesh)), length, (dot - 1j * area) / length])
        * density
    )
    goal = np.roll(pos, -1, axis=1) - pos
    center = uv[:, 0] + 1j * uv[:, 1]
    mapping = center.copy()
    distance = np.hypot((uv[:, 0] - 679) / 270, (uv[:, 1] - 608) / 261)
    ww = np.clip((1.48 - distance) * 2.8, 0, 1)
    ww *= ww * (3 - 2 * ww)
    edge = np.minimum(956 - uv[:, 1], 1001 - uv[:, 0])
    fade = np.clip(edge / 120, 0, 1)
    ww *= fade * fade * (3 - 2 * fade)
    ww[uv[:, 1] >= 959] = 0
    forward = np.roll(mesh, -1, axis=1)
    left = mesh.ravel()
    right = forward.ravel()
    weight = (area[:, None] / np.maximum(1e-8, abs(goal) ** 2 / density**2)).clip(
        0.2, 3.5
    )
    weight = weight.ravel()

    def pool(ids, z):
        return np.bincount(ids, z.real, minlength=len(v)) + 1j * np.bincount(
            ids, z.imag, minlength=len(v)
        )

    deg = np.bincount(left, weight, minlength=len(v)) + np.bincount(
        right, weight, minlength=len(v)
    )
    for it in range(rounds):
        edges = (mapping[right] - mapping[left]).reshape(-1, 3)
        rot = np.sum(edges * goal.conj(), axis=1)
        rot /= np.maximum(abs(rot), 1e-10)
        desired = (rot[:, None] * goal).ravel()
        z = pool(right, weight * desired) - pool(left, weight * desired)
        for _ in range(3):
            target = (
                z
                + pool(right, mapping[left] * weight)
                + pool(left, mapping[right] * weight)
            ) / np.maximum(deg, 1e-9)
            mapping += 0.75 * (target - mapping) * ww
    return np.stack([mapping.real, mapping.imag], axis=1) / 1024


def untangle(v, uv, ix):
    """Project undersized and flipped UV faces back to positive texel density."""
    uv = uv.astype("f8") * 1024
    region = ix[(uv[ix, 1] < 960).all(1)]
    xyz = v[region].astype("f8")
    area = np.linalg.norm(
        np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1
    )
    for it in range(220):
        p = uv[region]
        ab = p[:, 1] - p[:, 0]
        ac = p[:, 2] - p[:, 0]
        deficit = (ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]) + area * max(
            10000, 29500 - 160 * it
        )
        mask = deficit > 1e-5
        if not mask.any():
            break
        f = p[mask]
        e = np.roll(f, -1, 1) - np.roll(f, 1, 1)
        grad = e[:, :, ::-1] * np.array([-1.0, 1.0])
        amount = deficit[mask] / np.maximum(1e-12, (grad**2).sum((1, 2)))
        delta = grad * amount[:, None, None]
        np.add.at(uv, region[mask], delta * 0.74)
    return uv / 1024


def repair(source, output):
    data = bytearray(source.read_bytes())
    length = struct.unpack_from("<I", data, 12)[0]
    info = json.loads(data[20 : 20 + length])

    def stream(index):
        view = info["bufferViews"][index]
        start = length + 28 + view["byteOffset"]
        return memoryview(data)[start : start + view["byteLength"]]

    digest = hashlib.sha256()
    for i in (0, 2, 4):
        digest.update(stream(i))
    if digest.hexdigest() != original[source.name]:
        raise ValueError(f"Unexpected mesh or UV layout in {source}")
    pos = np.frombuffer(stream(0), dtype="<f4").reshape(-1, 3)
    uv = np.frombuffer(stream(2), dtype="<f4").reshape(-1, 2)
    indices = np.frombuffer(stream(4), dtype="<u2").reshape(-1, 3)
    if source.name == "bag.hd.glb":
        result = bag(pos, uv)
        if not np.array_equal(pos.min(0), result.min(0)) or not np.array_equal(
            pos.max(0), result.max(0)
        ):
            raise ValueError("Bag bounds changed")
        pos[:] = result
    else:
        updated = untangle(pos, relax(pos, uv, indices), indices).astype("<f4")
        pile = indices[(uv[indices, 1] < 960 / 1024).all(1)]
        a, b, c = updated[pile].transpose(1, 0, 2)
        edge = b - a
        side = c - a
        if np.any(edge[:, 0] * side[:, 1] >= edge[:, 1] * side[:, 0]) or not np.all(
            (updated >= 0) & (updated <= 1)
        ):
            raise ValueError("Invalid sand UV chart")
        uv[:] = updated
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_bytes(data)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Keep an original copy of each source mesh")
    for name in original:
        path = Path("construction") / name
        repair(source / path, output / path)
