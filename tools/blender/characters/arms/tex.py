import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import armrig as ar

WORK = os.path.expanduser("~/ssd/tmp/crew/hands")
SRC = os.path.expanduser("~/ssd/ironflare/arms/bumstrum_arms/gltf/textures/")
OUT = sys.argv[1]
SIZE = 1024
rig = ar.Rig(WORK + "/rigw/rig.npz")
kind = np.load(WORK + "/rigw/kind.npz")["tri"]
key = np.unique(np.round(rig.UV * 1e5).astype(int), axis=0, return_inverse=True)[1].ravel()
par = list(range(key.max() + 1))


def find(a):
    while par[a] != a:
        par[a] = par[par[a]]
        a = par[a]

    return a


for t in rig.T:
    a, b, c = (find(x) for x in key[t])
    par[b] = a
    par[find(c)] = find(a)

root = np.array([find(key[t[0]]) for t in rig.T])
layers = [Image.new("L", (SIZE, SIZE)) for _ in range(3)]
pens = [ImageDraw.Draw(i) for i in layers]

for r in np.unique(root):
    m = root == r
    k = np.bincount(kind[m]).argmax()

    if k == 2:
        continue

    v = np.unique(rig.T[m])
    back = (rig.N[rig.T[m]].reshape(-1, 3).mean(0) @ rig.R0[:, 2]) > .3 or rig.P[v, 1].max() < .04
    part = 0 if k == 1 else 2 if back else 1

    for t in rig.T[m]:
        pens[part].polygon([(rig.UV[i, 0] * SIZE, (1 - rig.UV[i, 1]) * SIZE) for i in t], fill=255)

base = Image.open(SRC + "material_baseColor.png").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
lum = np.asarray(base, np.float32) @ np.array((.3, .59, .11), np.float32) / 255
means = [float(lum[np.asarray(i) > 127].mean()) for i in layers]
wide = [np.asarray(i.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MaxFilter(17))) for i in layers]
own = [np.asarray(i) > 127 for i in layers]
out = np.stack([np.where(np.any([o for j, o in enumerate(own) if j != k], 0), 0, w) for k, w in enumerate(wide)], -1)
Image.fromarray(out.astype(np.uint8)).resize((256, 256), Image.BOX).save(f"{OUT}/vmhands.mask.png", optimize=True)
base.save(f"{OUT}/vmhands.jpg", quality=95, subsampling=0, optimize=True)
Image.open(SRC + "material_normal.png").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS).save(f"{OUT}/vmhands.normal.jpg", quality=92, subsampling=0, optimize=True)
open(f"{OUT}/vmhands.parts", "wb").write(struct.pack("<3f", *means))
print("means", means, [os.path.getsize(f"{OUT}/{f}") for f in ("vmhands.jpg", "vmhands.normal.jpg", "vmhands.mask.png")])
