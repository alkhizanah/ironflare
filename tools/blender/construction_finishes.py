"""Assign Construction HD UV charts to finish.zig classes, including shared LODs.

Run with the original Construction export and destination directories.
--check compares results without writing. Only opaque vertex alpha is edited.
Coordinates use the 288-unit Construction chart layout, V increases down.
"""

import argparse
import hashlib
from pathlib import Path

import numpy as np
from alpine_frontier_relief import decode, get, texture

# Metal, rust, painted metal, painted wood, wood, stone, glass.
# 255 retains matte or the prop-specific fallback from assignPainted.
M, R, P, B, W, S, G = 254, 253, 252, 251, 250, 249, 248
NAMES = [
    "cabins",
    "core",
    "crane",
    "drums",
    "formwork",
    "frame",
    "genset",
    "hoarding",
    "ibc",
    "lamp",
    "lights",
    "mixer",
    "pallet",
    "pedbar",
    "peg",
    "pipes",
    "precast",
    "rebar",
    "roofpour",
    "scaffold",
    "scafstack",
    "sign",
    "silo",
    "skip",
    "spool",
    "stone_a",
    "stone_b",
    "tower",
    "tower2",
    "tplate",
    "tubes",
    "weight",
    "wrap",
    "wraptubes",
]


def classify(name, x, y, rgb, colors):
    r, g, b = rgb.T.astype(float)
    vr, vg, vb = colors.T.astype(float)
    wood = (r > b + 23) & (g > b + 10) & (r > g + 10)
    yellow = (r > b + 60) & (g > b + 48)
    gray = (abs(r - b) < 24) & (abs(g - b) < 20)
    a = np.full(len(x), 255, np.uint8)
    if name == "cabins":
        a[:] = P
        a[(x > 215) & (y > 123) & (y < 238) & ~yellow] = M
        for l, t, w, h in (
            (15, 36, 38, 35),
            (109, 36, 20, 35),
            (160, 36, 37, 35),
            (222, 36, 36, 35),
            (74, 44, 16, 17),
        ):
            a[(x > l) & (x < l + w) & (y > t) & (y < t + h)] = G
    elif name == "core":
        a[(y > 253) & (r > g + 15)] = R
        a[(y > 275) & (x > 36) & (x < 145)] = W
        a[(x > 185) & (x < 244) & (y > 229) & gray] = M
    elif name == "crane":
        a[gray & (r > 64) & (r < 180)] = M
        a[(b > r + 12) & (g > r + 4) & (y > 108) & (y < 182)] = G
    elif name == "drums":
        a[y < 174] = P
        a[(x > 148) & (y > 135) & (y < 174)] = M
        a[y >= 175] = W
    elif name == "formwork":
        a[:] = P
        a[gray] = M
        a[(y > 210) | ((y > 187) & (x > 77) & (x < 219) & wood & ~yellow)] = W
    elif name == "frame":
        a[:] = P
        a[gray] = M
        a[(x > 229) & (y > 61) & (y < 90) & wood] = W
        a[(x > 47) & (x < 99) & (y > 261)] = S
    elif name == "genset":
        a[gray & (r > 72)] = M
    elif name == "hoarding":
        a[:] = W
        a[x < 230] = B  # Painted front/back boards, raw timber bracing.
        a[(x > 255) & (y > 220)] = S
    elif name == "ibc":
        a[(y > 189) & (y < 231) & (x < 208)] = M
        a[(x > 205) & (y > 189) & (y < 220)] = M
    elif name == "lamp":
        a[(r > 38) & gray] = M
        a[yellow] = P
        a[(y > 32) & (y < 56) & (((x > 68) & (x < 95)) | ((x > 129) & (x < 156)))] = G
    elif name == "lights":
        a[(r > 38) & gray] = M
        a[yellow | ((x > 104) & (x < 172) & (y > 95))] = P
        a[((x > 231) & (x < 270) & (y > 9) & (y < 31)) | ((x > 257) & (x < 280) & (y > 187) & (y < 209))] = G
    elif name == "mixer":
        a[(r > 39) & gray] = M
        a[yellow] = P
        a[(x < 113) & (y > 85) & (y < 111)] = 255
        a[(x < 204) & (y > 149) & (y < 208)] = S
    elif name == "pallet":
        a[(x > 144) & (y < 144)] = W
    elif name == "pedbar":
        a[(r > 138) | (x < 97)] = P
        a[(x > 98) & (r > 56) & (r < 142) & gray] = M
    elif name == "peg":
        a[vr < 200] = W
        a[vr >= 200] = B
    elif name in ("pipes", "precast"):
        a[wood] = W
        # Hollow cores are dark concrete. Only timber spacers change class.
    elif name == "rebar":
        a[(y >= 118) & (y < 177)] = W
        a[(y >= 177) & (y < 191) & (x > 114) & gray] = M
    elif name in ("roofpour", "weight"):
        a[:] = S
        a[vr > vg + 30] = R
    elif name == "scaffold":
        a[:] = M
        a[yellow] = P
        a[((y > 173) & (y < 248)) | ((y > 247) & (x > 242) & (y < 268)) | ((y < 85) & wood & ~yellow)] = W
    elif name == "scafstack":
        a[:] = M
        a[(y > 115) & (y < 168)] = W
        a[(y > 168) & wood] = W
    elif name == "sign":
        a[(y > 110) | ((x > 163) & gray)] = M
    elif name == "silo":
        a[gray & (r < 145) & (r > 39)] = M
    elif name == "skip":
        a[(x > 214) & (y > 92) & wood & ~yellow] = R
        a[gray & (r > 80)] = M
    elif name == "spool":
        a[(y < 75) & (x > 93) & (x < 170)] = W
        a[(x > 132) & (x < 266) & (y > 106) & (y < 239) & wood] = W
        a[(y > 226) & (x < 146) & wood] = W
        a[(x < 118) & (y > 124) & (y < 226)] = R
        a[(x > 160) & (y < 57) & gray] = M
    elif name.startswith("stone_"):
        a[:] = S
    elif name in ("tower", "tower2"):
        a[:] = S
        a[wood & ~yellow] = W
        a[yellow] = P
        a[(vb > vr + 10) | (b > r + 12)] = M
        a[vg > vr + 60] = 255
    elif name == "tplate":
        a[:] = M
        a[(x < 223) & (y > 126) & (y < 231)] = R
    elif name in ("tubes", "wraptubes"):
        a[:] = M
        a[vr > vb + 32] = W
    elif name == "wrap":
        a[(y < 94) | ((x > 219) & (y < 153)) | ((y > 175) & (y < 194))] = W
    return a


