"""Read the three embedded GLB binary payloads independently of Blender."""

import hashlib
import json
import struct
import sys
from pathlib import Path
import numpy as np

BASE = Path.home() / "ssd/ironflare/rebuild323"
SPEC = json.loads((BASE / "spec.json").read_text())["008"]


def check(tier, factor):
    raw = (BASE / "mif" / (tier + ".glb")).read_bytes()
    assert struct.unpack_from("<4sII", raw) == (b"glTF", 2, len(raw))
    json_length = struct.unpack_from("<I", raw, 12)[0]
    manifest = json.loads(raw[20 : 20 + json_length])
    binary = memoryview(raw)[28 + json_length :]
    assert len(manifest["meshes"]) == len(manifest["nodes"]) == 1
    assert not set(manifest["nodes"][0]) & {
        "scale",
        "translation",
        "rotation",
        "matrix",
    }

    def view(number):
        record = manifest["bufferViews"][number]
        start = record.get("byteOffset", 0)
        return binary[start : start + record["byteLength"]]

    def load(number):
        record = manifest["accessors"][number]
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[record["componentType"]]
        return np.frombuffer(
            view(record["bufferView"]), dtype=dtype, offset=record.get("byteOffset", 0)
        ).reshape(record["count"], -1)

    textures = {}
    for mat in manifest["materials"]:
        tex_id = mat["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        tex = manifest["textures"][tex_id]
        sampler = manifest["samplers"][tex["sampler"]]
        assert sampler.get("wrapS", 10497) == sampler.get("wrapT", 10497) == 10497
        image = manifest["images"][tex["source"]]
        data = view(image["bufferView"])
        assert image["mimeType"] == "image/jpeg" and data[:2] == b"\xff\xd8"
        textures[mat["name"]] = hashlib.sha256(data).hexdigest()
    vertices = []
    count = 0
    for part in manifest["meshes"][0]["primitives"]:
        assert part.get("mode", 4) == 4
        attributes = part["attributes"]
        pts = load(attributes["POSITION"])
        normals = load(attributes["NORMAL"])
        uv = load(attributes["TEXCOORD_0"])
        assert np.isfinite(pts).all() and np.isfinite(uv).all()
        assert np.allclose(np.linalg.norm(normals, axis=1), 1, atol=1e-5)
        tri = load(part["indices"]).reshape(-1, 3)
        assert tri.max() < len(pts) and len(pts) == len(uv) == len(normals)
        a, b, c = pts[tri.T]
        assert np.linalg.norm(np.cross(b - a, c - a), axis=1).min() > 1.0e-10
        vertices.append(pts[:, [0, 2, 1]] * np.array([1.0, -1.0, 1.0]))
        count += len(tri)
    vertices = np.vstack(vertices)
    assert np.allclose(vertices.min(axis=0), SPEC["lo"], atol=0.002)
    assert np.allclose(vertices.max(axis=0), SPEC["hi"], atol=0.002)
    assert count <= int(SPEC["cap"] * factor)
    print(tier, count, "triangles,", len(textures), "embedded textures")
    return textures


def check_colors():
    """After rendering, compare matching surface patches at the review camera settings."""
    from PIL import Image

    reference = Path("zig-out/environment-review/rebuild323/references/008-cabin.png")
    sheet = Image.open(reference).convert("RGB")
    views = {
        view: Image.open(BASE / "mif" / f"008-high-{view}.png").convert("RGB")
        for view in ("entry", "left", "back", "right")
    }
    assert sheet.size == (1536, 1024) and all(im.size == (800, 640) for im in views.values())
    # Each pair of rectangles samples the same physical feature. The review
    # cameras have a small downward tilt, so a single affine warp would fail.
    patches = [
        ("entry", "roof", (128, 82, 548, 195), (130, 143, 575, 305)),
        ("entry", "ridge", (159, 64, 499, 78), (154, 111, 495, 130)),
        ("entry", "pitch break", (105, 205, 665, 214), (105, 317, 665, 328)),
        ("entry", "porch roof", (98, 219, 640, 241), (100, 333, 640, 360)),
        ("left", "logs", (165, 750, 215, 936), (148, 354, 220, 551)),
        ("back", "logs", (909, 293, 1050, 438), (161, 411, 291, 554)),
        ("left", "end grain", (139, 747, 151, 940), (119, 371, 130, 558)),
        ("entry", "porch logs", (151, 289, 181, 368), (151, 405, 180, 485)),
        ("entry", "porch beam", (290, 302, 301, 429), (300, 426, 311, 545)),
        ("entry", "door", (373, 304, 408, 389), (375, 428, 412, 500)),
        ("entry", "upper glass", (200, 297, 226, 321), (198, 406, 231, 439)),
        ("entry", "lower glass", (200, 328, 225, 354), (198, 448, 231, 482)),
        ("left", "upper glass", (279, 791, 310, 823), (286, 420, 317, 453)),
        ("left", "lower glass", (279, 832, 310, 863), (286, 462, 317, 492)),
        ("left", "shutter", (227, 803, 260, 849), (233, 431, 267, 483)),
        ("left", "foundation", (150, 949, 475, 982), (151, 565, 473, 596)),
        ("right", "chimney", (1209, 607, 1264, 785), (445, 239, 509, 414)),
    ]
    errors = []
    print("Patch                       Sheet RGB      Render RGB")
    for angle, label, a, b in patches:
        source = np.asarray(sheet.crop(a)).reshape(-1, 3)
        model = np.asarray(views[angle].crop(b)).reshape(-1, 3)
        target, actual = source.mean(0), model.mean(0)
        errors.append(np.abs(target - actual))
        print(f"{angle:6} {label:17}", target.round().astype(int), actual.round().astype(int))
        if label == "roof":
            for pixels in (source, model):
                dark = pixels.mean(1).argsort()[:round(len(pixels) / 10)]
                print("    Darkest tenth of snow", pixels[dark].mean(0).round(1))
    print("Mean absolute channel difference", round(np.mean(errors), 2))


if __name__ == "__main__":
    low = check("008", 1.0)
    medium = check("008-medium", 1.5)
    high = check("008-high", 2.0)
    assert low == medium == high
    print("All tiers use the same material names and identical JPEG payloads.")
    if "--color" in sys.argv:
        check_colors()
