"""Edge profiles and material response for the four built combat kits.

Run once after finish_props.py with an untouched, complete input props tree:
    python -B workshop.py INPUT_PROPS OUTPUT_OVERLAY
Keep the input for subsequent revisions. The overlay is sparse. Existing
indices, AO order, material IDs, atlas charts, bounds and byte counts survive.
The near-only attachments in workdetail.zig use the same local metre axes.
"""
import argparse
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'islandkit'))
from harbour import accessor

# Positive lists keep natural and racing-only assets out of the overlay.
KITS = {
    'construction': """bag barrier blocks box_blue box_green box_red cabins cone core crane drums
        fence formwork frame framebay genset hoarding ibc lamp lights mixer pallet pedbar pilewall
        pipes precast rebar rebarmat sandbags scaffold scafstack sign silo skip spool starter timber
        tower tower2 tplate vault wrap""",
    'forest': """aframe barrel bench bridge cooler cordwood dock dome fallen fence firepit firewood
        hiproof kiosk lantern leanto lights logcabin lookout outhouse porch rack ranger sign stump table
        tent tripod walltent washhouse well woodshed""",
    'frontier': """barrel bench box chest crate fence headframe house_0 house_1 house_3 house_4
        house_6 house_7 house_8 house_10 house_11 lantern orebin pole walk watertower windmill""",
    'alpine': """aframe akja barn base bench boards cabin cannon chair chalet cordwood drum exploder
        fence finger firepit flood fort gate gondola logcabin logs lookout marker mast net patrol
        picnic probe pylon ranger refuge rope skirack skis starthut toboggan top tow trailsign
        trough washhouse wayfinder winch""",
}
SOFT = {'tent', 'walltent', 'dome', 'bag', 'sandbags', 'wrap'}
TURNED = {'barrel', 'drums', 'silo', 'pipes', 'cone', 'spool', 'drum', 'rope', 'pylon'}
CUT = {'stump', 'fallen', 'logs', 'cordwood', 'firewood'}
WATER = {'dock', 'bridge', 'trough', 'well'}
LIFT = {'chair', 'gondola', 'winch', 'pylon', 'tow', 'cannon', 'drum', 'exploder', 'mast', 'flood'}


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-10)


def clip(x):
    return np.clip(x, 0, 1)


def mix(rgb, tint, strength):
    return rgb + (np.asarray(tint) - rgb) * strength[:, None]


def edges(points, n, tri):
    # Angle-weighted pseudo-normal of each physical corner. Welding here
    # crosses UV and material seams, never changes the actual vertex list.
    _, weld = np.unique(points, axis=0, return_inverse=True)
    weld = weld.ravel()
    corner = np.zeros((weld.max() + 1, 3))
    p = points[tri]
    normal = unit(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]))
    for i in range(3):
        a = unit(p[:, (i + 1) % 3] - p[:, i])
        b = unit(p[:, (i + 2) % 3] - p[:, i])
        angle = np.arccos(np.clip((a * b).sum(1), -1, 1))
        np.add.at(corner, weld[tri[:, i]], normal * angle[:, None])
    corner = unit(corner)[weld]
    facing = (corner * n).sum(1)
    # Ignore opposing normals at coincident sheets and preserve long flat
    # panels. Only a narrow piece can show a broad bevel in a coarse mesh.
    extent = np.zeros(len(points))
    span = np.linalg.norm(np.ptp(p, axis=1), axis=1)
    for i in range(3):
        np.maximum.at(extent, tri[:, i], span)
    edge = clip((1 - facing) * 3.8) * clip((facing - .08) * 4)
    return corner, edge, extent


