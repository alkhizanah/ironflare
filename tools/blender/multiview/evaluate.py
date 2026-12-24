import argparse
import io
import json
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")

import numpy as np
from PIL import Image

import core
import glb
import review


def read(path):
    import struct

    data = Path(path).read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + size])
    blob = data[28 + size :]

    def take(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]

        return np.frombuffer(blob, kind, a["count"] * wide, view["byteOffset"]).reshape(-1, wide)

    prim = doc["meshes"][0]["primitives"][0]
    at = prim["attributes"]
    back = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1).astype(np.float32)
    uv = take(at["TEXCOORD_0"])
    view = doc["bufferViews"][doc["images"][0]["bufferView"]]
    img = Image.open(io.BytesIO(blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]])).convert("RGB")

    return back(take(at["POSITION"])), back(take(at["NORMAL"])), np.column_stack([uv[:, 0], 1 - uv[:, 1]]), take(prim["indices"]).reshape(-1, 3).astype(np.int32), np.asarray(img, np.float32) / 255


def outer(scene, dims):
    rng = np.random.default_rng(0)
    centre, reach = np.array([0, 0, dims[2] / 2]), float(np.linalg.norm(dims))
    points = []

    for i in range(48):
        z = 0.98 - 1.13 * (i + 0.5) / 48
        a = i * 2.39996
        d = np.array([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z])
        q = rng.normal(size=(6000, 3))
        q -= (q @ d)[:, None] * d
        q /= np.linalg.norm(q, axis=1)[:, None]
        q = centre + q * reach * 0.55 * np.sqrt(rng.random((6000, 1))) + d * reach
        tri, _, t = scene.cast(q, np.broadcast_to(-d, q.shape))
        ok = tri >= 0
        points.append(q[ok] - d * t[ok][:, None])

    return np.concatenate(points)


def main():
    p = argparse.ArgumentParser(description="Compare a rebuilt model with the true one from views that were not in the input.")
    p.add_argument("truth")
    p.add_argument("model")
    p.add_argument("--out", required=True)
    p.add_argument("--label", default="")
    args = p.parse_args()
    truth, out = Path(args.truth), Path(args.out)
    meta = json.loads((truth / "meta.json").read_text())
    dims = meta["dims"]
    v, n, uv, f, img = read(args.model)
    model = review.Model(v, n, uv, f, img)
    reach = 2 * float(np.linalg.norm(dims))
    rows, table = [], {}

    for name, cam in meta["unseen"].items():
        want = np.asarray(Image.open(truth / "unseen" / f"{name}.png").convert("RGBA"), np.float32) / 255
        got, hit = review.picture(model, cam["az"], cam["el"], cam["centre"], cam["span"], cam["res"], reach, False, 2)
        overlap, error = review.scores(got, hit, want[..., :3], want[..., 3] > 0.5)
        clay, _ = review.picture(model, cam["az"], cam["el"], cam["centre"], cam["span"], cam["res"], reach, True, 2)
        table[name] = (overlap, error)
        rows.append(review.strip([review.over(want[..., :3], want[..., 3]), got, clay], [f"{name}: true object", f"model, overlap {overlap:.3f}, colour error {error:.1f}", "model without texture"], cam["res"]))

    out.parent.mkdir(parents=True, exist_ok=True)
    half = len(rows) // 2
    left, right = review.stack(rows[:half]), review.stack(rows[half:])
    sheet = Image.new("RGB", (left.width + right.width, left.height))
    sheet.paste(left, (0, 0))
    sheet.paste(right, (left.width, 0))
    sheet.save(out)
    data = np.load(truth / "truth.npz")
    real, big = core.Scene(data["verts"], data["faces"]), max(dims)
    a, _, _ = model.scene.nearest(outer(real, dims))
    b, _, _ = real.nearest(outer(model.scene, dims))
    values = np.array(list(table.values()))
    result = {
        "label": args.label,
        "overlap_mean": float(values[:, 0].mean()),
        "overlap_worst": float(values[:, 0].min()),
        "colour_mean": float(values[:, 1].mean()),
        "colour_worst": float(values[:, 1].max()),
        "distance_mean_percent": float(50 * (a.mean() + b.mean()) / big),
        "distance_p95_percent": float(100 * max(np.percentile(a, 95), np.percentile(b, 95)) / big),
        "triangles": len(f),
        "views": {k: [round(x, 4) for x in r] for k, r in table.items()},
    }
    out.with_suffix(".json").write_text(json.dumps(result, indent=1))
    print(f"{args.label:16} overlap {result['overlap_mean']:.3f} worst {result['overlap_worst']:.3f}  colour {result['colour_mean']:.1f} worst {result['colour_worst']:.1f}  distance {result['distance_mean_percent']:.2f}% p95 {result['distance_p95_percent']:.2f}%  {len(f)} tris")


main()