def islands(tris, vertices):
    # Preserve UV seams. Connect only actual shared indices so a single
    # triangle can never interpolate between different finish IDs.
    labels = np.arange(vertices)
    left, right = tris[:, 0].repeat(2), tris[:, 1:].ravel()
    while True:
        left, right = labels[left], labels[right]
        diff = left != right
        if not diff.any():
            break
        left, right = left[diff], right[diff]
        np.minimum.at(labels, np.maximum(left, right), np.minimum(left, right))
        labels = labels[labels]
    while not np.array_equal(labels, labels[labels]):
        labels = labels[labels]
    return labels


def process(source, name, atlas):
    doc, body = decode(source)
    dst = bytearray(source)
    stats = np.zeros(8, dtype=int)
    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            attrs = pr["attributes"]
            col = get(attrs["COLOR_0"], doc, body)
            uv = get(attrs["TEXCOORD_0"], doc, body)
            pos = get(attrs["POSITION"], doc, body)
            tri = get(pr["indices"], doc, body).reshape(-1, 3)
            if col.dtype != np.uint8 or col.shape[1] != 4:
                raise ValueError("Expected RGBA8")
            center = uv[tri].mean(axis=1)
            px, py = (np.clip(center, 0, 0.999999) * np.array(atlas.shape[:2][::-1])).astype(int).T
            tag = classify(name, *(center * 288).T, atlas[py, px], col[tri, :3].mean(axis=1))
            if name == "cabins":
                # Frames share the glass chart borders. Only broad panes are glass.
                extent = np.ptp(uv[tri], axis=1) * 288
                tag[(tag == G) & ((extent.min(axis=1) < 4) | (extent.max(axis=1) > 45))] = P
            labels = islands(tri, len(col))
            a, b, c = pos[tri].transpose(1, 0, 2)
            area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
            votes = np.zeros((len(col), 8))
            np.add.at(votes, (labels[tri[:, 0]], 255 - tag), np.maximum(area, 1e-11))
            tags = 255 - votes.argmax(axis=1)[labels]
            # Preserve previously authored tags, including connected faces.
            old = col[:, 3].copy()
            locked = np.unique(labels[old != 255])
            mask = ~np.isin(labels, locked)
            col[mask, 3] = tags[mask]
            if (np.ptp(col[tri, 3], axis=1) > 0).any() or not np.array_equal(col[~mask, 3], old[~mask]):
                raise ValueError("Mixed material triangle or changed original finish")
            stats += np.bincount(255 - col[tri[:, 0], 3], minlength=8)
            ac = doc["accessors"][attrs["COLOR_0"]]
            view = doc["bufferViews"][ac["bufferView"]]
            if ac.get("byteOffset", 0) or col.nbytes != view["byteLength"]:
                raise ValueError("Expected packed colors")
            start = len(source) - len(body) + view.get("byteOffset", 0)
            dst[start : start + col.nbytes] = col.tobytes()
    return dst, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--check", action="store_true")
    opt = ap.parse_args()
    digest = hashlib.sha256()
    files = sorted(f for name in NAMES for f in opt.source.glob(name + ".hd*.glb"))
    for f in files:
        digest.update(f.read_bytes())
    if digest.hexdigest() != "9fdfd6da9044404678f234e86e029e528bc5f6f030ac20807c509eaaa6834c1a":
        raise SystemExit("Unexpected source atlas or LOD export")
    if not opt.check:
        opt.output.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        j, b = decode((opt.source / (name + ".hd.glb")).read_bytes())
        atlas = np.asarray(texture(j, b, 0).convert("RGB").resize((576, 576)))
        for file in sorted(opt.source.glob(name + ".hd*.glb")):
            raw = file.read_bytes()
            result, stats = process(raw, name, atlas)
            if result == raw:
                continue
            out = opt.output / file.name
            if opt.check:
                if out.read_bytes() != result:
                    raise SystemExit(f"Mismatch {file.name}")
            else:
                out.write_bytes(result)
            print(file.name, *stats)


if __name__ == "__main__":
    main()
