"""Sculpt the two columnar cacti and two prickly pears at every desktop mesh tier.

Run with the original polish-20261230/cactus-form root and an output prop
root. Preserve bounds, triangles, UVs, colours, AO order and spine cards.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from alpine_frontier_relief import decode

MODELS = ["frontier/cactus", "frontier/pear", "frontier/saguaro", "frontier_bend/bend_cactus"]
DIGEST = "aaff930ab983be92201db97bcdd7ad44435386f66cd0a8110b5a80689dffaa16"


def form(name, p):
    # Continuous object-space deformation keeps disconnected seams and the
    # separate flowers, fruits and spine strips following the parent plant.
    x, y, z = p.T
    if name in ("pear", "bend_cactus"):
        span = 1.0 if name == "pear" else 0.61
        u, v, w = x / span, y / span, z / span
        # Pads cup towards the sun. Vary their twist and fullness across
        # growth nodes instead of bending the entire cluster in one plane.
        twist = 0.059 * np.sin(6.5 * u + 2.5 * v) + 0.026 * np.sin(8.2 * v - u)
        cup = 0.023 * np.sin(8.1 * u - 4.8 * v) * np.sin(5.1 * v)
        dz = twist + cup + w * (0.14 * np.sin(8.3 * u + 3.7 * v))
        dx = 0.041 * np.sin(5.1 * v) * np.cos(4.7 * u) + 0.11 * w
        dy = 0.029 * np.sin(6.5 * u + 0.72) * np.sin(3.7 * v) - 0.09 * w
        strength = 0.74 if name == "pear" else 0.83
        return p + span * strength * np.stack((dx, dy, dz), axis=1)

    tall = name == "saguaro"
    h = 4.452 if tall else 3.217
    radius = 0.238 if tall else 0.184
    t = y / h
    # Broaden the shoulder below the elbow, narrow the older base, and
    # make each arm grow away from the trunk at a slightly different angle.
    lean = (0.071 if tall else -0.055) * (np.sin(3.9 * t) - 0.23 * t)
    arm = np.tanh(3.2 * x)
    dx = lean + arm * (0.031 * np.cos(5.7 * t) + 0.027 * t)
    dz = 0.019 * np.sin(4.1 * t) + 0.044 * arm * t + 0.016 * np.cos(5.0 * x + 2 * t)
    dy = (0.090 if tall else -0.084) * arm * np.sin(2.5 * t)
    # Low-amplitude fluting on actual cross-section vertices. Attenuate
    # on the narrow crown and at the arms, where the rings turn sideways.
    r = np.hypot(x, z)
    phase = np.arctan2(x, z) * (9 if tall else 8) + 0.55 * t
    rib = 0.028 * np.cos(phase) * np.exp(-(((r / radius - 0.91) / 0.34) ** 2))
    return p + np.stack((dx + rib * x, dy, dz + rib * z), axis=1)


def sculpt(name, points, normals, triangles):
    p = points.astype("f8")
    n = normals.astype("f8")
    q = form(name, p)
    # Keep each primitive's accessor bounds exactly. The spikes in the
    # reduced meshes have deliberately extended cards for distant coverage.
    scale = np.ptp(p, axis=0) / np.ptp(q, axis=0)
    after = ((q - q.min(0)) * scale + p.min(0)).astype("f4")
    assert np.array_equal(after.min(0), points.min(0)) and np.array_equal(after.max(0), points.max(0))
    # Inverse transpose transports the original artist's split normals,
    # without welding the pad rims or hardening the card seams.
    step = 0.00001
    jac = np.stack(
        [(form(name, p + e) - form(name, p - e)) * scale / (2 * step) for e in np.eye(3) * step], axis=1
    )
    assert np.all(np.linalg.det(jac) > 0)
    new = np.linalg.solve(jac, n[..., None])[..., 0]

    a, b, c = triangles.T

    def faces(v):
        return np.cross(v[b] - v[a], v[c] - v[a])

    old_face, new_face = faces(p), faces(after.astype("f8"))
    # Spine strips use the radial growth direction (tangent to each
    # strip) for lighting. Transport those directions as tangent vectors.
    old_area = np.linalg.norm(old_face, axis=1)
    new_area = np.linalg.norm(new_face, axis=1)
    assert np.all(np.sum(old_face * new_face, axis=1) > 0.35 * old_area * new_area)
    assert np.all(new_area > 0.24 * old_area)
    if np.max(abs(np.sum(old_face * n[triangles].mean(1), axis=1) / old_area)) < 0.08:
        new = (jac.transpose(0, 2, 1) @ n[..., None])[..., 0]
    new /= np.linalg.norm(new, axis=1, keepdims=True)
    oriented = np.sum(new_face * new[triangles].mean(1), axis=1)
    old = np.sum(old_face * n[triangles].mean(1), axis=1)
    faults = (old > 0.1 * old_area) & (oriented <= 0)
    assert not faults.any()
    print(name, len(triangles), int(faults.sum()), np.linalg.norm(after - p, axis=1).max().round(3))
    points[:] = after
    normals[:] = new


def bake(name, source):
    doc, data = decode(source)
    result = bytearray(source)

    def array(i):
        ac = doc["accessors"][i]
        bv = doc["bufferViews"][ac["bufferView"]]
        offset = len(result) - len(data) + bv.get("byteOffset", 0) + ac.get("byteOffset", 0)
        width = {"VEC3": 3, "SCALAR": 1}[ac["type"]]
        dtype = np.dtype({5126: "<f4", 5123: "<u2", 5125: "<u4"}[ac["componentType"]])
        assert bv.get("byteStride", width * dtype.itemsize) == width * dtype.itemsize
        return np.ndarray((ac["count"], width), dtype, result, offset)

    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            attrs = pr["attributes"]
            sculpt(name, array(attrs["POSITION"]), array(attrs["NORMAL"]), array(pr["indices"]).reshape(-1, 3))
    return bytes(result)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve():
        ap.error("staging folder must differ from source")
    files = [p for f in MODELS for p in sorted(args.source.glob(f + ".hd*.glb")) if "impostor" not in p.name]
    digest = hashlib.sha256()
    for p in files:
        digest.update(p.read_bytes())
    if digest.hexdigest() != DIGEST:
        raise ValueError("Unexpected cactus revision or LOD set")
    for p in files:
        target = args.output / p.relative_to(args.source)
        raw = p.read_bytes()
        result = bake(p.name.split(".")[0], raw)
        if args.check:
            assert target.read_bytes() == result, target
        else:
            if target.exists() and target.read_bytes() not in (raw, result):
                raise ValueError("Edited output: " + str(target))
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(result)


if __name__ == "__main__":
    main()
