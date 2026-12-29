"""Finish the mounted Frontier Town rock kit after fr_patina.py.

    python3 -B fr_sandstone.py INPUT_FRONTIER_DIR EMPTY_OVERLAY_DIR

Use the pre-pass GLBs as input for every iteration. Keep their triangle
indices, atlas, external visibility streams, collision envelope and LODs.
"""
import argparse
from pathlib import Path

import numpy as np

from fr_ledges import read, shaded


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def area(p, faces):
    a, b, c = p[faces].transpose(1, 0, 2)
    return np.cross(b - a, c - a)


def carve(name, p, faces, seed):
    """Cut back shared corners once, including twins on UV and AO seams."""
    x, y, z = p.T
    crown = y.max()
    angle = np.arctan2(z, x)
    height = y / crown
    # A family of dipping joints weathers through several beds. Adjacent
    # faces share the same slope. Smaller splinters break off at the lip.
    fracture = 4.7 * x + 2.6 * z + 0.73 * y
    chip = np.sin(fracture) * np.cos(2.1*z - 1.6*x + .37*y + seed)
    dip = y + .062*x - .035*z + .16*np.sin(.81*x + .43*z + seed)
    q = p.copy()
    if name.startswith('mesa_'):
        needle = name == 'mesa_0'
        taper = (.019 if needle else .139) * smooth(.35, .99, height)
        exposed = smooth(.03, .41, height)
        joints = np.cos(7*angle + .091*y + seed) + .46*np.sin(3*angle - .16*y)
        split = smooth(.43, 1.28, joints)
        bed = np.sin(dip*1.93 + seed) + .51*np.sin(dip*3.34 + .11*x)
        undercut = smooth(.24, 1.42, bed)
        relief = .033 - .087*split - .050*undercut + .015*chip
        # Recess the two wide escarpments towards the summit. The thinner
        # freestanding needle keeps its own asymmetric, stepped shoulders.
        scale = 1 + exposed * relief - taper
        q[:, ::2] *= scale[:, None]
        q[:, 0] += exposed * (.15 if needle else .48) * np.sin(.13*y + seed)
        q[:, 1] += exposed * (.12*chip - .39*split + .10*np.sin(.7*x + seed))
    else:
        exposed = smooth(.03, .35, height)
        joint = smooth(.37, 1, np.sin(5*angle + seed + .32*y))
        lip = np.sin(9*dip + seed)
        scale = 1 + exposed * (.034 + .047*lip - .112*joint + .04*chip)
        q[:, ::2] *= scale[:, None]
        q[:, 1] -= exposed * (.038*joint - .026*chip)
    low, high = p.min(0), p.max(0)
    q = np.where((p == low) | (p == high), p, np.clip(q, low, high))
    # Check the stored precision. Retain the original face orientation and
    # enough altitude for the paired edge cuts in stonedetail.zig.
    original = area(p, faces)
    for _ in range(16):
        current = area(q.astype('f').astype(float), faces)
        weak = (current * original).sum(1) < .34 * (original * original).sum(1)
        if not weak.any():
            return q
        corners = np.unique(faces[weak])
        q[corners] = (q[corners] + p[corners]) * .5
    raise ValueError('Unresolved folded faces in ' + name)


