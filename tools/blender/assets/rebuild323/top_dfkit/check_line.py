"""Compare the DFKit haul rope and the two return leads after Alpine's runtime fit.

Run in Python from the repo root after exporting #032 and #039. Pass --fit to
use the selected, fitted Mif span instead of the DFKit trial cable. Positions are
read back from the GLBs in glTF's Y-up coordinates. The short overlapping end
sections intentionally hide a seam at z=58, the last span's nominal endpoint.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_lift import positions, ROOT, STATIONS, WIDTH, Z, transform, LINE_X, path_for


def check(tier, fitted=False):
    station = positions(ROOT / 'dfkit' / f'039{tier}.glb')
    # The summit span runs eight metres with reversed yaw. The station
    # origin sits six metres past the endpoint at arena_half - 11.
    if fitted:
        cable = positions(path_for(4, tier))
    else:
        cable = positions(ROOT / 'dfkit' / f'032{tier}.glb')
        fit = transform(4)
        cable = cable @ fit[:3, :3].T + fit[:3, 3]
    cable[:, 0] -= LINE_X
    station[:, 1] += 5.387988
    station[:, 2] += Z[-1] + 6
    for s in (-1, 1):
        def port(points, mask):
            ring = points[mask & (points[:, 0] * s > 0)]
            return np.unique(ring, axis=0).mean(axis=0)
        lead = port(station, station[:, 2] < Z[-1])
        span = port(cable, cable[:, 2] > Z[-1] - .01)
        assert np.linalg.norm(lead[:2] - [s * WIDTH, STATIONS[-1]]) < .00001
        assert 0 < span[2] - lead[2] < .035
        miss = np.linalg.norm(lead[:2] - span[:2])
        assert miss < .001
        print(tier or '-low', s, 'center error (mm)', round(miss * 1000, 3),
              'longitudinal overlap (mm)', round((span[2] - lead[2]) * 1000, 3))


if __name__ == '__main__':
    for level in ('', '-medium', '-high'):
        check(level, '--fit' in sys.argv)
