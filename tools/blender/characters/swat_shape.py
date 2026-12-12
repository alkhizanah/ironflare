import json
import os
import struct
import sys

import numpy as np

import swat_paint as sp

BONES = {"upper": ("DEF-upper_arm", "DEF-forearm"), "forearm": ("DEF-forearm", "DEF-hand"), "thigh": ("DEF-thigh", "DEF-shin"), "shin": ("DEF-shin", "DEF-foot")}


def save(path, doc, blob):
    js = json.dumps(doc, separators=(",", ":")).encode()

    while len(js) % 4:
        js += b" "

    total = 28 + len(js) + len(blob)
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


def grow(doc, blob, bulk, drop):
    skin = doc["skins"][0]
    names = [doc["nodes"][k]["name"] for k in skin["joints"]]
    ibm = sp.accessor(doc, blob, skin["inverseBindMatrices"])
    heads = {n: np.linalg.inv(m.reshape(4, 4).T)[:3, 3] for n, m in zip(names, ibm)}
    out = bytearray(blob)

    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            pos = sp.accessor(doc, blob, attrs["POSITION"]).astype(np.float64)
            ids = sp.accessor(doc, blob, attrs["JOINTS_0"])
            weights = sp.accessor(doc, blob, attrs["WEIGHTS_0"]).astype(np.float64)
            weights /= np.maximum(weights.sum(1), 1e-9)[:, None]
            share = lambda words: sum((weights * np.isin(ids, [i for i, n in enumerate(names) if n.startswith(words)])).T)
            move = np.zeros_like(pos)
            x, y, z = pos.T

            if bulk:
                for side in (".L", ".R"):
                    for key, amount in (("upper", 0.085), ("forearm", 0.03), ("thigh", 0.075), ("shin", 0.065)):
                        bone, child = BONES[key]
                        a, b = heads[bone + side], heads[child + side]
                        axis = (b - a) / np.linalg.norm(b - a)
                        rel = pos - a
                        radial = rel - np.outer(rel @ axis, axis)
                        w = sum((weights * (ids == names.index(bone + side))).T)

                        if key == "upper":
                            k = amount + 0.035 * (1 - sp.smooth(0.26, 0.4, np.abs(x)))
                        else:
                            k = np.full(len(pos), amount)

                        move += radial * (k * w)[:, None]

                torso = np.clip(share(("DEF-spine", "DEF-shoulder", "DEF-hips")), 0, 1)
                chest = torso * sp.smooth(0.99, 1.09, y) * (1 - sp.smooth(1.44, 1.51, y))
                hips = torso * sp.smooth(0.8, 0.9, y) * (1 - sp.smooth(0.99, 1.09, y))
                move[:, 2] += (z + 0.015) * (0.1 * chest + 0.05 * hips)
                broad = torso * sp.smooth(1.2, 1.38, y) * (1 - sp.smooth(1.49, 1.54, y))
                move[:, 0] += x * (0.05 * broad + 0.025 * chest + 0.02 * hips)
                pad = np.clip(share(("DEF-shin",)), 0, 1) * sp.smooth(0.43, 0.47, y) * (1 - sp.smooth(0.6, 0.64, y)) * sp.smooth(0.045, 0.07, z)
                cx = np.sign(x) * 0.089
                move[:, 0] += (x - cx) * 0.07 * pad
                move[:, 1] += (y - 0.535) * 0.06 * pad
                move[:, 2] += 0.006 * pad
                foot = np.clip(share(("DEF-foot", "DEF-toe")), 0, 1) * (1 - sp.smooth(0.18, 0.27, y))
                move[:, 0] += (x - cx) * 0.11 * foot
                move[:, 2] += (z - 0.03) * 0.045 * foot
                move[:, 1] += y * 0.04 * foot * (y < 0.12)

            if drop:
                head = np.clip(share(("DEF-head",)), 0, 1)
                move[:, 1] -= drop * head

            new = (pos + move).astype(np.float32)
            a = doc["accessors"][attrs["POSITION"]]
            v = doc["bufferViews"][a["bufferView"]]
            start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
            assert not v.get("byteStride") or v["byteStride"] == 12
            out[start : start + new.nbytes] = new.tobytes()
            a["min"] = new.min(0).tolist()
            a["max"] = new.max(0).tolist()
            print("MOVED", int((np.abs(move).max(1) > 1e-5).sum()), "max", round(float(np.linalg.norm(move, axis=1).max()), 4))

    return bytes(out)


def main():
    textured = os.path.expanduser(sys.argv[1])
    dst = os.path.expanduser(sys.argv[2])
    bulk = int(sys.argv[3])
    drop = float(sys.argv[4])
    os.makedirs(dst, exist_ok=True)

    for name in ("swat.glb", "swat.lod1.glb", "swat.lod2.glb"):
        src = os.path.join(textured, name)

        if not os.path.exists(src):
            src = os.path.join(sp.SRC, name)

        doc, blob = sp.read(src)
        save(os.path.join(dst, name), doc, grow(doc, blob, bulk, drop))

    for name in ("swat.m1.etc", "swat.mask.png", "swat.mask.etc", "swat.parts", "vmhands_swat.jpg", "vmhands_swat.etc"):
        open(os.path.join(dst, name), "wb").write(open(os.path.join(textured, name), "rb").read())


main()
