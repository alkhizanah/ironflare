import json
import os
import re
import struct
import sys

import numpy as np

here = os.path.dirname(os.path.abspath(__file__))
repo = os.path.abspath(os.path.join(here, "..", "..", "..", ".."))
cars = os.path.join(repo, "src", "client", "assets", "cars")
fleet = open(os.path.join(repo, "src", "client", "fleet.zig")).read()


def positions(path):
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j = json.loads(d[20 : 20 + n])
    out = []

    for m in j["meshes"]:
        for p in m["primitives"]:
            a = j["accessors"][p["attributes"]["POSITION"]]
            out.append((a["min"], a["max"]))

    lo = np.min([o[0] for o in out], 0)
    hi = np.max([o[1] for o in out], 0)

    return lo, hi


bad = 0

for m in re.finditer(r'\.kind = (\d+), \.dir = "(\w+)".*?\.front = vec\(([-\d.]+), ([-\d.]+), ([-\d.]+)\), \.rear = vec\(([-\d.]+), ([-\d.]+), ([-\d.]+)\)', fleet):
    kind, name = int(m.group(1)), m.group(2)
    fy, ry = float(m.group(4)), float(m.group(7))
    folder = os.path.join(cars, name)

    if not os.path.exists(os.path.join(folder, "wheel.glb")):
        continue

    body_lo, _ = positions(os.path.join(folder, "body.glb"))
    front_lo, front_hi = positions(os.path.join(folder, "wheel.glb"))
    rear_path = os.path.join(folder, "wheelR.glb")
    rear_lo, rear_hi = positions(rear_path) if os.path.exists(rear_path) else (front_lo, front_hi)
    gaps = [fy + front_lo[1], ry + rear_lo[1]]
    flag = [g for g in gaps if g < -0.01 or g > 0.03]
    bad += bool(flag)
    print(f"{kind:2d} {name:10s} front {gaps[0] * 100:+.1f} cm  rear {gaps[1] * 100:+.1f} cm  body_min {body_lo[1]:.3f}  {'FLAG' if flag else 'ok'}")

sys.exit(1 if bad else 0)
