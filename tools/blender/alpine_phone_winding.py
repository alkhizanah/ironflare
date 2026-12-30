"""Match the Alpine phone fixtures to the outward surfaces of their HD meshes.

Run with round-surfaces-20261230/alpine and the Alpine asset directory.
Use --check to verify. Requires NumPy and Pillow. The source hash covers
the four tiers of every selected asset, including untouched silhouettes.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from alpine_fixtures import TIERS, components
from alpine_frontier_relief import decode, get

SOURCE = "e3649c4d51e249765427485386f416b82f325ef9e9e6a2af61f1735c587d07d5"
NAMES = ("cone", "lantern", "poles", "post", "rails", "stool")


def repair(source, name):
    doc, body = decode(source)
    pr = doc["meshes"][0]["primitives"][0]
    attrs = pr["attributes"]
    pos, nrm, uv = [get(attrs[k], doc, body) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
    faces = get(pr["indices"], doc, body).reshape(-1, 3)
    count = 0
    for ids in components(pos, faces):
        # Lower half of the atlas is reserved for snow. Keep the lantern
        # housing, glass and rods apart from its support and bracket.
        p = pos[ids]
        if uv[ids, 1].mean() > 0.5 or (name == "lantern" and np.ptp(p, axis=0).max() < 0.34):
            continue
        use = np.isin(faces[:, 0], ids)
        a, b, c = (pos[faces[use]] - (p.min(0) + p.max(0)) * 0.5).transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        # At the longest range some poles reduce to two-sided sheets.
        # Leave those and the ambiguous far rail silhouette alone.
        inward = (a * normal).sum(axis=1) < 0
        if inward.mean() < 0.85:
            continue
        if not ((normal * nrm[faces[use]].mean(axis=1)).sum(axis=1) > 0).all():
            raise ValueError("Unexpected normal split")
        faces[use] = faces[use][:, [0, 2, 1]]
        nrm[ids] *= -1
        count += int(use.sum())
    raw = bytearray(source)
    for acc, data in [(attrs["NORMAL"], nrm), (pr["indices"], faces)]:
        accessor = doc["accessors"][acc]
        view = doc["bufferViews"][accessor["bufferView"]]
        offset = len(raw) - len(body) + view.get("byteOffset", 0)
        if accessor.get("byteOffset", 0) or view["byteLength"] != data.nbytes:
            raise ValueError("Expected a packed buffer")
        raw[offset : offset + data.nbytes] = data.tobytes()
    return raw, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = sorted(args.source / f"{name}.ph{tier}.glb" for name in NAMES for tier in TIERS)
    sha = hashlib.sha256()
    for f in files:
        sha.update(f.read_bytes())
    if sha.hexdigest() != SOURCE:
        raise SystemExit("Unexpected phone fixture export")
    for f in files:
        output, count = repair(f.read_bytes(), f.name.split(".")[0])
        dest = args.output / f.name
        if args.check:
            if dest.read_bytes() != output:
                raise SystemExit(f"Invalid output: {dest}")
        elif count:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(output)
        print(f.name, count)


if __name__ == "__main__":
    main()