def courses(name, p, raw, faces, seed):
    # Keep the two existing charts separate. Lay the strata in continuous
    # metre-scale courses around the whole wall, gently dipping into the
    # bedding plane. The cap chart retains its original top projection.
    uv = raw.astype(float) * (2048 / 65535)
    side = uv[:, 0] < 512
    assert np.all(side[faces] == side[faces[:, :1]])
    x, y, z = p.T
    h = y.max()
    if side.any():
        angle = np.arctan2(z, x)
        if name.startswith('mesa_'):
            # Keep the original unrolled strip boundaries on each shelf.
            # Break the mirrored sides with a broad lateral bend, while
            # offsetting each family into a different part of the chart.
            v = (uv[:, 1] - 782) / 356
            wave = np.sin(2*angle + .15*y + seed) + .43*np.sin(5*angle + .31*y)
            bend = np.sin(2*np.pi*v + .37*seed) + .44*wave
            uv[side, 1] = 801 + 317*v[side] + 11*bend[side]
            uv[side, 0] = 256 + .88*(uv[side, 0]-256) + 17*wave[side]
        else:
            uv[side, 1] = 802 + 308*(1 - y[side]/h) + 8*np.sin(2*angle[side])
    # A fold in a mirrored chart can collapse a whole face to a line.
    # Reproject the independent corners of such facets onto their own plane.
    a, b, c = uv[faces].transpose(1, 0, 2)
    d, e = b - a, c - a
    uv_area = np.abs(d[:, 0]*e[:, 1] - d[:, 1]*e[:, 0])
    world = area(p, faces)
    usage = np.bincount(faces.ravel(), minlength=len(p))
    for i in np.flatnonzero(uv_area < 12*np.linalg.norm(world, axis=1)):
        ids = faces[i]
        if np.any(usage[ids] != 1):
            continue
        axis = np.argmax(np.abs(world[i]))
        chart = p[ids][:, ((2, 1), (0, 2), (0, 1))[axis]].copy()
        chart -= chart.mean(0)
        chart *= [23, -21]
        centre = uv[ids].mean(0)
        left = 0 if side[ids[0]] else 512
        centre = np.clip(centre, [left+15, 783] - chart.min(0), [left+497, 1137] - chart.max(0))
        uv[ids] = centre + chart
    assert np.all((uv[:, 0] % 512 >= 12) & (uv[:, 0] % 512 < 500))
    assert np.all((uv[:, 1] >= 780) & (uv[:, 1] < 1140))
    raw[:] = np.rint(uv * (65535 / 2048))


def pigment(name, p, normal, rgb, seed):
    x, y, z = p.T
    mesa = name.startswith('mesa_')
    up = normal[:, 1]
    bed = y + .054*x - .063*z + .18*np.sin(.43*x + .37*z + seed)
    weather = np.sin(.72*x + .38*z + .14*y) * np.cos(.25*x - .92*z + seed)
    split = np.sin((1.75 if mesa else 6.7)*bed + seed) + .41*np.sin(3.26*bed)
    iron = smooth(-.52, 1.15, split + .4*weather)
    dust = smooth(.24, .86, up)
    foot = 1 - smooth(.01, .31, y/y.max())
    recess = smooth(.08, .75, -up)
    # Keep the dark lift below each overhanging bed and a buff lip on
    # raised shelves. Preserve the original differences between fragments.
    gain = np.array([.979, .936, .918]) if mesa else np.array([.994, .989, 1.015])
    gain = gain - iron[:, None]*[.082, .159, .192] + dust[:, None]*[.055, .09, .11]
    strength = 1 + .094*weather - .16*recess - .064*foot
    rgb[:] = np.rint(np.clip(rgb * gain * strength[:, None], 0, 255))


def bake(path, output):
    name = path.name.split('.')[0]
    seed = 61+int(name[-1]) if name.startswith('mesa_') else 55 if name == 'pillar' else 71+int(name[-1])
    data, points, normal, rgba, chart, faces = read(path)
    spots, inverse = np.unique(points.astype(float), axis=0, return_inverse=True)
    inverse = inverse.ravel()
    carved = carve(name, spots, inverse[faces], seed)
    points[:] = carved[inverse]
    assert np.array_equal(points.min(0), spots.min(0)) and np.array_equal(points.max(0), spots.max(0))
    p = points.astype(float)
    fresh = shaded(p, faces, inverse)
    assert np.all(np.linalg.norm(fresh, axis=1) > .99)
    normal[:] = fresh
    courses(name, p, chart, faces, seed)
    pigment(name, p, fresh, rgba[:, :3], seed)
    assert len(data) == path.stat().st_size
    with (output / path.name).open('xb') as file:
        file.write(data)
    print(path.name, len(faces), 'triangles, max movement %.3f m' % np.linalg.norm(carved-spots, axis=1).max())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('overlay', type=Path)
    args = parser.parse_args()
    args.overlay.mkdir(parents=True, exist_ok=True)
    for pattern in ('mesa_[012].*glb', 'pillar.*glb', 'rock_[0-4].*glb'):
        for model in sorted(args.source.glob(pattern)):
            bake(model, args.overlay)
