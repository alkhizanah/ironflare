"""Finish the Forest Camp conifers, broadleaf trees and hazel from a frozen assets tree.

python3 tools/foliage/camp_canopy.py BASE_ASSETS OUTPUT_ASSETS --manifest ETCGEN_COPY

Use the finished woodland kit before this pass as BASE_ASSETS. Ship the output
GLBs, the six impostor ETCs and the updated manifest. Near textures, triangle
indices, vertex order, material slots, AO and bounding boxes stay unchanged.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from woodland import components, etcgen, footprint, save, streams
from forest_canopy import TOOLS, with_mask

sys.path.insert(0, str(TOOLS / "blender/vegetation"))
import leaf_cards

# Maximum shortening in the open sectors. The old pine already has bare limbs.
PRUNE = {"pine": 0.18, "pines": 0.38, "young": 0.36, "birch": 0.34, "oak": 0.32, "bush": 0.32}

# Shadow, skylight and the green channel of the old median leaf tint.
BROADLEAF = {
    "young": ((38, 48, 39), (100, 111, 83), 78),
    "birch": ((43, 50, 44), (111, 120, 98), 69),
    "oak": ((40, 47, 38), (107, 110, 77), 78),
    "bush": ((46, 54, 40), (109, 114, 80), 75),
}


def shape(name, bark, p, tri, height):
    """Pull individual sprays toward their twig. Keep the leader and outer limits."""
    lo, hi = p.min(0), p.max(0)
    q = p.copy()
    groups = components(tri.ravel(), len(p))
    grid = 4096 if height < 2 else 1024
    for group in groups:
        v = p[group]
        if np.any((v == lo) | (v == hi)):
            continue
        x, y, z = v.mean(0) / height
        angle = np.arctan2(z, x)
        # Thin alternating patches along the branch whorls and leave other
        # boughs at full length. Evaluate in tree coordinates at every LOD.
        patch = np.cos(3 * angle + 12 * y) + 0.58 * np.sin(5 * angle - 17 * y)
        amount = PRUNE[name] * np.clip(0.35 + 0.62 * patch, 0, 1)
        distance = ((v[:, None] - bark) ** 2).sum(2)
        root = v[distance.min(1).argmin()]
        q[group] = np.rint((v + amount * (root - v)) * grid) / grid

    # The narrow triangles beside twig roots can collapse when rounded.
    # Keep the complete spray intact if any face would invert.
    def faces(points):
        a, b, c = points[tri].transpose(1, 0, 2)
        return np.cross(b - a, c - a)

    failed = np.zeros(len(p), bool)
    failed[tri[(faces(p) * faces(q)).sum(1) <= 0]] = True
    for group in groups:
        if failed[group].any():
            q[group] = p[group]
    assert np.array_equal(q.min(0), lo) and np.array_equal(q.max(0), hi)
    ratio = np.max(footprint(q, tri) / footprint(p, tri))
    if ratio > 1:
        raise ValueError(f"{name} projected card area increased by {ratio - 1:.2%}")
    p[:] = q
    return ratio


def shelter(p, canopy, height):
    """Estimate the upper hemisphere covered by leaf clusters at each vertex."""
    centres, area = canopy
    exposure = []
    # Evaluate every LOD against the same detailed crown. Treat a group of
    # cutout leaves as a translucent patch of sky, weighted by solid angle.
    for start in range(0, len(p), 128):
        d = centres - p[start:start + 128, None, :]
        r2 = (d * d).sum(2) + (0.027 * height) ** 2
        up = np.clip(d[:, :, 1] / np.sqrt(r2), 0, 1)
        cover = (up * area / (r2 + area)).sum(1)
        exposure.extend(np.exp(-0.20 * cover))
    return np.array(exposure)


def shade(name, pos, normals, colour, canopy, height):
    sky = shelter(pos, canopy, height)
    h = pos[:, 1] / height
    # Keep the old per-spray occlusion, then separate shaded blue-green
    # undersides from warmer tips. No preferred sun azimuth is baked in.
    up = np.clip(normals[:, 1], 0, 1)
    tip = np.clip(0.63 * sky + 0.23 * up + 0.14 * h, 0, 1)
    if name in BROADLEAF:
        # The broadleaf kits use neutral cutouts and per-vertex pigment.
        shadow, lit, median = BROADLEAF[name]
        rgb = shadow + (np.array(lit) - shadow) * tip[:, None]
        rgb *= (0.72 + 0.28 * colour[:, 1] / median)[:, None]
    else:
        shadow = np.array([0.64, 0.72, 1.04])
        lit = np.array([1.18, 1.04, 1.30])
        rgb = colour[:, :3] * (shadow + (lit - shadow) * tip[:, None])
    colour[:, :3] = np.clip(3 * np.rint(rgb / 3), 0, 255)


def bake(name, source, target):
    canopy = None
    for suffix in (".glb", ".lod1.glb", ".lod2.glb"):
        file = name + suffix
        doc, data = etcgen.read_glb(source / file)
        blob = bytearray(data)
        trunk, spray = streams(doc, blob)
        _, p, n, colour, tri = spray
        if canopy is None:
            height = p[:, 1].max()
        ratio = shape(name, trunk[1], p, tri, height)
        if canopy is None:
            a, b, c = p[tri].transpose(1, 0, 2)
            area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
            canopy = (a + b + c) / 3, area
        shade(name, p, n, colour, canopy, height)
        save(target / file, doc, blob)
        print(f"{file}: {len(trunk[-1]) + len(tri)} tris, peak projected area {ratio:.1%}")
    impostor(name, source, target)


def impostor(name, source, target, output=None):
    """Project the actual twig and needle cutouts onto the original crossed cards."""
    file = name + ".impostor.glb"
    original, doc, images = leaf_cards.load(source / file)
    card = original[0]
    old = images[0]
    h, w = old.shape[0], old.shape[1] // 2
    mesh = leaf_cards.load(target / (name + ".glb"))[0]
    result = np.zeros_like(old)
    for i, (right, front) in enumerate((((1, 0, 0), (0, 0, 1)), ((0, 0, -1), (1, 0, 0)))):
        side = np.abs(card["p"] @ front) < 0.001
        side &= (card["uv"][:, 0] * 2).astype(int).clip(0, 1) == i
        dx, x0 = np.polyfit(card["uv"][side, 0] * 2 - i, card["p"][side] @ right, 1)
        dy, y0 = np.polyfit(card["uv"][side, 1], card["p"][side, 1], 1)
        rgb, alpha, leaf = leaf_cards.view(mesh, right, front, (x0, x0 + dx, y0 + dy, y0),
                                          w, h, dict(depth=0.36, up=0.08, grain=0))
        # The far cards have upward-facing normals and see more sky than a
        # folded branch. Temper highlights but preserve the fine tip relief.
        green = rgb[:, :, 1:2]
        tint = 0.63 * rgb + 0.37 * green
        tint *= 1.06 / (1 + 0.48 * green)
        if name != "cherry":
            rgb += (tint - rgb) * leaf[:, :, None]
        # Preserve projected branches. Smaller terminal leaves interrupt the
        # long vertical bands where two or more folded sprays overlap.
        if name in BROADLEAF:
            aspect = abs(dy / dx) * w / h
            size = 0.012 if name == "bush" else 0.008
            leaves, mask = leaf_cards.dabs(rgb, alpha, leaf, aspect, size, 1.9, 11 + i)
            amount = leaf * mask
            pigment = np.clip(leaves / np.maximum(rgb, 0.025), 0.44, 1.6)
            rgb *= 1 + 0.78 * amount[:, :, None] * (pigment - 1)
            alpha *= 1 - 0.70 * leaf * (1 - mask)
        # Maintain the small twig silhouettes when box-filtered into distant mips.
        alpha = np.clip((alpha - 0.34) * 1.38 + 0.45, 0, 1)
        result[:, i * w:(i + 1) * w, :3] = rgb
        result[:, i * w:(i + 1) * w, 3] = alpha
    old_count = (old[:, :, 3] > 0.45).sum()
    alpha = result[:, :, 3]
    if (alpha > 0.45).sum() > old_count:
        threshold = np.partition(alpha.ravel(), -old_count - 1)[-old_count - 1]
        alpha *= 0.445 / threshold
    packed = np.asarray(etcgen.dilate(Image.fromarray(np.uint8(np.clip(result * 255 + 0.5, 0, 255)))))
    image = with_mask(np.rint(packed[:, :, :3].astype(float) / 3) * 3, packed, 2)
    save(output or target / file, doc, etcgen.read_glb(source / file)[1], image)
    print(f"{file}: coverage {(np.asarray(image)[:, :, 3] > 114).sum() / old_count:.1%}")


def manifest(path, source, target):
    # Several older card sizes share the filename. Only update recipes for
    # the active source digest. The near GLB embeds unchanged bark and leaves.
    doc = json.loads(path.read_text())
    for name in PRUNE:
        for tag in ("", ".impostor"):
            src = f"props/forest/{name}{tag}.glb"
            before = etcgen.sha((source / src).read_bytes())
            after = etcgen.sha((target / src).read_bytes())
            entries = [e for e in doc["entries"] if e["src"][0] == src and e["s"] in (before, after)]
            if len(entries) != (1 if tag else 2):
                raise ValueError(f"missing or ambiguous ETC recipes for {src}")
            for entry in entries:
                entry["s"] = after
                if tag:
                    data = etcgen.encode(entry, target)
                    (target / entry["p"]).write_bytes(data)
                    entry["o"] = etcgen.sha(data)
    rows = (json.dumps(e, separators=(",", ":")) for e in doc["entries"])
    path.write_text('{"entries":[\n' + ",\n".join(rows) + "\n]}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.target.resolve():
        parser.error("use a separate staging tree")
    forest = Path("props/forest")
    (args.target / forest).mkdir(exist_ok=True, parents=True)
    for species in PRUNE:
        bake(species, args.source / forest, args.target / forest)
    if args.manifest:
        manifest(args.manifest, args.source, args.target)
