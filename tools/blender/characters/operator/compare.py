import json
import os
import sys

import numpy as np
from PIL import Image

REF, SIL, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
VIEWS = sys.argv[4].split(",")
SHIFT = int(os.environ.get("SHIFT", "40"))
BANDS = 10


def load(path, size=None):
    im = Image.open(path).convert("L")

    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)

    return np.asarray(im) > 127


def shifted(m, dx):
    out = np.zeros_like(m)

    if dx >= 0:
        out[:, dx:] = m[:, : m.shape[1] - dx]
    else:
        out[:, :dx] = m[:, -dx:]

    return out


def iou(a, b):
    return (a & b).sum() / max((a | b).sum(), 1)


def bands(ref, sil):
    ys = np.flatnonzero(ref.any(1))
    top, bottom = ys[0], ys[-1]
    h = bottom - top + 1
    out = []

    for k in range(BANDS):
        r0, r1 = top + k * h // BANDS, top + (k + 1) * h // BANDS

        def width(m):
            cols = np.flatnonzero(m[r0:r1].any(0))

            return (cols[-1] - cols[0] + 1) if len(cols) else 0

        out.append(round(float((width(sil) - width(ref)) / h), 4))

    return out


def heights(ref, sil):
    def span(m):
        ys = np.flatnonzero(m.any(1))

        return ys[0], ys[-1]

    (rt, rb), (st, sb) = span(ref), span(sil)

    return {"ref_top": int(rt), "model_top": int(st), "ref_bottom": int(rb), "model_bottom": int(sb)}


def main():
    os.makedirs(OUT, exist_ok=True)
    report = {}

    for v in VIEWS:
        ref = load(os.path.join(REF, f"{v}_matte.png"))
        sil = load(os.path.join(SIL, f"sil_{v}.png"), (ref.shape[1], ref.shape[0]))
        best = max(range(-SHIFT, SHIFT + 1), key=lambda dx: iou(ref, shifted(sil, dx)))
        s = shifted(sil, best)
        report[v] = {"iou": round(float(iou(ref, s)), 4), "shift_px": int(best), "ref_only_pct": round(float((ref & ~s).sum() / ref.sum() * 100), 2), "model_only_pct": round(float((s & ~ref).sum() / ref.sum() * 100), 2), "band_width_diff": bands(ref, s), **heights(ref, s)}
        diff = np.zeros(ref.shape + (3,), np.uint8)
        diff[ref & s] = (150, 150, 150)
        diff[ref & ~s] = (230, 40, 40)
        diff[s & ~ref] = (40, 90, 240)
        Image.fromarray(diff).save(os.path.join(OUT, f"diff_{v}.png"))

    ims = [Image.open(os.path.join(OUT, f"diff_{v}.png")) for v in VIEWS]
    sheet = Image.new("RGB", (sum(i.width for i in ims), ims[0].height))
    x = 0

    for i in ims:
        sheet.paste(i, (x, 0))
        x += i.width

    sheet.save(os.path.join(OUT, "diff_sheet.png"))
    json.dump(report, open(os.path.join(OUT, "gate.json"), "w"), indent=1)

    for v, r in report.items():
        print(v, "IoU", r["iou"], "shift", r["shift_px"], "ref-only%", r["ref_only_pct"], "model-only%", r["model_only_pct"], "bands", r["band_width_diff"])


main()
