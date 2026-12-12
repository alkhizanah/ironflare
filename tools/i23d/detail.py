import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet import VIEWS, blender, grid, tile

W, H = 900, 676


def main():
    cfg = json.load(open(sys.argv[1]))
    tmp = cfg["tmp"]
    os.makedirs(tmp, exist_ok=True)
    view = cfg.get("view", "ref")
    mode = cfg.get("mode", "geo")
    jobs = []

    for img, rows in cfg["images"].items():
        for i, r in enumerate(rows):
            r["key"] = f"{tmp}/{img}_{i}"
            if os.path.exists(r["key"] + "_v.png"):
                continue

            jobs.append({"glb": r["glb"], "out": r["key"], "mode": r.get("mode", mode), "res": [W, H], "dist": 1.3, "views": {"v": VIEWS[img][view]}, "rot": r.get("rot", (0, 0, 0))})

    if jobs:
        blender(jobs, tmp)
    import sheet

    sheet.W, sheet.H = W, H

    for img, rows in cfg["images"].items():
        cells = [tile(cfg["refs"][img], "reference", f"{tmp}/{img}_ref_t.png")]
        cells += [tile(r["key"] + "_v.png", r["label"], r["key"] + "_t.png") for r in rows]

        while len(cells) % 3:
            cells.append(tile(None, "", f"{tmp}/{img}_pad{len(cells)}.png"))

        out = os.path.join(cfg["out"], f"{cfg['name']}_{img}.jpg")
        grid([cells[i:i + 3] for i in range(0, len(cells), 3)], out)
        print("SHEET", out, flush=True)

    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))


main()
