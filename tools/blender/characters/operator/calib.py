import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REGIONS = json.load(open(os.path.join(HERE, "regions.json")))


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def stats(img, mask, boxes):
    px = []

    for x0, y0, x1, y1 in boxes:
        p = img[y0:y1, x0:x1].reshape(-1, 3)
        m = mask[y0:y1, x0:x1].reshape(-1)
        px.append(p[m])

    p = np.concatenate(px)

    if len(p) == 0:
        return None

    srgb = p.mean(0)
    lum = float(srgb @ np.array((0.3, 0.59, 0.11)))
    sat = float((srgb.max() - srgb.min()) / max(srgb.max(), 1e-3))

    return {"rgb": [round(float(v), 4) for v in srgb], "lin": [float(v) for v in lin(p).mean(0)], "lum": round(lum, 4), "sat": round(sat, 4)}


def main():
    ref_img = np.asarray(Image.open(os.path.join(HERE, "ref", "front.png")).convert("RGB"), np.float32) / 255
    ref_mask = np.asarray(Image.open(os.path.join(HERE, "ref", "front_matte.png")).convert("L")) > 127
    ren = Image.open(sys.argv[1]).convert("RGB").resize((ref_img.shape[1], ref_img.shape[0]), Image.LANCZOS)
    ren = np.asarray(ren, np.float32) / 255
    bg = np.array((0.105, 0.133, 0.2), np.float32)
    ren_mask = np.abs(ren - ren[2, 2]).max(2) > 0.03
    out = {}
    rows = []

    for name, spec in REGIONS.items():
        r = stats(ref_img, ref_mask, spec["boxes"])
        g = stats(ren, ren_mask, spec.get("model_boxes", spec["boxes"]))

        if r is None or g is None:
            continue

        gain = [float(np.clip(a / max(b, 1e-4), 0.4, 2.5)) for a, b in zip(r["lin"], g["lin"])]
        out[name] = {"parts": spec["parts"], "ref": r, "model": g, "gain": gain}
        dl = (g["lum"] - r["lum"]) / max(r["lum"], 1e-3) * 100
        ds = (g["sat"] - r["sat"]) / max(r["sat"], 1e-3) * 100
        rows.append(f"| {name} | {r['lum']:.3f} / {r['sat']:.2f} | {g['lum']:.3f} / {g['sat']:.2f} | {dl:+.0f}% / {ds:+.0f}% |")

    json.dump(out, open(sys.argv[2], "w"), indent=1)
    print("| Region | Reference lum / sat | Model lum / sat | Delta |")
    print("| --- | --- | --- | --- |")
    print("\n".join(rows))


main()
