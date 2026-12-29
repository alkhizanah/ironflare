"""Median sRGB in corresponding material regions before and after studio review."""

import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path.home() / "ssd/ironflare/rebuild323/mif"
REF = Path("zig-out/environment-review/rebuild323/references/061-hoarding.png")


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


target = sample(REF,
    plywood=[(i,111,108,90) for i in (86,246,408,577)],
    blue=[(i,261,108,41) for i in (85,245,408,580)],
    stripe=[(i,236,102,8) for i in (74,253,414,580)],
    cap=[(70,56,625,11)], toe=[(165,394,158,38)], cast=[(355,400,55,34)],
    skirting=[(930,402,44,32)], braces=[(1007,288,8,19)], posts=[(1031,89,10,95)],
    cut=[(372,539,30,24)], stays=[(304,811,9,26)])
measurements={"reference":target}
print('Reference',target)
for name in ['061','061-medium','061-high']:
    def render(view,**parts):
        return sample(OUT/(name+'-'+view+'.png'),**parts)
    row=render('entry',plywood=[(i,157,129,121) for i in (71,241,426,607)],
        blue=[(i,356,123,60) for i in (75,245,421,606)], stripe=[(i,333,125,5) for i in (71,243,423,600)],
        cap=[(65,112,682,9)],toe=[(199,499,114,27)],cast=[(364,501,70,16)])
    row.update(render('back',skirting=[(156,502,64,22)],braces=[(264,325,6,18)],posts=[(272,149,13,67)]))
    row.update(render('left',cut=[(381,110,27,17)],stays=[(332,428,8,16)]))
    print(name,row)
    measurements[name]=row
(OUT/"061.colors.json").write_text(json.dumps(measurements,indent=2)+"\n")
