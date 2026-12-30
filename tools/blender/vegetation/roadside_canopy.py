"""Reconcile reduced race foliage with the authored HD cards.

Run on the original race-branches props root with a separate staging root.
Only the two intermediate foliage meshes are modified. The near models,
impostors, texture atlases, AO, trunks and runtime LOD distances stay intact.
"""
import argparse
import hashlib
from collections import defaultdict
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alpine_frontier_relief import buf, decode, encode, get, put
from construction_finishes import islands

MODELS = (
    "desert_race_road/mesquite", "desert_race_road/sage_b", "desert_race_road/straw",
    "forest_race_road/fir", "forest_race_road/scotch", "forest_race_road/scrub", "forest_race_road/stand",
)
CHECKSUM = "41b7a2067096ff9bbd2ea7b0bc43eb9a3fbe7f19fc995d29c4d1f4e12381b021"


def leaves(raw):
    doc, body = decode(raw)
    pr = doc["meshes"][0]["primitives"][0]
    attrs = pr["attributes"]
    p, n, uv, color = [get(attrs[k], doc, body) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0")]
    t = get(pr["indices"], doc, body).reshape(-1, 3)
    return doc, body, attrs, p, n, uv, color, t


def cards(uv, t):
    labels = islands(t, len(uv))
    for group in np.unique(labels):
        idx = np.flatnonzero(labels == group)
        order = np.lexsort((uv[idx, 1], uv[idx, 0]))
        idx = idx[order]
        yield uv[idx].tobytes(), idx


def match(p, uv, t, ref, ref_uv, ref_t, expansion):
    # A retained card is enlarged about its centre, sometimes followed by
    # a small wind offset. Include corner orientation to disambiguate the
    # two opposite-facing panels of a conifer or a crossed pair of stems.
    charts = defaultdict(list)
    for key, idx in cards(ref_uv, ref_t):
        charts[key].append(idx)
    lookup = {key: np.array(rows) for key, rows in charts.items()}
    result = np.full(len(p), -1, dtype=int)
    for key, idx in cards(uv, t):
        candidates = lookup[key]
        pts = ref[candidates]
        center = pts.mean(axis=1, keepdims=True)
        residual = center + (pts - center) * expansion - p[idx]
        score = np.mean(np.sum(residual ** 2, axis=2), axis=1)
        result[idx] = candidates[np.argmin(score)]
    assert np.all(result >= 0) and np.array_equal(uv, ref_uv[result])
    return result


def edge_fit(card, low, high):
    # Keep each plane intact and preserve its direction. Only the portion
    # of the envelope beyond the crown is allowed to contract.
    a, b = card.min(axis=0), card.max(axis=0)
    target_low = np.maximum(a, low)
    target_high = np.minimum(b, high)
    valid = (b - a > 1e-5) & (target_high - target_low > 0.53 * (b - a))
    scale = np.ones(3)
    scale[valid] = (target_high[valid] - target_low[valid]) / (b[valid] - a[valid])
    changed = valid & ((target_low > a) | (target_high < b))
    fitted = (card - a) * scale + target_low
    return np.where(changed, fitted, card)


def bake(name, source, lod, level):
    _, _, _, ref, ref_n, ref_uv, ref_c, ref_t = leaves(source)
    doc, body, attrs, p, n, uv, color, t = leaves(lod)
    original = p.copy()
    mapping = match(p, uv, t, ref, ref_uv, ref_t, 1.24 if level == 1 else 1.55)
    # The two desert LODs had plain white vertices. Use the same lighting,
    # pigment and root falloff as the near cards, including the ground tufts.
    if name.startswith("desert"):
        n[:] = ref_n[mapping]
        # The straw and sage models lose overlapping sunlit blades as
        # cards drop out. Compensate for that lost coverage so the sparse
        # tufts retain the average tone of a full clump in side views.
        blend = 1.0
        if name.endswith("/straw"):
            blend = 0.43 if level == 1 else 0.31
        elif name.endswith("/sage_b") and level == 2:
            blend = 0.82
        color[:, :3] = np.rint(color[:, :3] * (1 - blend) + ref_c[mapping, :3] * blend)

    span = np.ptp(ref, axis=0)
    margin = span * ([0.025, 0.018, 0.025] if level == 1 else [0.045, 0.028, 0.045])
    for key, idx in cards(uv, t):
        group = p[idx].copy()
        if name.endswith("/stand") and np.ptp(uv[idx, 1]) > 0.90:
            # Whole-tree cards were enlarged like loose leaves. This buried
            # trunks up to 6.26 m and lifted the tips by the same amount.
            group[:, 1] = ref[mapping[idx], 1]
        p[idx] = edge_fit(group, ref.min(axis=0) - margin, ref.max(axis=0) + margin)

    def face(v):
        a, b, c = v[t].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    old, new = face(original), face(p)
    assert (p.min(0) >= original.min(0) - 1e-5).all() and (p.max(0) <= original.max(0) + 1e-5).all()
    assert np.all(np.sum(old * new, axis=1) > 0)
    area = np.linalg.norm(new, axis=1) / np.linalg.norm(old, axis=1)
    assert area.min() > 0.30
    chunks = [buf(i, doc, body) for i in range(len(doc["bufferViews"]))]
    for attr, values in (("POSITION", p), ("NORMAL", n), ("COLOR_0", color)):
        put(doc, chunks, attrs[attr], values)
    out = encode(doc, chunks)
    _, _, _, pos, normals, texcoord, rgb, triangles = leaves(out)
    assert np.array_equal(pos, p) and np.array_equal(texcoord, uv) and np.array_equal(t, triangles)
    assert np.array_equal(rgb, color) and np.array_equal(normals, n)
    print(name, level, len(t), np.ptp(original, axis=0).round(2), np.ptp(p, axis=0).round(2),
          "adjusted vertices", int(np.any(original != p, axis=1).sum()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve():
        ap.error("Keep the original assets separate")
    digest = hashlib.sha256()
    for name in MODELS:
        for f in sorted(args.source.glob(name + ".hd*.glb")):
            digest.update(f.read_bytes())
    if digest.hexdigest() != CHECKSUM:
        raise ValueError("Unexpected model set. Verify the original card export.")
    for name in MODELS:
        src = (args.source / (name + ".hd.glb")).read_bytes()
        for level in (1, 2):
            file = name + f".hd.lod{level}.glb"
            lod = (args.source / file).read_bytes()
            result = bake(name, src, lod, level)
            out = args.output / file
            if args.check:
                assert out.read_bytes() == result, out
            else:
                if out.exists() and out.read_bytes() not in (lod, result):
                    raise ValueError("Edited output " + file)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(result)


if __name__ == "__main__":
    main()
