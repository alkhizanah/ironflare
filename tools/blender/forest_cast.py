"""Bake the Forest sculpt into actual tangent-space maps for close-up lighting.

python3 tools/blender/forest_cast.py SOURCE_FOREST STAGING_FOREST [NAMES ...]
Use the painted HD kit directly after vegetation/forest_relief.py. Leave the
AO ordering, silhouettes and phone meshes intact. Only the woodshed gets
new colour art, for the eight exposed log ends at the foot of its atlas.
"""

import argparse
import io
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image

from alpine_frontier_relief import buf, decode, encode, get, put, texture
from vegetation.forest_relief import PANELS, blur, sculpt


KITS = {
    "bark": "cordwood fallen firewood roots stump",
    "masonry": "boulder firepit rock spire",
    "cloth": "dome tent walltent",
    "boards": "bench fence lantern rack table",
    "shelter": "aframe leanto outhouse porch washhouse woodshed",
}
GROUP = {name: kit for kit, names in KITS.items() for name in names.split()}
# The grid is measured in texels. A sewn seam casts a much shallower
# slope than a split in bark or a bed joint between stones.
SCALE = {
    "bark": 0.62,
    "cut": 0.48,
    "endgrain": 0.41,
    "stone": 0.64,
    "deck": 0.49,
    "beam": 0.43,
    "board": 0.40,
    "canvas": 0.27,
    "sheet": 0.26,
    "cord": 0.39,
    "fold": 0.5,
    "shingle": 0.56,
    "char": 0.57,
}


