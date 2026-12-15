"""Repose the existing imported Forest and Alpine plant kits, including their LODs.

Run on the previously finished assets, into a separate assets tree. Rebuild
only the matching ETC recipes with --manifest. No new mesh streams or cards.
The source tree must include each original GLB, its LODs and the fern AO.
Pass a copy of tools/etcgen.json for isolated package comparisons.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from forest_canopy import accessor, etcgen, save, with_mask
from foliage import rasterize
from forest_sprays import race_sprays
from harbour import components

FOREST = ("pine_hp", "pine", "pines", "birch", "oak", "maple", "young", "bush", "dead")
ALPINE = ("spruce", "pine", "pines", "larch", "rowan", "dwarf")
FLOOR = ("fern", "tuft", "flower", "lily")
FIRS = {"pine_hp", "pine", "pines", "spruce", "larch", "dead"}
MODELS = tuple("forest/" + k for k in FOREST + FLOOR) + tuple("alpine/" + k for k in ALPINE)


def streams(doc, blob):
    for primitive in doc["meshes"][0]["primitives"]:
        attr = primitive["attributes"]
        get = lambda k: accessor(doc, blob, 0, attr[k])
        yield (primitive, get("POSITION"), get("NORMAL"), get("COLOR_0"),
               accessor(doc, blob, 0, primitive["indices"]).reshape(-1, 3))


def directions():
    yaw, pitch = np.mgrid[0:np.pi:24j, -np.pi/2:np.pi/2:13j].reshape(2, -1)
    return np.stack((np.cos(yaw)*np.cos(pitch), np.sin(pitch), np.sin(yaw)*np.cos(pitch)))


VIEWS = directions()


def footprint(p, tri):
    # Total projected triangle area includes discarded texels and overlaps.
    # Evaluate both sides of every cutout, independent of depth culling.
    a, b, c = p[tri].transpose(1, 0, 2)
    area = np.cross(b-a, c-a) * .5
    return np.r_[np.abs(area @ VIEWS).sum(axis=0), np.linalg.norm(area, axis=1).sum()]


def growth(p, species, height, phase):
    x, y, z = p.T
    h = np.clip(y / height, 0, 1)
    radius = np.hypot(x, z)
    a = np.arctan2(z, x) + phase
    # A common growth field bends both wood and foliage. Coincident vertices
    # stay together even where the bark, twigs and cutouts have separate UVs.
    outward = np.clip(radius / (.18 * height), 0, 1)
    load = outward * np.minimum(1, 6*h)
    sky = np.clip((1-h)*9, 0, 1)
    if species in FLOOR:
        # Arch the fern fronds and separate the grass fans above their roots.
        bow = np.sin(h*np.pi) * np.cos(3*a + h*2)
        span = 1 + h * (.14 + .14*np.cos(3*a)) if species in ("tuft", "fern") else 1
        return np.column_stack((x*span + height*.105*h*h, y*(1 - .19*bow*bow),
                                z*span + height*.085*bow))
    if species in FIRS:
        # Some whorls reach into an opening, others have lost their outer
        # tips. The one tall leader and the old branches near its base stay.
        side = np.sin(2*a + 8*h) + .48*np.sin(5*a - 11*h)
        lobe = np.sin(3*a + 14*h) - .31*np.cos(4*a - 15*h)
        reach = 1 + load * (-.115 + .105*side)
        fall = (.036*lobe - .020 - .025*(1-h)) * load * sky
        twist = .09 * load * np.sin(7*h + a)
        if species == "pine_hp":
            # The roadside pine has real folded branch meshes all the way to
            # the stem. Keep its lower skirts and open the central silhouette.
            reach -= .09*load*np.sin(h*np.pi)**2
            fall += .035*load*sky*np.sin(15*h + a)
    else:
        # Each side of the broadleaf canopy has a different fork height and
        # spread. Shorter outer branch groups break up the formerly level top.
        reach = 1 + load * (-.095 + .115*np.sin(3*a + 4*h) + .047*np.cos(5*a - h))
        fall = .089*load*(.8*np.sin(3*a + h*4) + .34*np.cos(5*a - 2*h) - .25)
        twist = .105*load*np.sin(4*h + a)
        if species in ("bush", "dwarf"):
            fall -= .09*load*(1-h)
    # Subtle curvature of the main leader without moving the planting point.
    bend = height * h * (.025*np.sin(5*h + phase) + .023*h)
    return np.column_stack(((x*np.cos(twist) - z*np.sin(twist))*reach + bend,
                            y + height*fall,
                            (z*np.cos(twist) + x*np.sin(twist))*reach + .017*height*h*np.sin(6*h)))


def race_skirting(p, tri, q):
    # Redistribute the existing low sprays into three staggered fans. Their
    # inner ends still emerge from the trunk. Short shoots fill the dark
    # understorey at the base, leaving air between the higher branch tiers.
    for group in components(tri.ravel(), len(p)):
        v = p[group]
        centre = v.mean(0)
        r = np.linalg.norm(v[:, (0, 2)], axis=1)
        if centre[1] > 2.35 or r.max() < .7:
            continue
        fraction = np.clip((r-.12) / (r.max()-.12), 0, 1)
        a = np.arctan2(centre[2], centre[0])
        if r.max() < 1.5:
            # Local shoots between the five longer boughs.
            q[group, 1] = .15 + .49*q[group, 1] - .25*fraction
            q[np.ix_(group, [0, 2])] *= (1 + .42*fraction[:, None])
        else:
            q[group, 1] += fraction * (.30*np.cos(3*a + .4) - .13)
            q[group, 1] = np.maximum(q[group, 1], .065 + .055*np.cos(a))


def finish_part(key, p, normal, color, tri, leaves, height, low, high):
    species = key.split("/")[1]
    phase = (MODELS.index(key)+1) * 2.39996
    points = p.astype(float)
    warp = lambda v: growth(v, species, height, phase)
    q = warp(points)
    if species == "pine_hp" and leaves:
        race_skirting(points, tri, q)
    # Transform smooth normals by the inverse transpose of the growth field.
    e = np.eye(3)*.0005
    jac = np.stack([(warp(points+d)-warp(points-d))/.001 for d in e], axis=2)
    n = np.linalg.solve(jac.transpose(0, 2, 1), normal.astype(float)[:, :, None])[:, :, 0]
    n /= np.maximum(.00001, np.linalg.norm(n, axis=1))[:, None]
    q = np.clip(q, low, high)
    if leaves:
        orig = footprint(points, tri)
        trial = footprint(q, tri)
        ratio = np.max(trial / np.maximum(1e-8, orig))
        if ratio > .985:
            gain = np.sqrt(.985 / ratio)
            for group in components(tri.ravel(), len(p)):
                # Fold from the twig base, not from the centre of the card.
                # The racing pine's inner edge always meets the existing stem.
                v = q[group]
                anchor = v[np.argmin(np.hypot(v[:, 0], v[:, 2]))]
                q[group] = anchor + (v - anchor) * gain
        # Tilt the shading normals slightly out of the branch mass. Retain
        # their local folds and do not turn the underside towards the sky.
        outside = np.column_stack((q[:, 0], q[:, 1] * .08, q[:, 2]))
        outside /= np.maximum(.001, np.linalg.norm(outside, axis=1))[:, None]
        n = .86*n + .14*outside
        n /= np.linalg.norm(n, axis=1)[:, None]

    # Millimetre precision is sufficient for the trees. Keep roots and the
    # smaller plants more precise, and never exceed the original local bounds.
    scale = 4096 if height < 2 else 1024
    q = np.clip(np.rint(q*scale) / scale, low, high)
    q[points[:, 1] < .012] = points[points[:, 1] < .012]
    p[:] = q
    normal[:] = np.rint(n * 256) / 256
    if leaves:
        ratio = np.max(footprint(q, tri) / np.maximum(1e-8, orig))
        if ratio > 1.00001:
            raise ValueError(f"{key} projected area increased by {ratio-1:.3%}")
    else:
        ratio = None
    if leaves or species in FLOOR:
        maximum = np.iinfo(color.dtype).max
        rgb = color[:, :3].astype(float) / maximum
        h = q[:, 1] / height
        tip = np.clip(np.hypot(q[:, 0], q[:, 2]) / (.22*height), 0, 1)
        if species in FLOOR:
            # Dark bases and varied, splayed green tips form a second layer
            # under the trunks along the racing shoulder.
            rgb *= (.69 + .36*h + .1*tip)[:, None]
            if species == "tuft":
                rgb *= [.71, 1.20, .89]
        elif key.startswith("alpine/") and species in FIRS:
            up = np.clip((n[:, 1] - .22) * 1.52, 0, 1)
            exposed = up * (.16 + .34*tip + .14*h)
            rgb *= [.91, .96, 1.03]
            rgb += ([.91, .96, .995] - rgb) * exposed[:, None]
        else:
            rgb *= (.78 + .15*h + .12*tip + .055*n[:, 1])[:, None]
            if species in ("pine_hp", "pine", "pines"):
                rgb *= [.945, 1.02, 1.08]
        color[:, :3] = np.clip(np.rint(rgb * maximum / 3) * 3, 0, maximum)
    return ratio


def fern(source, target, doc, blob, part):
    # Replace the seven opaque clumps in forest_nature.fern with eight
    # arching fronds. Each has a folded rachis, five pairs of tapered leaflets
    # and a terminal leaflet. Retain the original vertex/index allocation.
    prim, pos, normals, colors, triangles = part
    uv = accessor(doc, blob, 0, prim["attributes"]["TEXCOORD_0"])
    assert (len(pos), len(triangles)) == (403, 136)
    bounds = pos.min(0), pos.max(0)
    rng = np.random.default_rng(556)
    offsets, points, coords = [], [], []
    for i in range(8):
        a = i * 2.399963 + rng.uniform(-.17, .17)
        radial = np.array([np.cos(a), 0, np.sin(a)])
        side = np.array([-radial[2], 0, radial[0]])
        up = np.array([0, 1, 0])
        spread = rng.uniform(.69, .98) if i < 5 else rng.uniform(.39, .61)
        elevation = rng.uniform(.4, .57) if i < 5 else rng.uniform(.66, .92)
        curl = rng.uniform(-.15, .15)
        def centre(t):
            return radial * (t**1.3 * spread) + up * (elevation * np.sin(2.23*t)) + side * (curl*t*t)

        origin, knee, tip = centre(0), centre(.46), centre(.93)
        v = [origin-side*.025, origin+side*.025, knee-side*.064, knee+side*.064, tip-side*.026, tip+side*.026]
        faces = [(v[0], v[2], v[1]), (v[1], v[2], v[3]), (v[2], v[4], v[3]), (v[3], v[4], v[5])]
        # A thin return below the rib keeps the stem readable at grazing angles.
        reverse = [(c, b, a) for a, b, c in faces[:2]]
        for j in range(5):
            t = .157 + .144*j
            for sign in (-1, 1):
                anchor = t + .018*sign
                length = (.085 + .159*np.sin(t*np.pi)) * (1.25 - .53*t)
                # Seat every leaflet on the actual two-piece centre rib.
                def rib(f):
                    if f < .46:
                        return origin + f/.46*(knee-origin)
                    return knee + (f-.46)/.47*(tip-knee)
                tip_point = rib(anchor+.113) + sign*side*length + radial*.076 - up*rng.uniform(.018, .122)
                faces.append((rib(anchor), rib(anchor+.189), tip_point))
        faces.append((v[4], centre(1.12), v[5]))
        faces.extend(reverse)
        first = len(points)
        for j, face in enumerate(faces):
            row = []
            for corner, pt in enumerate(face):
                if i < 5 and j == 1 and corner == 0:
                    row.append(first+2)
                else:
                    row.append(len(points))
                    points.append(pt)
                    # Follow one diagonal fern from stem to tip in the existing tile.
                    f = np.clip((pt @ radial) / (spread * 1.15), 0, 1)
                    across = pt @ side - curl*f*f
                    coords.append([.085 + .835*f + .62*across, .81 - .762*f + .73*across])
            offsets.append(row)
    points = np.asarray(points)
    points[:, 0] *= min(bounds[1][0]/points[:, 0].max(), bounds[0][0]/points[:, 0].min())
    points[:, 2] *= min(bounds[1][2]/points[:, 2].max(), bounds[0][2]/points[:, 2].min())
    points[:, 1] *= bounds[1][1]/points[:, 1].max()
    pos[:] = np.clip(points, *bounds)
    triangles[:] = offsets
    a, b, c = pos[triangles].transpose(1, 0, 2)
    face = np.cross(b-a, c-a)
    back = (face[:, 1] < 0) != (np.arange(len(face)) % 17 >= 15)
    triangles[back] = triangles[back, ::-1]
    face[back] *= -1
    face /= np.maximum(1e-8, np.linalg.norm(face, axis=1))[:, None]
    face[face[:, 1] < 0] *= -1
    face += [0, .50, 0]
    normals[triangles] = (face / np.linalg.norm(face, axis=1)[:, None])[:, None]
    x, y, z = pos.T
    reach = np.hypot(x, z)
    light = np.clip(.61*y + .46*reach, 0, 1)
    colors[:, :3] = np.rint([128, 164, 124] + light[:, None] * [104, 86, 80])
    # Keep the authored fern tile and its original inset.
    uv[:] = np.rint([8480, 49728] + np.clip(coords, 0, 1) * [7616, 15074])
    # The sidecar is indexed by vertex order. The crown sits in open air,
    # while lower joints are protected by the fronds immediately above.
    occlusion = np.rint(8 + 7*np.clip(1.42*light, 0, 1)).astype(np.uint8)
    dirt = np.rint(11*np.clip(1 - y/.19, 0, 1)).astype(np.uint8)
    ao = source.with_suffix(".ao").read_bytes()
    assert ao[0] == 2 and len(ao) == len(pos)+1
    target.with_suffix(".ao").write_bytes(ao[:1] + ((occlusion << 4) | dirt).tobytes())


def leaf_sheet(source, key):
    # Keep the diffuse colours on every visible texel. Two pixels of edge
    # colour suffice in fully transparent gutters because the mip generator
    # downsamples premultiplied RGBA before preserving alpha coverage.
    original = etcgen.glb_image(source, -1).convert("RGBA")
    a = np.asarray(original)
    if key == "forest/pine_hp":
        # The old race atlas had broad serrated fans. Fit finer twig groups
        # to those same three UV islands and retain its separate bark strip.
        fir = etcgen.glb_image(source.with_name("pines.glb"), 2)
        spray = np.array(race_sprays(fir, density=.62))
        spray[:172] = a[:172]
        assert (spray[:, :, 3] > 114).sum() < (a[:, :, 3] > 114).sum()
        a = np.asarray(etcgen.dilate(Image.fromarray(spray)))
    return with_mask(a[:, :, :3], a, 1.5)


def model(source, target, key, height):
    doc, binary = etcgen.read_glb(source)
    blob = bytearray(binary)
    parts = list(streams(doc, blob))
    joined = np.concatenate([p for _, p, *_ in parts])
    low, high = joined.min(0), joined.max(0)
    height = height or high[1]
    if key == "forest/fern":
        fern(source, target, doc, blob, parts[0])
        pos = parts[0][1]
        acc = doc["accessors"][parts[0][0]["attributes"]["POSITION"]]
        acc.update(min=pos.min(0).tolist(), max=pos.max(0).tolist())
        save(target, doc, blob)
        return height, 0
    ratio = 0
    for prim, p, n, color, tri in parts:
        leaves = prim.get("material") == 1
        ratio = finish_part(key, p, n, color, tri, leaves, height, low, high) or ratio
        acc = doc["accessors"][prim["attributes"]["POSITION"]]
        acc.update(min=p.min(0).tolist(), max=p.max(0).tolist())
    replacement = leaf_sheet(source, key) if ratio and doc.get("images") else None
    save(target, doc, blob, replacement)
    return height, ratio


def materials(path):
    doc, blob = etcgen.read_glb(path)
    models = []
    for prim, pos, normal, color, idx in streams(doc, blob):
        pbr = doc["materials"][prim["material"]]["pbrMetallicRoughness"]
        if "baseColorTexture" in pbr:
            image = doc["textures"][pbr["baseColorTexture"]["index"]]["source"]
            tex = np.asarray(etcgen.glb_image(path, image).convert("RGBA"), np.float32)/255
        else:
            tex = np.array(pbr["baseColorFactor"], np.float32).reshape(1, 1, 4)
            tex[:, :, :3] **= 1/2.2
        uv = accessor(doc, blob, 0, prim["attributes"]["TEXCOORD_0"])
        models.append(dict(pos=pos, uv=uv, idx=idx, col=color/255, tex=tex,
                           shade=.93 + .07*normal[:, 1]))
    return models


def distant(source, target, model_path):
    """Project the changed branches onto the existing two orthogonal cards."""
    doc, raw = etcgen.read_glb(source)
    blob = bytearray(raw)
    original = np.asarray(etcgen.glb_image(source, 0).convert("RGBA"))
    height, width = original.shape[:2]
    models = materials(model_path)
    attr = doc["meshes"][0]["primitives"][0]["attributes"]
    p, uv = (accessor(doc, blob, 0, attr[k]) for k in ("POSITION", "TEXCOORD_0"))
    rebuilt = np.zeros_like(original)
    for i, (right, front) in enumerate([((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0))]):
        pic, (left, bottom, wide, tall) = rasterize(models, np.array(right), np.array(front), width//2, height)
        # Invert the unchanged world-to-impostor coordinates. The original
        # race pine used a narrower image gutter than the other species.
        side = slice(i*10, (i+1)*10)
        sx, x0 = np.polyfit(2*uv[side, 0]-i, p[side] @ right, 1)
        sy, y0 = np.polyfit(uv[side, 1], p[side, 1], 1)
        img = Image.fromarray(np.uint8(np.clip(pic*255+.5, 0, 255)))
        matrix = (sx/wide, 0, (x0-left)*width*.5/wide, 0, -sy/tall, (bottom+tall-y0)*height/tall)
        img = img.transform(img.size, Image.Transform.AFFINE, matrix, Image.Resampling.BILINEAR)
        rebuilt[:, i*width//2:(i+1)*width//2] = np.asarray(img)
    # Match the existing far-field exposure to avoid a value pop at handoff.
    rgb = rebuilt[:, :, :3].astype(float)
    old = original[original[:, :, 3] > 114, :3]
    alpha = rebuilt[:, :, 3]
    gain = np.median(old, axis=0) / np.maximum(np.median(rgb[alpha > 114], axis=0), 1)
    rebuilt[:, :, :3] = np.uint8(np.clip(rgb * np.clip(gain, .65, 2.5), 0, 255))
    if (alpha > 114).sum() > len(old):
        threshold = np.partition(alpha.ravel(), -(len(old)+1))[-(len(old)+1)]
        alpha[:] = np.rint(alpha * (114.0 / threshold))
    apron = np.asarray(etcgen.dilate(Image.fromarray(rebuilt)))
    # Keep a two-pixel colour apron around the alpha silhouette. Masking the
    # unused background avoids storing fine RGB noise in discarded texels.
    rgb = np.rint(apron[:, :, :3].astype(float) / 4) * 4
    image = with_mask(rgb, rebuilt, 2)
    save(target, doc, blob, image)


def build(item):
    key, source, dest = item
    base = source / "props" / key
    out = dest / "props" / key
    out.parent.mkdir(exist_ok=True, parents=True)
    height = None
    ratios = []
    for path in [base.with_suffix(".glb"), *sorted(base.parent.glob(base.name + ".lod*.glb"))]:
        height, ratio = model(path, out.parent / path.name, key, height)
        ratios.append(round(float(ratio), 5))
    far = base.with_suffix(".impostor.glb")
    if far.exists():
        distant(far, out.with_suffix(".impostor.glb"), out.with_suffix(".glb"))
    return key, ratios


def update(entries, source, root, keys):
    for entry in entries:
        src = entry["src"][0]
        key = src.removeprefix("props/").split(".")[0]
        if key not in keys:
            continue
        # The manifest also contains earlier 128-pixel impostor variants.
        # Retain those records and allow repeat runs against a refreshed file.
        digest = etcgen.sha((root / src).read_bytes())
        if entry.get("s") not in (digest, etcgen.sha((source / src).read_bytes())):
            continue
        entry["s"] = digest
        if ".impostor." in src or entry["p"].endswith(".m2.etc"):
            encoded = etcgen.encode(entry, str(root))
            entry["o"] = etcgen.sha(encoded)
            (root/entry["p"]).write_bytes(encoded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--manifest", type=Path, help="ETC recipe file to update")
    parser.add_argument("--only", nargs="+", choices=MODELS, default=MODELS)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if args.source.resolve() == args.dest.resolve():
        parser.error("use a separate output directory")
    with ProcessPoolExecutor(args.workers) as pool:
        for name, ratios in pool.map(build, [(k, args.source, args.dest) for k in args.only]):
            print(name, "cutout area ratios", ratios, flush=True)
    if args.manifest:
        entries = json.loads(args.manifest.read_text())["entries"]
        update(entries, args.source, args.dest, args.only)
        args.manifest.write_text('{"entries":[\n' + ',\n'.join(json.dumps(e, separators=(',', ':')) for e in entries) + '\n]}\n')
