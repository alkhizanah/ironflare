import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from route import normals

work = Path(sys.argv[1])
f = np.load(work / "field.npz")
route = json.loads((work / "route.json").read_text())
pts = np.array(route["points"])
halfs = np.array(route["halfs"])
_, nrm = normals(pts)
om = json.loads((work / "ortho" / "tiles.json").read_text())
k = 4
full = np.load(work / "ortho.npy", mmap_mode="r")
im = Image.fromarray(np.array(full[::k, ::k, :3]))
d = ImageDraw.Draw(im)
c = om["px"] * k


def px(p):
    return ((p[0] - om["x0"]) / c, (p[1] - om["z0"]) / c)


for i in range(len(pts)):
    for side, sign in ((0, -1), (1, 1)):
        e = pts[i] + nrm[i] * sign * halfs[i, side]
        l = pts[i] + nrm[i] * sign * f["lim"][i, side]
        x, y = px(l)
        d.ellipse((x - 1.5, y - 1.5, x + 1.5, y + 1.5), fill=(0, 255, 0) if f["real"][i, side] else (255, 0, 255))
        x, y = px(e)
        d.point((x, y), fill=(255, 255, 0))

for i in range(0, len(pts), 25):
    d.text(px(pts[i]), str(i), fill=(255, 255, 255))

x0, z0, x1, z1 = [float(v) for v in sys.argv[2:6]]
im.crop((int((x0 - om["x0"]) / c), int((z0 - om["z0"]) / c), int((x1 - om["x0"]) / c), int((z1 - om["z0"]) / c))).save(sys.argv[6])
