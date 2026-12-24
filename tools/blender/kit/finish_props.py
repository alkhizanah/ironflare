"""Bake small joint shadows, sheltered paint and diffuse colour bleed after kit exports.

    c++ -std=c++17 -O3 -shared -fPIC prop_exposure.cpp -lembree4 -o "$TMPDIR/exposure.so"
    python finish_props.py INPUT_PROPS OUTPUT_OVERLAY "$TMPDIR/exposure.so" --kits alpine forest

Read from a clean material export and merge the changed files once. Use --inventory
with the visual review's families.json to limit output to placed families. No
new attributes, triangles, material groups or mapping changes are made here.
For Android, pass --etc-manifest tools/etcgen.json STAGED_JSON and install the
staged manifest alongside the overlay. ETC recipes hash the entire source GLB.
"""
import argparse
import ctypes
from hashlib import sha256
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "islandkit"))
from harbour import accessor

PLANTS = set("""
pine pine_hp pines maple birch oak young leaf shrub tuft fern grass spruce larch
rowan olive cypress lemon basil geranium bougain bush tree flower dwarf reeds lily
cattail vine cactus pear sage tumbleweed saguaro deadtree palm cherry potted
bend_grass bend_brush bend_cactus dry_grass quiver_tree
""".split())
STONE = set("""
boulder boulders spire rock stone cairn gravel spoil outcrop slab cave1 cave2
pilewall drystone stonefence rubble bedrock cliff wallrock
""".split())
METAL = set("""
crane genset silo mixer scaffolding scaffold scafstack rebarmat rebar pipes mast
flood chair pylon gondola lamp lantern pole signal ac vending meter drums drum
box_blue box_red box_green skip cable tower tower2 frame framebay guardrail
""".split())


def read_mesh(data):
    length = struct.unpack_from('<I', data, 12)[0]
    doc = json.loads(data[20:20+length])
    node, = doc['nodes']
    assert set(node) <= {'mesh', 'name', 'scale'}
    scale = np.array(node.get('scale', [1]*3))
    parts = []
    start = 0
    for prim in doc['meshes'][node['mesh']]['primitives']:
        def view(index):
            return accessor(doc, data, 28+length, index)

        pos, n, c = [view(prim['attributes'][k]) for k in ('POSITION', 'NORMAL', 'COLOR_0')]
        tri = view(prim['indices']).reshape(-1, 3).astype(np.uint32)
        assert prim.get('mode', 4) == 4 and tri.max() < len(pos)
        maximum = 1 if c.dtype.kind == 'f' else np.iinfo(c.dtype).max
        parts.append((pos*scale, n/scale, c, maximum, tri+start))
        start += len(pos)
    return parts


def exposure(tracer, parts):
    p, n, colors, maximum, faces = zip(*parts)
    points = np.vstack(p)
    normals = np.vstack(n)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1.e-8)
    rgb = np.vstack([c[:, :3]/m for c, m in zip(colors, maximum)])
    tri = np.vstack(faces)
    inputs = [np.ascontiguousarray(a, dtype=np.float32) for a in (points, normals, rgb)]
    light = np.zeros((len(points), 6), dtype=np.float32)
    error = tracer(len(points), len(tri), *inputs, tri, light)
    if error or not np.isfinite(light).all():
        raise RuntimeError(f'Embree failed with error {error}')
    return points, normals, rgb, light


