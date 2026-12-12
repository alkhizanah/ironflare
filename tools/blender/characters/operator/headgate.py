import json
import os
import sys

import numpy as np
from PIL import Image

REF, SIL = sys.argv[1], sys.argv[2]
FRAC = float(os.environ.get("HEAD_FRAC", "0.142"))


def load(path, size=None):
    im = Image.open(path).convert("L")

    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)

    return np.asarray(im) > 127


def region(m, top, rows):
    return m[top : top + rows]


def stats(m):
    ys, xs = np.nonzero(m)

    if len(ys) == 0:
        return {}

    widths = [int(np.ptp(np.flatnonzero(r))) + 1 if r.any() else 0 for r in m]

    return {"height": int(ys.max() - ys.min() + 1), "width": int(xs.max() - xs.min() + 1), "width_profile": widths[:: max(1, len(widths) // 12)]}


def main():
    out = {}

    for v in ("front", "back", "left", "right"):
        ref = load(os.path.join(REF, f"{v}_matte.png"))
        sil = load(os.path.join(SIL, f"sil_{v}.png"), (ref.shape[1], ref.shape[0]))
        body = np.flatnonzero(ref.any(1))
        rows = int(round((body[-1] - body[0] + 1) * FRAC))
        rt = body[0]
        st = np.flatnonzero(sil.any(1))[0]
        r = region(ref, rt, rows)
        best, best_s = -1.0, None

        for dy in range(-6, 7):
            s0 = region(sil, rt + dy, rows)

            for dx in range(-14, 15):
                s = np.roll(s0, dx, 1)
                iou = (r & s).sum() / max((r | s).sum(), 1)

                if iou > best:
                    best, best_s, shift = iou, s, (dx, dy)

        diff = np.zeros(r.shape + (3,), np.uint8)
        diff[r & best_s] = (150, 150, 150)
        diff[r & ~best_s] = (230, 40, 40)
        diff[best_s & ~r] = (40, 90, 240)
        Image.fromarray(diff).resize((r.shape[1] * 3, r.shape[0] * 3), Image.NEAREST).save(os.path.join(SIL, f"head_{v}.png"))
        rs, ss = stats(r), stats(best_s)
        out[v] = {"iou": round(float(best), 4), "shift": [int(shift[0]), int(shift[1])], "model_top_minus_ref_top_px": int(st - rt), "ref": rs, "model": ss}
        print("HEAD", v, "IoU", out[v]["iou"], "shift", shift, "ref w/h", rs.get("width"), rs.get("height"), "model w/h", ss.get("width"), ss.get("height"))

    json.dump(out, open(os.path.join(SIL, "headgate.json"), "w"), indent=1)


main()
