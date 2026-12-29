"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/059-genset.png")


def sample(path, **boxes):
    rgb = np.asarray(Image.open(path).convert("RGB"))
    return {
        name: np.rint(
            np.median(
                np.concatenate([rgb[y : y + h, x : x + w].reshape(-1, 3) for x, y, w, h in parts]),
                axis=0,
            )
        )
        .astype(int)
        .tolist()
        for name, parts in boxes.items()
    }


target = sample(REF, enamel=[(342,206,96,53),(320,290,96,90),(493,307,103,74)],
    grille=[(122,214,132,10)], lips=[(120,194,127,11)], roof=[(210,111,67,12)],
    exhaust=[(161,63,40,40)], handle=[(321,71,130,8)], sill=[(75,421,531,26)],
    pan=[(69,460,570,9)], skids=[(68,485,599,16)], zinc=[(432,266,24,7)],
    controls=[(515,190,91,5)], display=[(523,234,74,13)], silver=[(298,744,133,14)],
    amber=[(522,203,11,10)], green=[(554,204,11,9)], ivory=[(588,203,11,9)])
measurements = {"reference":target}
print("Sheet",target)
for name in ["059","059-medium","059-high"]:
    front=OUT/(name+"-entry.png")
    if not front.exists():continue
    row = sample(front, enamel=[(354,260,98,58),(336,364,100,46),(557,370,92,44)],
        grille=[(130,272,140,10)], lips=[(130,241,140,11)], roof=[(246,150,48,6)],
        exhaust=[(164,100,44,39)], handle=[(342,108,127,7)], sill=[(83,484,635,29)],
        pan=[(81,536,629,11)], skids=[(70,566,664,20)], zinc=[(483,313,20,7)],
        controls=[(564,257,99,6)], display=[(578,274,76,11)],
        amber=[(575,239,11,10)],green=[(611,239,11,10)],ivory=[(648,239,11,10)])
    row.update(sample(OUT/(name+"-left.png"),silver=[(332,291,133,12)]))
    measurements[name]=row
    print(name,row)
(OUT/"059.colors.json").write_text(json.dumps(measurements,indent=2)+"\n")