def hearth(kit, p, q, uv):
    x, y, z = p.T
    if kit == 'forest':
        # This pit is unlit. Open the teepee of burned sticks at the top,
        # with a different lean for each stick and the feet fixed in the ash.
        mask = (y > .4) & (np.hypot(x, z) < .24)
        q[mask, 0] += .21 * x[mask] + .043
        q[mask, 2] += .28 * z[mask] - .021
        return
    # All three flames share a neutral chip of the Alpine sheet. Match the
    # rings of gear.flame by height, across its 6-, 5- and 4-sided exports.
    fire = (np.abs(uv[:, 0] - .125) < .006) & (np.abs(uv[:, 1] - .625) < .006)
    for cx, cz, base, height, lean, sweep in (
        (-.04, .03, .18, .88, .137, -.04),
        (.09, -.03, .18, .60, .105, .033),
        (-.10, -.09, .16, .44, -.054, .052),
    ):
        t = (y - base) / height
        for level, width, drift in ((.24, .82, -.18), (.58, .55, .35), (1., .64, 1.)):
            m = fire & (np.abs(t - level) < .002)
            angle = np.arctan2(z[m] - cz, x[m] - cx)
            pinch = width + .14*np.sin(3*angle + height*16)
            q[m, 0] = cx + (x[m]-cx)*pinch + lean * drift
            q[m, 2] = cz + (z[m]-cz)*pinch + sweep * drift
            if level != 1:
                q[m, 1] += height * (.085 * np.sin(2*angle + level*9) - .035)


def profile(kit, name, p, tri, uv):
    """Adjust the existing rings, hems and mouldings within authored bounds."""
    x, y, z = p.T
    q = p.copy()
    if name == 'firepit':
        hearth(kit, p, q, uv)
    elif name == 'stump':
        angle = np.arctan2(z, x)
        # Interrupted root flare becomes straight grain up the trunk.
        scale = 1 + (.095 * np.sin(angle*6 + .6) + .046 * np.sin(angle*3)) * clip(1 - y/.75)
        q[:, [0, 2]] *= scale[:, None]
        q[:, 1] -= .022 * clip((y-.58)*5) * clip((x*x+z*z-.11)*8) * (1 + np.sin(angle*4))
    elif name == 'fallen':
        q[:, 2] += .029 * np.sin(x*2.8 + .4) * clip((y-.05)*4)
        q[:, 1] += .016 * np.sin(z*7 + x*1.4) * clip((y-.08)*4)
    elif name in {'bag', 'wrap', 'sandbags'}:
        # Compressed filling sags between the lifting loops / tension straps.
        q[:, 1] += (.009 if name == 'wrap' else .019) * np.sin(x*9 + y*2) * np.cos(z*8 - y*3)
        q[:, 2] += .012 * np.sin(x*7 + y*14) * np.cos(z*4)
    elif name in {'tent', 'dome', 'walltent'}:
        # Tension follows the roof ridge. Pin lines at the apex and the ground.
        h = (y - y.min()) / np.ptp(y)
        sag = np.sin(h*np.pi) * np.cos(2.1*z + .25*np.sin(3*x))
        q[:, 1] -= .038 * sag
        q[:, 0] += .023 * sag * np.sin(z*6 + x*1.3)
    elif name in {'barrel', 'logs', 'cordwood', 'firewood', 'timber'}:
        # Tapered stave and cut ends, with the same offsets on split UV seams.
        if name == 'barrel':
            scale = 1 + .022 * np.cos(3*np.arctan2(z, x) + .75) * np.sin(y*np.pi/y.max())
            q[:, [0, 2]] *= scale[:, None]
        else:
            axis = int(np.argmax(np.ptp(p, axis=0))) if name == 'timber' else 2
            phase = (z if axis == 0 else x) * 4.3 + y * 7.1
            q[:, axis] += (.032 if name == 'logs' else .017) * np.sin(phase)
    else:
        return p
    lo, hi = p.min(0), p.max(0)
    q = np.where((p == lo) | (p == hi), p, np.clip(q, lo, hi))
    # Reject folds or near-collapsed triangles, including tiny hem gussets.
    def area(a):
        face = a[tri]
        return np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])
    ref = area(p)
    if name == 'firepit':
        # A narrow triangle on one tongue must not straighten the other
        # flames. Retreat only the affected corners, including their UV twins.
        _, weld = np.unique(p, axis=0, return_inverse=True)
        weld = weld.ravel()
        for _ in range(8):
            weak = (area(q)*ref).sum(1) < .16*(ref*ref).sum(1)
            if not np.any(weak):
                return q
            selected = np.isin(weld, weld[tri[weak]])
            q[selected] = (p[selected] + q[selected])*.5
    for _ in range(6):
        if np.all((area(q)*ref).sum(1) >= .38*(ref*ref).sum(1)):
            return q
        q = (p + q) * .5
    return p