def normal_map(name, source):
    size = 512 if GROUP[name] in ("shelter", "masonry") or name in ("stump", "walltent") else 384
    color = source.convert("L").resize((size, size), Image.Resampling.LANCZOS)
    lum = np.asarray(color, dtype="f4")
    # Smooth changes in pigment and baked light should not turn into ridges.
    detail = lum - blur(lum, 2.6)
    z = np.clip(detail * 0.010, -0.45, 0.33)
    rng = np.random.default_rng(sum((i + 1) * ord(c) for i, c in enumerate(name)))
    for left, top, right, bottom, style in PANELS[name]:
        x, y, r, b = [a * size // 256 for a in (left, top, right, bottom)]
        panel = lum[y:b, x:r]
        family = style.split("_")[0]
        h = sculpt(panel, style, rng)
        # Preserve relief on the actual dark gaps between shingles, fasteners
        # and boards even where the material is illuminated from the other side.
        if family in ("deck", "beam", "board", "shingle", "stone", "bark"):
            recess = np.clip((blur(panel, 2) - panel - 9) / 45, 0, 1)
            h -= recess * 0.65
        z[y:b, x:r] += h * SCALE[family]
    dy, dx = np.gradient(z)
    fac = 127.5 / np.sqrt(1 + dx * dx + dy * dy)
    # Texture V follows image rows in the renderer's derivative basis.
    normal = np.stack((127.5 - fac * dx, 127.5 - fac * dy, 127.5 + fac), -1)
    out = io.BytesIO()
    Image.fromarray(np.rint(normal).astype("u1")).save(out, "JPEG", quality=81, subsampling=0, optimize=False)
    return out.getvalue()


def sapwood(source, original, staging):
    """Cut irregular rings about an eccentric heart, inside a rough bark collar."""
    assert source.size == (2048, 2048)
    rgb = np.array(source.convert("RGB"))
    rng = np.random.default_rng(431)
    y, x = (np.indices((136, 136)) - 67.5) / 65
    angle = np.arctan2(y, x)
    for i in range(8):
        phase = rng.uniform(0, 6.28)
        grain = rng.normal(0, 1, x.shape)
        wobble = np.sin(5 * angle + phase) + 0.42 * np.sin(11 * angle + 3 * phase)
        border = np.hypot(x, y) + 0.019 * wobble + 0.009 * grain
        a, b = rng.uniform(-0.135, 0.135, 2)
        dx, dy = x - a, y - b
        r = np.hypot(dx, dy) * (1 + 0.017 * wobble) + 0.007 * np.sin(21 * x + 5 * y)
        year = r * rng.uniform(10, 16) + 0.17 * np.sin(19 * r) + 0.022 * grain
        late = (0.5 + 0.5 * np.cos(6.283 * year)) ** 4
        cut = 1 - 0.185 * late + 0.054 * grain + 0.025 * np.sin(139 * x + 5 * y)
        cut -= 0.17 * np.clip((0.79 - r) * 4, 0, 1)
        for _ in range(rng.integers(1, 4)):
            theta = rng.uniform(0, 6.283)
            u = dx * np.cos(theta) + dy * np.sin(theta)
            v = dy * np.cos(theta) - dx * np.sin(theta)
            v += 0.01 * np.sin(27 * u) + 0.004 * grain
            width = np.clip((u - rng.uniform(0.08, 0.68)) * 0.049, 0, 0.026)
            cut -= np.clip((width - abs(v)) * 64, 0, 0.79)
        bark = np.clip((border - rng.uniform(0.77, 0.84)) * 28, 0, 1)
        bark_tone = 1 + 0.17 * grain + 0.15 * np.sin(49 * angle + phase + 11 * r)
        color = (cut * (1 - bark))[..., None] * [191, 147, 104]
        color += (bark * bark_tone)[..., None] * [74, 50, 35]
        rgb[-136:, i * 136 : (i + 1) * 136] = np.clip(color, 0, 255)
    # Replace only the bottom strip of whole JPEG blocks. Recompressing the
    # entire 2K atlas softens the fine timber grain in the other charts.
    with tempfile.NamedTemporaryFile(dir=staging, suffix=".jpg") as patch:
        Image.fromarray(rgb[-144:, :1088]).save(patch, "JPEG", qtables=source.quantization, subsampling=2)
        patch.flush()
        return subprocess.check_output(
            ["jpegtran", "-optimize", "-drop", "+0+1904", patch.name], input=original
        )


def under_canvas(p):
    # Two fabric dividers and the centre post pierced the sloped front fly.
    # Fit each to the underside at its own depth, including the outer rim.
    tips = (p[:, 2] > 1.74) & (abs(p[:, 0]) < 1.05) & (p[:, 1] > 1.59)
    centre = abs(p[:, 0]) < 0.04
    assert (tips & centre).sum() == 6 and (tips & ~centre).sum() == 2
    p[tips & centre, 1] = 1.541
    p[tips & ~centre, 1] = 1.610


def fit_lod(src, dst):
    raw = bytearray(src.read_bytes())
    doc, data = decode(raw)
    attr = doc["meshes"][0]["primitives"][0]["attributes"]
    ac = doc["accessors"][attr["POSITION"]]
    view = doc["bufferViews"][ac["bufferView"]]
    offset = len(raw) - len(data) + view.get("byteOffset", 0) + ac.get("byteOffset", 0)
    assert ac["componentType"] == 5126 and view.get("byteStride", 12) == 12
    under_canvas(np.ndarray((ac["count"], 3), "<f4", buffer=raw, offset=offset))
    dst.write_bytes(raw)


def balance(name, doc, chunks, data):
    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            attrs = pr["attributes"]
            ci = attrs["COLOR_0"]
            c = get(ci, doc, data)
            uv = get(attrs["TEXCOORD_0"], doc, data)
            p = get(attrs["POSITION"], doc, data)
            if name == "walltent":
                under_canvas(p)
                put(doc, chunks, attrs["POSITION"], p)
            # Exposed sapwood on the log pile was blowing out in direct sun.
            # Vary the absorption by log, keeping both ends of a log consistent.
            if name == "woodshed":
                ends = (uv[:, 1] > 239 / 256) & (uv[:, 0] < 136 / 256)
                assert ends.sum() == 44 * 12
                age = 0.70 + 0.095 * np.sin(143.0 * p[ends, 2])
                c[ends, :3] = np.rint(c[ends, :3] * age[:, None])
                c[~ends, :3] = np.rint(c[~ends, :3] * [0.79, 0.81, 0.85])
            if name in ("tent", "dome", "walltent"):
                dust = np.clip(1 - p[:, 1] / 0.30, 0, 1)
                c[:, :3] = np.rint(c[:, :3] * (0.91 - 0.10 * dust[:, None]))
            put(doc, chunks, ci, c)


def bake(name, src, dst):
    raw = src.read_bytes()
    doc, data = decode(raw)
    (mat,) = doc["materials"]
    assert "normalTexture" not in mat and mat.get("alphaMode", "OPAQUE") == "OPAQUE"
    chunks = [buf(i, doc, data) for i in range(len(doc["bufferViews"]))]
    source = doc["textures"][mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]]["source"]
    image = texture(doc, data, source)
    assert image.width == image.height
    if name == "woodshed":
        view = doc["images"][source]["bufferView"]
        payload = sapwood(image, chunks[view], dst.parent)
        chunks[view] = payload
        image = Image.open(io.BytesIO(payload))
    layer = normal_map(name, image)
    balance(name, doc, chunks, data)
    mat["normalTexture"] = {"index": len(doc["textures"])}
    doc["textures"].append({"source": len(doc["images"])})
    doc["images"].append({"bufferView": len(chunks), "mimeType": "image/jpeg"})
    doc["bufferViews"].append({"buffer": 0})
    chunks.append(layer)
    result = encode(doc, chunks)
    check, b = decode(result)
    assert [buf(i, check, b) for i in range(len(chunks))] == chunks
    dst.write_bytes(result)
    print(name, len(result) - len(raw), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("names", nargs="*")
    args = ap.parse_args()
    if args.source.resolve() == args.output.resolve():
        ap.error("Use a separate output folder")
    args.output.mkdir(parents=True, exist_ok=True)
    for name in args.names or GROUP:
        filename = name + ".hd.glb"
        bake(name, args.source / filename, args.output / filename)
        if name == "walltent":
            for lod in args.source.glob("walltent.hd.lod*.glb"):
                fit_lod(lod, args.output / lod.name)