def finish(path, kit, tracer):
    name = path.name.split('.')[0]
    # Impostors already carry lighting in their baked colour and normal cards.
    if '.impostor.' in path.name or '.distant.' in path.name:
        return
    data = bytearray(path.read_bytes())
    parts = read_mesh(data)
    points, normal, albedo, light = exposure(tracer, parts)
    x, y, z = points.T
    ny = normal[:, 1]
    height = y - y.min()
    h = height / max(.01, np.ptp(y))
    contact, canopy, shelter = light[:, :3].T
    bounce = light[:, 3:]
    hue = bounce - bounce.mean(axis=1, keepdims=True)
    # Preserve the broad 1.4 m AO baked by the game. Concentrate occlusion
    # at seams and temper it with diffuse light from nearby surfaces.
    luma = albedo @ [.23, .66, .11]
    occlusion = np.minimum(.195, contact*.34 + canopy*.08)
    transfer = hue*.26 + bounce.mean(axis=1, keepdims=True)*.044
    gain = 1 - occlusion
    exposed = (1-shelter)*np.clip(ny+.82, 0, 1)
    side = np.clip(1-ny*ny, 0, 1)
    if name in PLANTS:
        # Cutout polygons have transparent borders. Use their visibility as
        # a soft canopy estimate, never as an opaque surface shadow.
        gain = 1 - .39*occlusion + .085*h - .085*(1-h)
        transfer *= .20
        transfer += (exposed*h)[:, None]*[.044, .025, -.032]
        transfer += (shelter*(1-h))[:, None]*[-.046, .006, .023]
    elif kit.startswith('frontier_') or name in STONE or name.startswith(('mesa_', 'rock_')):
        # Settled mineral dust on exposed upward ledges, cooler freshly
        # fractured stone under overhangs. Preserve continuous bedding.
        dust = exposed*np.clip((ny-.23)*1.5, 0, 1)
        iron = np.sin(y*6.8+.38*x+.17*z+.36*np.sin(.94*z))
        gain = 1 - .44*occlusion
        transfer *= .55
        gain += .073*dust + .042*iron*side
        transfer += dust[:, None]*[.038, .015, -.013]
        transfer += (shelter*side)[:, None]*[-.035, -.012, .012]
    else:
        # Near-ground wetting means a dark toe on the lower members only.
        # Scale the band down for tools and street furniture.
        toe = np.clip(1-height/min(.38, max(.045, np.ptp(y)*.24)), 0, 1)**2
        gain -= .092*toe*side
        gain += .056*exposed
        if name in METAL or kit == 'construction':
            transfer += (toe*side)[:, None]*[.045, .002, -.048]
            transfer += (exposed*side)[:, None]*[-.007, .009, .03]
        elif kit == 'alpine':
            transfer += (toe+exposed)[:, None]*[-.015, .006, .03]
        else:
            # Sun-bleached exposed wood and warmer colour under the eaves.
            transfer += (shelter*side)[:, None]*[.035, .008, -.018]
            transfer += (luma[:, None]-albedo)*(.12*exposed[:, None])
    # Quantize the correction, not the underlying paint. Compressors retain
    # the original repeated colours and smooth baked gradients on flat faces.
    delta = np.clip(albedo*((gain[:, None]-1)+transfer), -.23, .12)
    shade = delta @ [.23, .66, .11]
    tint = np.rint((delta-shade[:, None])*(255/10))*(10/255)
    revised = np.clip(albedo + np.rint(shade[:, None]*(255/8))*(8/255) + tint, 0, 1)
    start = 0
    for _, _, c, maximum, _ in parts:
        pigment = revised[start:start+len(c)]*maximum
        c[:, :3] = pigment if maximum == 1 else np.rint(pigment)
        start += len(c)
    return data


def stage_manifest(source, target, updates):
    # The bake only writes vertex RGB. Embedded images and the expected ETC
    # output hashes stay intact, even when several images share one GLB.
    manifest = json.loads(source.read_text())
    if set(manifest) != {'entries'}:
        raise ValueError('Unknown ETC manifest format')
    for entry in manifest['entries']:
        path = entry['src'][0]
        if path in updates:
            old, new = updates[path]
            if entry['s'] not in (old, new):
                raise ValueError(f'Check the original ETC texture recipe for {path}')
            entry['s'] = new
    rows = (json.dumps(row, separators=(',', ':')) for row in manifest['entries'])
    target.write_text('{"entries":[\n' + ',\n'.join(rows) + '\n]}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('source', 'output', 'library'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--kits', nargs='+')
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--etc-manifest', nargs=2, type=Path, metavar=('INPUT', 'STAGED'))
    args = parser.parse_args()
    if args.output.resolve() == args.source.resolve():
        parser.error('choose a separate overlay directory')
    if args.etc_manifest and args.etc_manifest[0].resolve() == args.etc_manifest[1].resolve():
        parser.error('choose a separate file for the staged ETC manifest')
    updates = {}
    placed = None
    if args.inventory:
        placed = {r['family'] for r in json.loads(args.inventory.read_text()) if r['placements']}
    tracer = ctypes.CDLL(str(args.library.resolve())).trace_prop
    floats = np.ctypeslib.ndpointer(dtype=np.float32, ndim=2, flags='C_CONTIGUOUS')
    indices = np.ctypeslib.ndpointer(dtype=np.uint32, ndim=2, flags='C_CONTIGUOUS')
    tracer.argtypes = [ctypes.c_uint, ctypes.c_uint, floats, floats, floats, indices, floats]
    tracer.restype = ctypes.c_int
    for subdir in sorted(args.source.iterdir()):
        if not subdir.is_dir() or (args.kits and subdir.name not in args.kits):
            continue
        count = 0
        for path in sorted(subdir.glob('*.glb')):
            family = subdir.name+'/'+path.name.split('.')[0]+'.glb'
            if placed is not None and family not in placed:
                continue
            data = finish(path, subdir.name, tracer)
            if data is None:
                continue
            original = path.read_bytes()
            if data != original:
                out = args.output/subdir.name/path.name
                out.parent.mkdir(exist_ok=True, parents=True)
                out.write_bytes(data)
                if args.etc_manifest:
                    key = f'props/{subdir.name}/{path.name}'
                    updates[key] = sha256(original).hexdigest(), sha256(data).hexdigest()
                count += 1
        print(subdir.name, count, flush=True)
    if args.etc_manifest:
        stage_manifest(*args.etc_manifest, updates)


if __name__ == '__main__':
    main()
