"""Run with the unmodified Japan asset folder and a separate output folder.

Keep the existing strand normal maps and all geometry. Apply the same finishes
to each LOD, even when the furthest rail tiers omit one or both reflectors.
"""

import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from islands_finish import ENAMEL, GLASS, METAL, get, read, split


def conductor_atlas(doc, data):
    # The cable bake includes large alternating bands of bright and dark
    # lighting. Keep a hint of strand colour and let the normals light the lay.
    base = doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]
    image = doc["images"][doc["textures"][base["index"]]["source"]]
    assert image["mimeType"] == "image/jpeg"
    out = bytearray()
    for i, view in enumerate(doc["bufferViews"]):
        start = view.get("byteOffset", 0)
        chunk = data[start : start + view["byteLength"]]
        if i == image["bufferView"]:
            atlas = Image.open(io.BytesIO(chunk)).convert("L")
            # Leave black padding black. Across the actual strands the
            # original 50..160 greys now span about 76..94, neutral zinc.
            grey = np.asarray(atlas, dtype=np.float32)
            zinc = np.minimum(grey * 1.8, 68 + 0.16 * grey)
            rgb = np.rint(zinc[..., None] * [0.94, 0.98, 1.03]).astype(np.uint8)
            buf = io.BytesIO()
            Image.fromarray(rgb).save(buf, "JPEG", quality=92, optimize=True)
            chunk = buf.getvalue()
        view.update(byteOffset=len(out), byteLength=len(chunk))
        out.extend(chunk)
        out.extend(bytes(-len(out) % 4))
    doc["buffers"][0]["byteLength"] = len(out)
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(out), len(meta), b"JSON")
    return header + meta + struct.pack("<I4s", len(out), b"BIN\0") + out


def finish(src, dst):
    doc, data, raw = read(src)
    prim = doc["meshes"][0]["primitives"][0]
    pos, color = (get(doc, data, prim["attributes"][key]) for key in ("POSITION", "COLOR_0"))
    tri = get(doc, data, prim["indices"]).reshape(-1, 3)
    unit = np.iinfo(color.dtype).max // 255
    assert (color[:, 3] == 255 * unit).all(), "Use original tiers as input"
    _, inverse = np.unique(pos.round(5), axis=0, return_inverse=True)
    ids = split(inverse.ravel()[tri])
    rail = src.name.startswith("guardrail.")
    beams = conductors = jackets = studs = 0
    for group in np.unique(ids):
        k = np.unique(tri[ids == group])
        lo = pos[k].min(axis=0)
        hi = pos[k].max(axis=0)
        if rail:
            if hi[0] - lo[0] > 3.8:
                # Preserve galvanising flecks in direct sunlight.
                color[k, :3] = np.rint(color[k, :3] * [0.85, 0.88, 0.91])
                beams += 1
            elif len(k) == 4 and lo[2] > 0.11:
                # Eight close-up fasteners sampled dark atlas padding. The
                # galvanized metal chart already has a matching domed stud.
                uv = get(doc, data, prim["attributes"]["TEXCOORD_0"])
                assert np.max(abs(uv[k] - [0.0995, 0.4085])) < 0.004
                side = (pos[k, :2] - lo[:2]) / (hi[:2] - lo[:2]) - 0.5
                uv[k] = ([90, 594] + side * [19, -19]) / 1024
                color[k, :3] = np.array([217, 224, 232]) * unit
                studs += 1
            elif lo[1] > 0.81 and hi[1] < 0.957:
                # Amber lenses stand proud of the painted metal carrier.
                color[k, 3] = (GLASS if lo[2] > 0.043 else ENAMEL) * unit
        elif hi[1] < 5.1:
            # The lowest and thickest run is a jacketed service line.
            color[k, :3] = np.rint(color[k, :3] * [0.49, 0.51, 0.54])
            jackets += 1
        else:
            assert lo[1] > 5.9
            color[k, 3] = METAL * unit
            conductors += 1
    assert (beams, conductors, jackets) == ((1, 0, 0) if rail else (0, 7, 1))
    assert studs == (8 if src.name == "guardrail.hd.glb" else 0)
    assert not np.ptp(color[tri, 3], axis=1).any()
    if not rail and doc.get("images"):
        raw = conductor_atlas(doc, data)
    assert len(raw) <= src.stat().st_size
    dst.write_bytes(raw)
    print(src.name, len(tri), len(raw) - src.stat().st_size)


if __name__ == "__main__":
    source, output = map(Path, sys.argv[1:])
    if source.resolve() == output.resolve():
        raise ValueError("Use separate input and output directories")
    output.mkdir(parents=True, exist_ok=True)
    for asset in ("guardrail", "longspan", "span"):
        for path in sorted(source.glob(asset + ".hd*.glb")):
            finish(path, output / path.name)