def check_profile(before, after, tri):
    """Also catch tiny faces lost when the moved points were quantized."""
    def cross(points):
        a, b, c = points[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    assert np.array_equal(before.min(0), after.min(0))
    assert np.array_equal(before.max(0), after.max(0))
    old = cross(before)
    dot = (old * cross(after)).sum(1)
    assert np.all(dot[np.any(old != 0, axis=1)] > 0)


def materials(kit, name, p, n, uv, rgb, alpha, edge, span):
    x, y, z = p.T
    u, v = uv.T
    ny = n[:, 1]
    up = clip(ny)
    side = 1 - ny*ny
    # Local metres keep the same wear on simplified distant versions.
    base = clip(1 - np.maximum(0, y) / np.clip(np.ptp(y)*.27, .08, .52))
    runoff = .5 + .25*np.sin(5.7*x + 3.9*z + .4*np.sin(y)) + .25*np.cos(2.2*x - 7.7*z)
    joint = clip(1 - span/.42)
    dry = clip(up + .24 * edge + .12 * side)
    grain = np.sin(3.7*y + 1.8*z + .49*x) * np.cos(2.9*z - 1.74*x + .22*y)
    shade = np.where(ny < -.5, .94, 1.)
    rgb = rgb * shade[:, None]
    if kit == 'construction':
        # Keep the material layer encoded in alpha. Galvanised tube and
        # corrugated enamel are separate from oxide primer and form ply.
        layer = np.rint(alpha * (64/255)).astype(int)
        yellow = (rgb[:, 0] > rgb[:, 2]*1.65) & (rgb[:, 1] > rgb[:, 2]*1.38)
        steel = np.isin(layer, (6, 30, 54))
        cement = np.isin(layer, (10, 26)) & ~yellow
        if name in {'pipes', 'precast', 'blocks'}:
            cement = ~steel
        if name in {'tower', 'tower2', 'crane', 'frame', 'framebay', 'scaffold', 'cabins'}:
            # Warm edge rails and cool scaffold tubes should separate in shade.
            rgb = mix(rgb, (239, 174, 48), .25 * yellow * clip(rgb[:, 0]/165))
            rgb = mix(rgb, (146, 160, 167), .22 * steel * ~yellow * clip(rgb[:, 2]/108))
        if name.startswith('box_'):
            joint = np.maximum(joint, (x > 3.03) * .85)
            rgb = mix(rgb, (191, 198, 191), .47 * (x > 3.03) * (np.abs(z) < 1.04))
        if name == 'ibc':
            rgb = mix(rgb, (37, 42, 45), .84 * (y > 1.081))
        if name == 'barrier':
            rgb = mix(rgb, (181, 44, 27), .55 * (rgb[:, 0] > rgb[:, 1]*1.45))
        # Road splash, mineral bloom and oxide around pinched steel joints.
        rust = clip(.7*base + .29*joint + .18*edge) * runoff * steel
        rgb = mix(rgb, (102, 60, 40), rust * .63)
        rgb = mix(rgb, (181, 180, 167), cement * (.10 + .13*runoff))
        rgb *= (1 + .084*edge + .071*grain - .18*base*(.45+.55*runoff) - .10*cement*side*runoff)[:, None]
    elif kit == 'forest':
        # Avoid a black band below large overhangs. Midtone lift preserves
        # the warm, reflected colour on the front face of the log walls.
        plank = ((u < .5) & (v < .25)) | ((u < .25) & (v < .5)) | ((u > .75) & (v > .8125))
        metal = (u > .5) & (v > .3125) & (v < .5)
        if name in SOFT:
            seam = np.sin(5*x + y*1.5) * np.cos(6*z + y*.9)
            rgb *= (1 + .105*seam - .21*base*runoff + .09*edge)[:, None]
        elif name in CUT:
            bark = (u > .75) & (v > .5) & (v < .8125)
            rgb *= (1 + .09*grain + .12*dry - .14*base)[:, None]
            rgb = mix(rgb, (95, 139, 60), bark * clip(.34 + .65*base - .67*runoff) * .82)
        else:
            rgb *= (1 + (.14*side + .08*grain + .055*edge)*plank)[:, None]
            rgb = mix(rgb, (138, 151, 150), metal * (.18*runoff + .06*up))
        damp = clip((.92-y)*1.8) if name in WATER else base*.56
        rgb = mix(rgb, (55, 77, 68), damp*(.23 + .34*runoff))
    elif kit == 'alpine':
        snow = (u > .25) & (u < .625) & (v > .375) & (v < .5625)
        glass = (u > .75) & (v > .375) & (v < .5625)
        wood = ((v >= .75) | ((v < .1875) & (u > .25))) & ~snow
        rgb = mix(rgb, (135, 183, 223), snow * (.18*side + .22*base + .12*(ny < -.3)))
        rgb *= (1 + wood*(.10*grain + .085*side + .068*edge) - .09*base*runoff)[:, None]
        rgb = mix(rgb, (101, 155, 185), .22*glass*dry)
        if name in LIFT:
            rgb = mix(rgb, (175, 194, 205), (.13*edge + .12*joint) * ~snow)
    else:
        pane = (u >= .25) & (u < .5) & (v >= .5625) & (v < .75)
        painted = ((u > .25) & (v < .1875)) | ((u < .75) & (v > .75))
        # Sun-bleached top edges, brown water stains at sill returns, dust
        # trapped between the hoops and on the undersides of worn boards.
        rgb = mix(rgb, (226, 210, 180), painted * (.12*dry + .10*runoff))
        rgb = mix(rgb, (87, 126, 155), .18*pane*(.35 + runoff))
        rgb *= (1 + .082*grain + .08*edge - .12*side*base)[:, None]
        rgb = mix(rgb, (151, 110, 74), (.14*up + .25*base) * runoff * ~pane)
    if name == 'firepit':
        radius = np.hypot(x, z)
        if kit == 'alpine':
            # A pale, hot core gives way to curling orange tips. Replace
            # the old per-facet colour that got brighter towards the apex.
            fire = (np.abs(u-.125) < .006) & (np.abs(v-.625) < .006)
            heat = clip(1 - radius/.49) * clip(1 - np.abs(y-.29)*1.9)
            rgb = mix(rgb, (248, 97, 27), .42*heat)
            rgb[fire] = np.column_stack([
                np.interp(y[fire], [.05, .15, .28, .45, .69, 1.06], row)
                for row in ([136, 244, 255, 255, 252, 219], [31, 105, 222, 191, 98, 47], [9, 11, 103, 44, 9, 6])
            ])
        else:
            soot = clip((.79-radius)*3.2) * clip((.44-y)*5)
            rgb = mix(rgb, (68, 59, 54), soot*.55)
            rgb = mix(rgb, (190, 162, 127), clip((y-.36)*5) * .38)
    return np.clip(rgb, 0, 255)


def bake(path, target):
    data = bytearray(path.read_bytes())
    size = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+size])
    node, = doc['nodes']
    part, = doc['meshes'][node['mesh']]['primitives']
    slots = part['attributes']
    scale = np.array(node.get('scale', [1., 1., 1.]))
    assert np.all(scale == scale[0])
    kit, name = path.parent.name, path.name.split('.')[0]
    def view(index):
        return accessor(doc, data, 28+size, index)
    pos, normal, c = [view(slots[k]) for k in ('POSITION', 'NORMAL', 'COLOR_0')]
    tri = view(part['indices']).reshape(-1, 3).astype(int)
    if 'TEXCOORD_0' in slots:
        uv = view(slots['TEXCOORD_0'])
        uv = uv / (1. if uv.dtype.kind == 'f' else np.iinfo(uv.dtype).max)
    else:
        uv = np.zeros((len(pos), 2))
    p = pos * scale
    moved = profile(kit, name, p, tri, uv)
    if moved is not p:
        raw = moved / scale
        pos[:] = raw if pos.dtype.kind == 'f' else np.rint(raw)
        check_profile(p, pos * scale, tri)
    n = unit(normal.astype(float))
    corner, edge, span = edges(pos * scale, n, tri)
    # Small facets carry a larger apparent radius. Long wall planes keep
    # their axis normals so a flat facade never inflates like a cushion.
    blend = .34 if name in TURNED else .23 if name in SOFT or name in CUT else .16
    amount = blend * clip((1.4-span)*.84) * clip((corner*n).sum(1)*3)
    if name in TURNED or name in CUT:
        amount = np.maximum(amount, .25 * clip(((corner*n).sum(1)-.64)*4))
    active = (amount > .015) & (np.linalg.norm(corner-n, axis=1) > .045)
    bent = unit(n + (corner - n)*amount[:, None])
    if kit == 'alpine' and name == 'firepit':
        flame = (np.abs(uv[:, 0]-.125) < .006) & (np.abs(uv[:, 1]-.625) < .006) & (p[:, 1] > .15)
        active |= flame
        bent[flame] = unit(corner[flame] * .75 + n[flame] * .25)
    if normal.dtype.kind == 'f':
        # A limited normal palette keeps compressed mesh deltas small.
        normal[active] = unit(np.rint(bent[active] * 48))
    else:
        normal[active] = np.rint(bent[active] * np.iinfo(normal.dtype).max)
    maximum = np.iinfo(c.dtype).max
    rgb = c[:, :3].astype(float) * (255/maximum)
    shaded = materials(kit, name, p, n, uv, rgb, c[:, 3].astype(float)*(255/maximum), edge, span)
    c[:, :3] = np.rint(shaded/3)*3 * (maximum/255)
    assert np.isfinite(normal).all() and np.isfinite(pos).all()
    assert len(data) == path.stat().st_size and tri.max() < len(pos)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as out:
        out.write(data)
    return len(tri)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--kits', choices=KITS, nargs='+', default=list(KITS))
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('export to a separate, empty overlay')
    for kit in args.kits:
        count = total = near = 0
        for name in KITS[kit].split():
            low = None
            eligible = False
            for path in sorted((args.source/kit).glob(name + '.*glb')):
                if path.name == name + '.pc.glb':
                    if low is None:
                        raise ValueError(f'missing Low source for {name}')
                    pc = path.read_bytes()
                    doc = json.loads(pc[20:20+struct.unpack_from('<I', pc, 12)[0]])
                    part, = doc['meshes'][0]['primitives']
                    eligible = doc['accessors'][part['indices']]['count'] <= low*6
                if '.pc.' in path.name and not eligible:
                    continue
                tris = bake(path, args.output / kit / path.name)
                count += 1
                if path.name == name + '.glb':
                    low = tris
                    total += low
                    near += 1
        print(f'{kit}: {near} families, {count} streams, {total} base triangles', flush=True)


if __name__ == '__main__':
    main()
