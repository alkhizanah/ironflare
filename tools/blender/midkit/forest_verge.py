"""Apply the verge stone finish to a forest_finish.py export, including its LODs.

Keep the existing shared granite tile, terrain contact ring and bounds. The
same bedding plane intersects the main mass and its smaller companion stones.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "islandkit"))
from harbour import accessor


def weather(source, dest):
    data = bytearray(source.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20 + size])
    part, = doc['meshes'][0]['primitives']
    p, n, rgba = [accessor(doc, data, 28 + size, part['attributes'][key])
                  for key in ('POSITION', 'NORMAL', 'COLOR_0')]
    x, y, z = p.T
    large = source.name.startswith('boulder.')
    height = float(y.max())
    h = y / height
    bed = y + .16 * x + .07 * z + .041 * np.sin(3 * x + 5 * z)
    cleft = np.exp(-((bed - (.75 if large else .48)) / .105) ** 2)
    flank = np.sin(x * 2.41 - z * 3.22) + .47 * np.cos(x * 2.9 + z * 2.1)
    # Tilt continuous strata through the rounded bevels. The contact edge
    # remains pinned, as do the extremes used by the renderer and collision.
    mouth = np.clip(h * (1 - h), 0, .25)
    lift = .21 * flank - .16 * cleft
    slope = .32 * cleft * (bed - (.75 if large else .48)) / .105**2
    vx = 2.41 * np.cos(x * 2.41 - z * 3.22) - 1.363 * np.sin(x * 2.9 + z * 2.1)
    vz = -3.22 * np.cos(x * 2.41 - z * 3.22) - .987 * np.sin(x * 2.9 + z * 2.1)
    grain = .041 * np.cos(3 * x + 5 * z)
    # Inverse transpose of the local vertical deformation.
    n[:, 1] /= 1 + (1 - 2 * h) * lift / height + mouth * slope
    n[:, 0] -= n[:, 1] * mouth * (.21 * vx + slope * (.16 + 3 * grain))
    n[:, 2] -= n[:, 1] * mouth * (.21 * vz + slope * (.07 + 5 * grain))
    n[:] /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), .0001)
    y += mouth * lift
    roof = np.clip(n[:, 1], 0, 1)
    bottom = np.clip(1 - y / .38, 0, 1)
    wet = np.clip((flank + .20) * .45 + .57 * bottom, 0, 1)
    moss = wet * (.26 + .62 * roof)
    tint = np.array([.91, .93, .95]) + moss[:, None] * [.02, .08, -.27]
    value = 1.01 - .25 * bottom - .18 * cleft + .037 * flank - .06 * roof
    rgba[:, :3] = np.clip(np.rint(rgba[:, :3] * tint * value[:, None] / 4) * 4, 0, 255)
    (dest / source.name).write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    assert args.source.resolve() != args.dest.resolve()
    args.dest.mkdir(parents=True, exist_ok=True)
    for name in ('rock', 'boulder'):
        for model in args.source.glob(name + '.*glb'):
            weather(model, args.dest)
