"""Restore dressed stone and cut timber relief to five desktop atlas props.

Run python tools/blender/harbor_timber_relief.py INPUT_PROPS OUTPUT_PROPS [--check].
The input is the unmodified round-stone-20261230 export, laid out like props/.
The atlas and vertex layouts are revision specific. Only write over matching
source assets or into a fresh directory. NumPy 2.5.5, Pillow 13.0.0.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from alpine_frontier_relief import (
    buf,
    decode,
    encode,
    get,
    imagebuf,
    put,
    texture,
    unit,
)
from PIL import Image, ImageFilter

ASSETS = {
    "islands/rampart": "0bbd0309ed3be2b589a9",
    "islands/sblock": "31563487b6cffd69c441",
    "islands/steps": "652473b14f6bd1ab27ec",
    "forest/logpile": "d9e7aad0d14e3c0457b2",
    "forest/platform": "1f1aaeb2b3d885c94261",
}


def ramp(v):
    t = np.clip(v, 0, 1)
    return t * t * (3 - 2 * t)


def shape(name, pos):
    x, y, z = pos.T.copy()
    if name == "sblock":
        # Fractured shoulders and localized ashlars spalled at the foot.
        rim = ramp((np.abs(z) - 0.39) / 0.16)
        corner = ramp((np.abs(x) - 0.75) / 0.18)
        chips = (
            corner
            * rim
            * (
                0.014
                + 0.047 * ramp((y - 0.88) / 0.23) * (0.55 - 0.4 * np.sign(x * z))
                + 0.027 * ramp((0.26 - y) / 0.21)
            )
        )
        pos[:, 0] -= np.sign(x) * chips
        pos[:, 2] -= np.sign(z) * chips * 0.74
        pos[:, 1] -= ramp((y - 0.88) / 0.22) * (
            chips * 0.7 + 0.055 * rim * np.exp(-(((x - 0.355) / 0.19) ** 2))
        )
    elif name == "rampart":
        # A few failures in the coping keep an irregular lip without opening
        # either end of the retaining wall against neighbouring stonework.
        crest = ramp((y - 3.6) / 0.33) * ramp((z + 0.22) / 0.51)
        chip = 0.093 * np.exp(-(((x + 0.61) / 0.22) ** 2)) + 0.066 * np.exp(-(((x - 1.7) / 0.33) ** 2))
        pos[:, 1] -= crest * chip
        pos[:, 2] -= crest * (chip * 0.66 + 0.018 * np.square(np.sin(x * 4)))
    elif name == "steps":
        # Lower the worn nosing of each tread, leaving the hidden rear
        # overlap, riser feet and both retaining walls at their existing fit.
        step = np.rint((3.9 - z) / 0.6)
        lip = ramp((z - (3.9 - step * 0.6) + 0.16) / 0.11) * ramp((y - step * (2.65 / 13) - 0.03) / 0.11)
        foot = np.exp(-(((x - 0.16 * np.sin(step * 2.13)) / 0.47) ** 2)) * (np.abs(x) < 0.81)
        wear = lip * foot * (0.014 + 0.006 * np.cos(step * 1.55))
        pos[:, 1] -= wear
        pos[:, 2] -= wear * 0.76
    elif name == "logpile":
        # Each of eight logs has four bark rings and two independent cap
        # fans. Saw cuts must move both sides of every UV seam in one plane.
        for i, log in enumerate(pos.reshape(8, 88, 3)):
            for side in (-1, 1):
                end = side * log[:, 0]
                ix = end == end.max()
                a, b = (log[ix, 1:] - log[ix, 1:].mean(0)).T
                tilt = 0.085 * np.sin(i * 2.51 + side) * a + 0.054 * np.cos(i * 1.17 - side) * b
                log[ix, 0] += side * (tilt - tilt.max())
    elif name == "platform":
        # Spread the two outsized gaps across all twelve deck boards.
        # Trim the ends slightly out of square and seat them on the joists.
        for i, board in enumerate(pos[:288].reshape(12, 24, 3)):
            left = board[:, 0].min()
            board[:, 0] += (-1.466 + i * (2.718 / 11)) - left
            board[:, 2] += (board[:, 0] - board[:, 0].mean()) * (0.073 * np.sin(i * 2.7 + 0.3))
            board[board[:, 1] == board[:, 1].min(), 1] = 0.468


def carve(name, j, b, out):
    m = j["meshes"][0]["primitives"][0]
    a = m["attributes"]
    src = get(a["POSITION"], j, b)
    p = src.copy()
    shape(name, p)
    p[:] = np.clip(p, src.min(0), src.max(0))
    assert np.array_equal(src.min(0), p.min(0)) and np.array_equal(src.max(0), p.max(0)), name
    # Preserve existing hard edges and hand-smoothed normals. Accumulate
    # only the area-weighted change in orientation for each existing vertex.
    f = get(m["indices"], j, b).reshape(-1, 3)

    def faces(x):
        q = x[f]
        return np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])

    def smooth(v):
        s = np.zeros_like(p)
        for k in range(3):
            np.add.at(s, f[:, k], v)
        return unit(s)

    old, new = faces(src), faces(p)
    cos = np.sum(unit(old) * unit(new), axis=1)
    assert cos[np.linalg.norm(old, axis=1) > 1e-10].min() > 0.83, (name, cos.min())
    n = get(a["NORMAL"], j, b)
    n = unit(n + (smooth(new) - smooth(old)))
    assert np.allclose(np.linalg.norm(n, axis=1), 1, atol=1.0e-5)
    _, representatives, idx = np.unique(src, axis=0, return_index=True, return_inverse=True)
    assert np.array_equal(p, p[representatives[idx]])
    put(j, out, a["POSITION"], p)
    put(j, out, a["NORMAL"], n)
    return len(f), np.count_nonzero(np.any(p != src, axis=1))


def limestone(name, raw, fine, body, local):
    # Dark joints run between both pale and dark stones. Use their local
    # contrast as well as an absolute cutoff, so dark blocks remain raised.
    gap = ramp((131 - fine) / 45) * ramp((local - fine - 5) / 29)
    cut = ramp((115 - fine) / 57)
    z = -1.44 * gap - 1.02 * cut + 0.018 * (body - local) + 0.008 * (fine - body) + 0.004 * (raw - fine)
    if name == "steps":
        # UV islands on the right are the actual walking surfaces of the
        # first two treads. Two rotated strips sit below the parapets.
        y, x = np.ogrid[:1024, :1024]
        traffic = np.zeros_like(z)
        for left, top in ((826, 109), (826, 185), (4, 212), (198, 212)):
            dx = (x.astype("f4") - left - 93) / 93
            dy = y.astype("f4") - top
            wear = ramp((1 - np.abs(dx)) / 0.78) * ramp((69 - dy) / 4) * ramp(dy / 4)
            traffic += wear
            z -= wear * 0.94 * np.exp(-np.square((dy - 64) / 4))
        z *= 1 - 0.39 * traffic
    return z


def ashlar(rgb, raw, fine, body, local):
    # Pale marine limestone. Recess its pinholes, cut a dressed margin
    # around the upper edges and let water leave a darker band at the base.
    pores = ramp((local - fine - 8) / 57)
    z = 0.022 * (body - local) + 0.019 * (fine - body) + 0.007 * (raw - fine) - 1.17 * pores
    rgb += 0.19 * (raw - fine)[:, :, None] - 0.15 * (body - local)[:, :, None]
    for left, top, right, bottom in ((534, 6, 838, 299), (6, 326, 518, 617), (6, 626, 518, 919)):
        y, x = np.ogrid[0 : bottom - top, 0 : right - left]
        t = y.astype("f4")
        s = x.astype("f4")
        area = np.s_[top:bottom, left:right]
        d = np.minimum(t, np.minimum(s, right - left - s))
        raised = ramp((d - 9) / 5)
        grooves = (
            raised
            * ramp((37 - d) / 9)
            * np.square(np.sin(0.58 * (s + 0.56 * t) + 0.59 * np.sin(0.07 * s)))
        )
        bevel = np.exp(-np.square((d - 12 + 0.031 * (body[area] - local[area])) / 2.7))
        patina = ramp(
            (t + 6 * np.sin(s * 0.043) + 0.33 * (local[area] - body[area]) - bottom + top + 68) / 71
        )
        z[area] += 0.52 * raised - 0.48 * grooves - 1.29 * bevel
        rgb[area] *= (1 - 0.195 * patina - 0.084 * grooves - 0.108 * bevel)[:, :, None]
    return z


def logs(rgb, raw, fine, body, local):
    # Split bark plates and the exposed sapwood need different height scales.
    # Separate tonal variation between trunks from actual bark fissures.
    cleft = ramp((body - fine + 2) / 22) * ramp((local - fine + 4) / 28)
    z = 0.029 * (fine - body) + 0.022 * (body - local) + 0.012 * (raw - fine) - 0.83 * cleft
    y, x = np.ogrid[:208, :208]
    r = np.hypot(x.astype("f4") - 104, y.astype("f4") - 104)
    for i in range(4):
        patch = np.s_[:208, 208 * i : 208 * i + 208]
        grain = raw[patch] - body[patch]
        check = ramp((-grain - 20) / 52)
        rim = ramp((r - 81) / 17)
        # Keep the cut discs planar with raised grain and recessed checks.
        z[patch] = 0.021 * grain + 0.01 * (fine[patch] - local[patch]) - 1.45 * check - 1.93 * rim
        rgb[patch] *= (0.95 - 0.24 * rim - 0.31 * check)[:, :, None]
        rgb[patch] += 0.62 * grain[:, :, None]
    return z


def deck(rgb, raw, fine, body, local):
    z = 0.024 * (raw - fine) + 0.029 * (fine - body) + 0.015 * (body - local)
    # Weather the narrow edge islands alongside the top faces.
    rgb[898:1009] = rgb[898:1009] * 0.72 + raw[898:1009, :, None] * 0.28
    # Six alternating/reversed planks share the top strip. Bed the square
    # iron nails in shallow bruised sockets above the two supporting rails.
    for i in range(6):
        top = 424 + i * 79
        area = np.s_[top : top + 79, :790]
        y, x = np.ogrid[:79, :790]
        t = y.astype("f4")
        s = x.astype("f4")
        edge = ramp((np.abs(t - 39) - 29) / 8)
        fibre = t + 0.86 * np.sin(s * 0.012 + i) + 0.28 * np.sin(s * 0.033 + i * 3 + t * 0.2)
        spring = np.sin(fibre * 1.62 + 0.45 * np.sin(fibre * 0.68))
        split = ramp((local[area] - raw[area] - 9) / 37)
        z[area] += 0.105 * spring - 1.24 * split - 1.27 * edge
        # Sun-bleached latewood, silvery fibres and darker board edges.
        board = rgb[area]
        board[:] = board * 0.64 + raw[area][:, :, None] * 0.36
        board += (2.8 * spring + 0.39 * (raw[area] - body[area]) - 7 * edge - 6 * split)[:, :, None]
        for u in (102, 689):
            for v in (18, 60):
                dx = s - u - 1.6 * np.sin(i * 6.77 + v)
                dy = t - v - 1.9 * np.cos(i * 3 + u)
                dist = np.hypot(dx, dy)
                hole = ramp((5.5 - dist) / 3.4)
                head = ramp((2.42 - np.maximum(np.abs(dx + 0.13 * dy), np.abs(dy - 0.13 * dx))) / 0.76)
                z[area] += 0.96 * head - 1.54 * hole
                board[:] *= (1 - 0.53 * hole - 0.12 * ramp((11 - dist) / 6))[:, :, None]
                board[:] += (np.array([60, 56, 51], dtype="f4") - board) * head[:, :, None]
    return z


def material(name, j, b, out):
    atlas = texture(j, b, 0)
    mono = atlas.convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)

    def blur(r):
        return np.asarray(mono.filter(ImageFilter.GaussianBlur(r)), dtype="f4")

    raw = np.asarray(mono, dtype="f4")
    layers = (raw, blur(0.81), blur(2.4), blur(10))
    if name in ("rampart", "steps"):
        z = limestone(name, *layers)
    else:
        rgb = np.array(atlas, dtype="f4")
        z = {"sblock": ashlar, "platform": deck, "logpile": logs}[name](rgb, *layers)
        out[j["images"][0]["bufferView"]] = imagebuf(rgb, 85)
    # Tangent-space perturbation opposes the slope in increasing U and V.
    # Both the glTF and the renderer use image coordinates with V down.
    dy, dx = np.gradient(z)
    n = unit(np.stack((-dx, -dy, np.ones_like(dx)), axis=-1))
    # Decimate the broader stone and bark slopes separately from the
    # pigment. Leave the four-pixel plank fasteners at native resolution.
    size = {"sblock": 512, "platform": 1024, "rampart": 768, "steps": 768, "logpile": 768}[name]
    if size != 1024:
        n = unit(
            np.stack(
                [
                    np.asarray(Image.fromarray(q).resize((size, size), Image.Resampling.LANCZOS))
                    for q in n.transpose(2, 0, 1)
                ],
                axis=-1,
            )
        )
    normal = imagebuf(127.5 + n * 127.5 + 0.5, 79)
    j["materials"][0]["normalTexture"] = {"index": len(j["textures"])}
    j["textures"].append({"source": len(j["images"])})
    j["images"].append({"bufferView": len(out), "mimeType": "image/jpeg"})
    j["bufferViews"].append({"buffer": 0})
    out.append(normal)


def bake(rel, source):
    j, b = decode(source)
    out = [buf(i, j, b) for i in range(len(j["bufferViews"]))]
    name = rel.split("/")[1]
    count, moved = carve(name, j, b, out)
    material(name, j, b, out)
    data = encode(j, out)
    artifact, content = decode(data)
    old, original = decode(source)
    m = old["meshes"][0]["primitives"][0]
    assert m == artifact["meshes"][0]["primitives"][0]
    for key in (m["indices"], m["attributes"]["COLOR_0"], m["attributes"]["TEXCOORD_0"]):
        assert np.array_equal(get(key, old, original), get(key, artifact, content))
    assert texture(artifact, content, 0).size == texture(old, original, 0).size
    normal = texture(artifact, content, 1)
    assert normal.mode == "RGB" and max(normal.size) <= 1024
    normal.load()
    return data, count, moved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for rel, digest in ASSETS.items():
        file = rel + ".hd.glb"
        source = (args.source / file).read_bytes()
        if not hashlib.sha256(source).hexdigest().startswith(digest):
            raise ValueError("Unexpected input: " + file)
        result, tris, moved = bake(rel, source)
        target = args.dest / file
        ao = target.with_suffix(".ao")
        if ao.is_file():
            j, _ = decode(result)
            attr = j["meshes"][0]["primitives"][0]["attributes"]
            assert ao.stat().st_size == 1 + j["accessors"][attr["POSITION"]]["count"]
        if args.check:
            if target.read_bytes() != result:
                raise ValueError("Unmatched output: " + file)
        elif not target.exists() or target.read_bytes() == source:
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(result)
        elif target.read_bytes() != result:
            raise ValueError("Modified output: " + file)
        print(f"{rel}: {tris} triangles, {moved} vertices adjusted, {len(result) - len(source):+} bytes")


if __name__ == "__main__":
    main()
