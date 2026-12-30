import ctypes
import io
import json
import struct
import sys
from pathlib import Path

import meshoptimizer as mo
import numpy as np
from PIL import Image

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent), str(here.parent / "lods")]
import fitlod
import swat_paint as sp

WORK, NAME, OUT = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
SIZE, REF = ctypes.c_size_t, ctypes.c_void_p
mo.simplifier.lib.meshopt_simplifyWithAttributes.argtypes = [REF, REF, SIZE, REF, SIZE, SIZE, REF, SIZE, REF, SIZE, REF, SIZE, ctypes.c_float, ctypes.c_uint, REF]
mo.simplifier.lib.meshopt_simplifyWithAttributes.restype = SIZE
KEYS = ("POSITION", "NORMAL", "TEXCOORD_0", "COLOR_0", "JOINTS_0", "WEIGHTS_0")


def write(path, doc, blob, data, index, image=None):
    keep = json.loads(json.dumps(doc))
    out, views, acc = bytearray(), [], []
    old = doc["accessors"]

    def view(raw, **more):
        while len(out) % 4:
            out.append(0)

        views.append({"buffer": 0, "byteOffset": len(out), "byteLength": len(raw), **more})
        out.extend(raw)

        return len(views) - 1

    prim = doc["meshes"][0]["primitives"][0]
    attrs = {}

    for k in KEYS:
        a = {q: old[prim["attributes"][k]][q] for q in ("componentType", "type", "normalized") if q in old[prim["attributes"][k]]}
        a |= {"bufferView": view(data[k].tobytes(), target=34962), "count": len(data[k])}

        if k == "POSITION":
            a |= {"min": data[k].min(0).tolist(), "max": data[k].max(0).tolist()}

        attrs[k] = len(acc)
        acc.append(a)

    acc.append({"bufferView": view(index.astype("<u2").tobytes(), target=34963), "componentType": 5123, "count": len(index), "type": "SCALAR"})
    keep["meshes"][0]["primitives"] = [{"attributes": attrs, "indices": len(acc) - 1, "material": 0}]
    binds = sp.accessor(doc, blob, doc["skins"][0]["inverseBindMatrices"])
    acc.append({"bufferView": view(binds.tobytes()), "componentType": 5126, "count": len(binds), "type": "MAT4"})
    keep["skins"][0]["inverseBindMatrices"] = len(acc) - 1

    if image is None:
        for k in ("images", "textures", "samplers"):
            keep.pop(k, None)

        keep["materials"][0]["pbrMetallicRoughness"].pop("baseColorTexture", None)
    else:
        keep["images"] = [{"bufferView": view(image), "mimeType": "image/jpeg", "name": "body"}]

    while len(out) % 4:
        out.append(0)

    keep["accessors"], keep["bufferViews"], keep["buffers"] = acc, views, [{"byteLength": len(out)}]
    text = json.dumps(keep, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(out)) + struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(out), 0x004E4942) + bytes(out))


doc, blob = sp.read(str(OUT / f"{NAME}.glb"))
prim = doc["meshes"][0]["primitives"][0]
data = {k: sp.accessor(doc, blob, prim["attributes"][k]) for k in KEYS}
tris = sp.accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.uint32)
side = np.load(WORK / f"{NAME}_faces.npz")
pos = data["POSITION"]
group = np.unique(side["part"] * 2 + (pos[tris].mean(1)[:, 0] < 0), return_inverse=True)[1]
e = pos[tris]
area = np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1) / 2
score = np.bincount(group, area * np.maximum(side["open"], 0.3))
attrs = np.ascontiguousarray(np.concatenate((data["NORMAL"], data["TEXCOORD_0"] * 2), 1), np.float32)


def shrink(idx, target, weights):
    for flags in (0, mo.SIMPLIFY_PRUNE):
        out = np.zeros(len(idx), np.uint32)
        n = mo.simplify_with_attributes(out, idx, pos, attrs, weights, target_index_count=target * 3, target_error=1.0, options=flags | mo.SIMPLIFY_SPARSE)

        if n <= target * 3 * 1.05:
            break

    return out[:n]


def reduce(target, dark, each):
    weights = np.array((0.25, 0.25, 0.25, 0.3, 0.3), np.float32)
    keep = side["open"] > dark

    if each == 0:
        best = shrink(np.ascontiguousarray(tris[keep].ravel()), target, weights)
    else:
        best = tris[keep & np.isin(group, np.argsort(-score)[: target // each])].ravel()

    used, index = np.unique(best, return_inverse=True)
    order = np.zeros(len(index), np.uint32)
    mo.optimize_vertex_cache(order, np.ascontiguousarray(index.ravel(), np.uint32), len(index), len(used))

    return {k: np.ascontiguousarray(v[used]) for k, v in data.items()}, order


view = doc["bufferViews"][doc["images"][0]["bufferView"]]
picture = Image.open(io.BytesIO(bytes(blob[view["byteOffset"] : view["byteOffset"] + view["byteLength"]]))).convert("RGB")
buf = io.BytesIO()
picture.resize((1536, 1536), Image.LANCZOS).save(buf, "JPEG", quality=92, subsampling=0, optimize=True)

for suffix, target, dark, each, image in (
    (".lod1", 5000, 0.12, 0, None),
    (".lod2", 2000, 0.12, 13, None),
    (".lod3", 1200, 0.14, 9, None),
    (".phone", 5000, 0.12, 0, buf.getvalue()),
):
    fresh, index = reduce(target, dark, each)

    if each == 0:
        write(OUT / f"{NAME}{suffix}.glb", doc, blob, fresh, index, image)
    else:
        rough = WORK / "rough"
        rough.mkdir(exist_ok=True)
        write(rough / f"{NAME}.glb", doc, blob, fresh, index, buf.getvalue())
        print(suffix, "from", len(index) // 3, fitlod.build(rough, rough, NAME, 9, target))
        (rough / f"{NAME}.lod9.glb").replace(OUT / f"{NAME}{suffix}.glb")
        continue

    print(suffix, len(index) // 3, "tris", len(fresh["POSITION"]), "verts")

for k in (1, 2, 3):
    (OUT / f"{NAME}.phone.lod{k}.glb").write_bytes((OUT / f"{NAME}.lod{min(k + 1, 3)}.glb").read_bytes())
