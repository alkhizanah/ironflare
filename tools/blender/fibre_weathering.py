"""Weather the opaque surfaces of the public works and quayside kits.

Run on the HD export after prop_relief_fiber_aggregate.py. Supply two
separate prop roots. Needs Pillow, NumPy and jpegtran for partial JPEG writes.
"""

import argparse
import io
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, JpegImagePlugin

from alpine_frontier_relief import buf, decode, encode

KITS = {
    "construction": "bag sandbags cone barrier sand spoil",
    "islands": "rope sack nets hay haystack",
}


def fade(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def stain(rgb, mask, dye):
    rgb *= 1 - mask[..., None] * (1 - np.array(dye))


def weave(name, original, dest):
    # Mask the ink by thread, preserving wear and the original albedo weave.
    im = Image.open(io.BytesIO(original))
    assert im.size == (1024, 1024)
    left, top, right, bottom = {
        "bag": (0, 0, 960, 896),
        "sack": (0, 176, 832, 288),
    }[name]
    rgb = np.asarray(im.crop((left, top, right, bottom)), dtype="f4").copy()
    y, x = np.mgrid[top:bottom, left:right].astype("f4")
    grain = np.random.default_rng(778).random(x.shape)
    if name == "bag":
        # Carry webbing and two existing woven reinforcements on all four faces.
        v = y % 431.5
        straps = (x > 884) & (x < 962) & (y < 895)
        seams = (x < 877) & (y < 862) & ((abs(v - 70) < 6) | (abs(v - 95) < 6))
        stain(rgb, (straps | seams) * (0.74 + 0.23 * grain), [0.34, 0.73, 0.70])
    else:
        # Distorted, broken selvedge stripes below the cinch of the jute sack.
        v = y + 3.2 * np.sin(x * np.pi / 138) + 1.3 * np.sin(x * np.pi / 46)
        d = np.minimum(abs(v - 215) - 8, abs(v - 234) - 2.8)
        wear = 0.65 + 0.25 * grain + 0.09 * np.cos(2 * x)
        stain(rgb, fade(1 - d + grain) * wear * (x < 829), [0.37, 0.50, 0.71])
    # Only replace whole JPEG blocks around the altered cloth.
    with tempfile.NamedTemporaryFile(dir=dest, suffix=".jpg") as patch:
        Image.fromarray(np.rint(rgb).astype("u1")).save(
            patch, "JPEG", qtables=im.quantization, subsampling=JpegImagePlugin.get_sampling(im)
        )
        patch.flush()
        return subprocess.check_output(
            ["jpegtran", "-optimize", "-drop", f"+{left}+{top}", patch.name], input=original
        )


def weather(name, pos, uv, normal):
    x, y, z = pos.T
    rgb = np.ones((len(pos), 3), "f4")
    # Physical coordinates keep the tide marks continuous across UV seams and LODs.
    wash = 0.54 * np.sin(13 * x + 5 * z) + 0.28 * np.sin(27 * z - 18 * x) + 0.18 * np.cos(47 * x + 35 * z)
    if name in ("sand", "spoil"):
        # The hollows dry last. Keep the upper shoulders pale and dry.
        slope = fade((0.95 - normal[:, 1]) * 2.4)
        damp = fade((0.59 + 0.12 * wash - y) / 0.56)
        channel = fade((wash - 0.07) * 1.9) * slope * fade((1.31 - y) / 0.63)
        stain(rgb, damp, [0.83, 0.80, 0.77])
        stain(rgb, channel, [0.89, 0.88, 0.87])
    elif name == "sandbags":
        # Uneven uptake along the bottom course and compression between layers.
        stain(rgb, fade((0.38 + wash * 0.095 - y) / 0.34), [0.70, 0.67, 0.63])
        join = abs((y + 0.15) % 0.30 - 0.15)
        crease = fade((0.057 - join) / 0.052) * fade((1.16 - y) / 0.13)
        stain(rgb, crease * fade(1.2 - abs(normal[:, 1])), [0.83, 0.80, 0.77])
    elif name in ("barrier", "cone"):
        # Tyre rubber on the foot, road splash on the lower shell.
        h = 0.36 if name == "barrier" else 0.15
        stain(rgb, fade(1.25 - y / h + 0.22 * wash), [0.82, 0.76, 0.70])
        if name == "cone":
            stain(rgb, fade((0.090 - y) / 0.025), [0.86, 0.86, 0.88])
    elif name == "rope":
        # Salt-darkened inner bore and the compressed turns in contact with the quay.
        r = np.hypot(x, z)
        stain(rgb, fade((0.17 - y + 0.04 * wash) / 0.16), [0.68, 0.64, 0.60])
        stain(rgb, fade((0.31 - r) / 0.13), [0.77, 0.74, 0.71])
    elif name == "nets":
        # Damp lower folds. The open mesh is separate and remains untouched.
        stain(rgb, fade((0.49 + 0.046 * wash - y) / 0.24), [0.71, 0.79, 0.81])
    elif name in ("hay", "haystack"):
        h = 0.34 if name == "hay" else 0.49
        stain(rgb, fade(1 - y / h + 0.2 * wash), [0.79, 0.74, 0.68])
        if name == "hay":
            stain(rgb, (uv[:, 0] > 0.925).astype("f4"), [0.72, 0.68, 0.65])
    else:
        h = 0.22 if name == "bag" else 0.16
        stain(rgb, fade(1 - y / h + 0.31 * wash), [0.67, 0.59, 0.53])
        if name == "sack":
            stain(rgb, (uv[:, 0] > 0.82).astype("f4"), [0.71, 0.62, 0.53])
    return rgb


def process(path, name, dest):
    raw = path.read_bytes()
    doc, data = decode(raw)
    chunks = [buf(i, doc, data) for i in range(len(doc["bufferViews"]))]
    allowed = set()
    for mesh in doc["meshes"]:
        for pr in mesh["primitives"]:
            mat = pr.get("material", 0)
            if mat == 1:  # Shared mask material even in LODs without images.
                continue
            if "materials" in doc:
                assert doc["materials"][mat].get("alphaMode", "OPAQUE") == "OPAQUE"

            def array(field, dtype, dimensions):
                ac = doc["accessors"][pr["attributes"][field]]
                i = ac["bufferView"]
                stride = np.dtype(dtype).itemsize * dimensions
                assert doc["bufferViews"][i].get("byteStride", stride) == stride
                return np.frombuffer(
                    chunks[i], dtype, ac["count"] * dimensions, ac.get("byteOffset", 0)
                ).reshape(-1, dimensions)

            c = array("COLOR_0", "u1", 4).copy()
            assert (c == 255).all()
            factor = weather(
                name, array("POSITION", "<f4", 3), array("TEXCOORD_0", "<f4", 2), array("NORMAL", "<f4", 3)
            )
            c[:, :3] = np.rint(factor * 255)
            idx = doc["accessors"][pr["attributes"]["COLOR_0"]]["bufferView"]
            assert len(chunks[idx]) == c.nbytes and idx not in allowed
            if np.any(c[:, :3] != 255):
                chunks[idx] = c.tobytes()
                allowed.add(idx)
    if name in ("bag", "sack") and doc.get("images"):
        i = doc["images"][0]["bufferView"]
        chunks[i] = weave(name, chunks[i], dest)
        allowed.add(i)
    if not allowed:
        return None
    if name in ("bag", "sack") and doc.get("images"):
        result = encode(doc, chunks)
    else:
        # Preserve JSON formatting and any padding in the original exporter.
        result = bytearray(raw)
        for i in allowed:
            start = len(raw) - len(data) + doc["bufferViews"][i].get("byteOffset", 0)
            result[start : start + len(chunks[i])] = chunks[i]
    q, payload = decode(result)
    assert all(buf(i, q, payload) == chunk for i, chunk in enumerate(chunks))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.destination.resolve():
        parser.error("Use a separate staging folder")
    for kit, names in KITS.items():
        out = args.destination / kit
        out.mkdir(exist_ok=True, parents=True)
        for name in names.split():
            for p in sorted((args.source / kit).glob(name + ".hd*.glb")):
                result = process(p, name, out)
                if result:
                    (out / p.name).write_bytes(result)
                    print(kit, p.name, len(result) - p.stat().st_size)
