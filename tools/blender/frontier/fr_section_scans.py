"""Make textured runtime LODs for the Frontier roadside tests from Poly Haven glTFs."""

import argparse
import ctypes
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

tools = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(tools / "foliage"), str(tools / "meshlod")]
from foliage import compact, dilate, merge, write_etc
from gltf import Source, png_bytes, write_glb
import meshlod as mesh


ASSETS = (
    ("cut", "namaqualand_cliff_02", (1.35, 1.45, 1.30), (1100, 395, 115), 512),
    ("buttress", "namaqualand_cliff_01", (1.40, 1.50, 1.30), (850, 270, 86), 512),
    ("bedrock", "rock_face_02", (1.65, 1.60, 1.80), (300, 130, 39), 512),
    ("debris", "sand_rocks_small_01", (1.0, 1.0, 1.0), (120, 55, 28), 256),
)

STUDY_ASSETS = (
    ("strata", "namaqualand_cliff_02", (1.04, 0.96, 1.01), (3040, 880, 230), 1024),
    ("ledge", "rock_face_01", (1.30, 0.98, 0.92), (1320, 410, 98), 1024),
    ("fallen_block", "rock_face_02", (0.96, 0.70, 1.04), (880, 240, 79), 512),
)


def jpeg_bytes(image):
    stream = io.BytesIO()
    image.save(stream, format="JPEG", quality=94, subsampling=0)
    return stream.getvalue()


def pale_sandstone(image):
    rgb = np.asarray(image.convert("RGB"), dtype=np.float32)
    luminance = (rgb @ [0.27, 0.61, 0.12])[..., None]
    value = luminance * 1.065 + 11 * (1 - np.exp(-luminance / 36))
    # Transfer the scanned bedding and mineral variation into warm beige stone.
    pigment = value * [1.095, 1.0, 0.80] + (rgb - luminance) * 0.18
    return Image.fromarray(np.uint8(np.rint(np.clip(pigment, 0, 255))))


def reduce(part, budget):
    positions = np.ascontiguousarray(part["pos"], np.float32)
    original = np.ascontiguousarray(part["idx"].ravel(), np.uint32)
    uv_normals = np.ascontiguousarray(np.column_stack((part["uv"], part["nrm"])), np.float32)
    weights = np.array([0.51, 0.51, 0.10, 0.10, 0.10], np.float32)
    transparent_seams = np.zeros(len(positions), np.uint8)
    out = np.empty_like(original)
    error = ctypes.c_float()
    count = mesh.LIB.meshopt_simplifyWithAttributes(
        mesh.ptr(out, mesh.U32P), mesh.ptr(original, mesh.U32P), len(original),
        mesh.ptr(positions, mesh.F32P), len(positions), 12,
        mesh.ptr(uv_normals, mesh.F32P), 20, mesh.ptr(weights, mesh.F32P), 5,
        transparent_seams.ctypes.data, budget * 3, 10.0, mesh.ERROR_ABSOLUTE | mesh.PERMISSIVE | mesh.PRUNE,
        ctypes.byref(error),
    )
    if count == 0:
        raise ValueError("The scan collapsed during simplification")
    return compact({**part, "idx": out[:count].reshape(-1, 3)}), error.value


def color_map(source, slot, size, uv, gray):
    with source.image(slot) as original:
        image = original.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    if gray:
        rgb = np.asarray(image, np.float32)
        i, j = np.floor((uv % 1) * size).astype(int).T
        centre = np.maximum(np.median(rgb[j, i], axis=0), 15)
        # Balance the weathering and moss within one region while retaining the
        # fine patchiness, cracks and color variation of the actual scan.
        balanced = rgb / centre
        gray = balanced @ np.array([0.27, 0.61, 0.12])
        normalized = (0.69 * gray[:, :, None] + 0.31 * balanced) * np.array([146, 129, 103])
        return Image.fromarray(np.uint8(np.rint(np.clip(normalized, 0, 255))))
    return image


def build(name, slug, scale, budgets, size, sources, output, study=False):
    source = Source(str(sources / slug / f"{slug}.gltf"))
    node = source.doc["nodes"][source.doc["scenes"][0]["nodes"][0]]
    part = merge(source.parts(node["name"]))
    diffuse_slot = part["material"]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    normal_slot = part["material"]["normalTexture"]["index"]
    base = (part["pos"].min(0) + part["pos"].max(0)) * 0.5
    base[1] = 0
    part["pos"] = (part["pos"] - base) * scale
    part["nrm"] /= scale
    part["nrm"] /= np.linalg.norm(part["nrm"], axis=1, keepdims=True).clip(1e-8)
    part["material"] = 0

    diffuse = color_map(source, diffuse_slot, size, part["uv"], not study)
    normal = color_map(source, normal_slot, size, part["uv"], False)
    if study:
        diffuse = pale_sandstone(diffuse)
    material = {"name": "sandstone", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.92}}
    full = {
        **material,
        "pbrMetallicRoughness": {**material["pbrMetallicRoughness"], "baseColorTexture": {"index": 0}},
        "normalTexture": {"index": 1},
    }
    if study:
        images = [jpeg_bytes(diffuse), jpeg_bytes(normal)]
        diffuse, normal = [Image.open(io.BytesIO(data)).convert("RGB") for data in images]
    else:
        images = [png_bytes(diffuse), png_bytes(normal)]
    counts, errors = [], []
    lo, hi = [], []
    for level, budget in enumerate(budgets):
        model, error = reduce(part, budget)
        stem = name if level == 0 else f"{name}.lod{level}"
        write_glb(output / f"{stem}.glb", [model], [full if level == 0 else material], images if level == 0 else [])
        if level:
            errors.append(max(error, errors[-1] if errors else 0.00001))
        counts.append(len(model["idx"]))
        lo.append(model["pos"].min(0))
        hi.append(model["pos"].max(0))
    (output / f"{name}.lods").write_text(" ".join(f"{error:.5f}" for error in errors) + " chain\n")
    bytes_used = write_etc(output / f"{name}.m1.etc", diffuse, False)
    bytes_used += write_etc(output / f"{name}.m1n.etc", normal, False)
    return {"name": name, "source": slug, "triangles": counts, "texture_bytes": bytes_used,
            "min": np.min(lo, axis=0).round(3).tolist(), "max": np.max(hi, axis=0).round(3).tolist()}


def build_succulent(sources, output):
    slug = "cheiridopsis_succulent"
    source = Source(str(sources / slug / f"{slug}.gltf"))
    parts = source.parts(f"{slug}_d_LOD0")
    part = merge([p for p in parts if p["material"].get("alphaMode") != "BLEND"])
    base = (part["pos"].min(0) + part["pos"].max(0)) * 0.5
    base[1] = part["pos"].min(0)[1]
    part["pos"] = (part["pos"] - base) * 1.65
    slot = part["material"]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    part["col"][:, :3] *= [0.94, 0.94, 0.84]
    part["material"] = 0
    photo = color_map(source, slot, 256, part["uv"], False)
    material = {"pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
    full = {"pbrMetallicRoughness": {
        **material["pbrMetallicRoughness"], "baseColorTexture": {"index": 0},
    }}
    image = jpeg_bytes(photo)
    counts, errors = [], []
    for level, budget in enumerate((270, 88, 30)):
        model, error = reduce(part, budget)
        stem = "succulent" if level == 0 else f"succulent.lod{level}"
        write_glb(output / f"{stem}.glb", [model], [full if level == 0 else material],
                  [image] if level == 0 else [])
        if level:
            errors.append(max(error, errors[-1] if errors else 0.00001))
        counts.append(len(model["idx"]))
    (output / "succulent.lods").write_text(" ".join(f"{e:.5f}" for e in errors) + " chain\n")
    texture_bytes = write_etc(output / "succulent.m1.etc", Image.open(io.BytesIO(image)), False)
    return {"name": "succulent", "source": slug, "triangles": counts, "texture_bytes": texture_bytes,
            "min": part["pos"].min(0).round(3).tolist(), "max": part["pos"].max(0).round(3).tolist()}


def build_boulder(sources, output):
    name = "boulder_01"
    path = (sources / name / f"{name}.gltf").resolve()
    part = merge(Source(str(path)).parts(name))
    center = (part["pos"].min(0) + part["pos"].max(0)) * 0.5
    center[1] = 0
    part["pos"] -= center
    part["material"] = 0
    material = {"pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.9}}
    textured = {
        "pbrMetallicRoughness": {**material["pbrMetallicRoughness"], "baseColorTexture": {"index": 0}},
        "normalTexture": {"index": 1},
    }
    counts, errors, bounds = [], [], []
    texture_bytes = 0
    stems = (name, f"{name}.lod1", f"{name}.lod2")
    with tempfile.TemporaryDirectory(prefix="frontier-boulder-") as tmp:
        bake = Path(tmp)
        for stem, budget in zip(stems, (870, 250, 78)):
            model, error = reduce(part, budget)
            write_glb(bake / f"{stem}.glb", [model], [material], [])
            errors.append(error)
        subprocess.run(
            ["blender", "-b", "-t", "6", "--python-exit-code", "1", "-P",
             str(Path(__file__).with_name("bake_boulder.py")), "--", str(path), str(bake)],
            check=True, stdout=sys.stderr,
        )
        for stem in stems:
            source = Source(str(bake / f"{stem}.gltf"))
            node = source.doc["nodes"][source.doc["scenes"][0]["nodes"][0]]
            model = merge(source.parts(node["name"]))
            pbr = model["material"]["pbrMetallicRoughness"]
            slots = (pbr["baseColorTexture"]["index"], model["material"]["normalTexture"]["index"])
            images = [jpeg_bytes(pale_sandstone(source.image(slots[0]))), jpeg_bytes(source.image(slots[1]).convert("RGB"))]
            model["material"] = 0
            write_glb(output / f"{stem}.glb", [model], [textured], images)
            for image, suffix in zip(images, ("", "n")):
                texture_bytes += write_etc(output / f"{stem}.m1{suffix}.etc", Image.open(io.BytesIO(image)), False)
            counts.append(len(model["idx"]))
            bounds.append(model["pos"])
    (output / f"{name}.lods").write_text(f"{errors[1]:.5f} {max(errors[1], errors[2]):.5f} chain\n")
    positions = np.concatenate(bounds)
    return {"name": name, "source": name, "triangles": counts, "texture_bytes": texture_bytes,
            "min": positions.min(0).round(3).tolist(), "max": positions.max(0).round(3).tolist()}


def build_othonna(sources, output):
    from scan import reduce as reduce_foliage

    slug = "othonna_cerarioides"
    folder = sources / slug
    source = Source(str(folder / f"{slug}.gltf"))
    parts = source.parts(f"{slug}_b")
    pos = np.concatenate([part["pos"] for part in parts])
    low, high = pos.min(0), pos.max(0)
    base = (low + high) * 0.5
    base[1] = low[1] + 0.035
    for part in parts:
        part["pos"] = (part["pos"] - base) * 0.84
        part["material"] = 0
        part["col"][:, :3] *= [0.83, 0.88, 0.72]
    with Image.open(folder / "textures" / f"{slug}_diff_1k.jpg") as color, Image.open(folder / "alpha.png") as alpha:
        photo = color.convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
        photo.putalpha(alpha.convert("L").resize(photo.size, Image.Resampling.LANCZOS))
        photo = dilate(photo)
    pbr = {"metallicFactor": 0, "roughnessFactor": 1}
    material = {"name": "othonna", "alphaMode": "MASK", "alphaCutoff": 0.45, "doubleSided": True, "pbrMetallicRoughness": pbr}
    full = {**material, "pbrMetallicRoughness": {**pbr, "baseColorTexture": {"index": 0}}}
    bounds, levels = [], []
    for level, budget in enumerate((780, 215, 76)):
        ratio = budget / sum(len(part["idx"]) for part in parts)
        model = merge([reduce_foliage(part, ratio, 0.095) for part in parts])
        stem = "dense_othonna" if level == 0 else f"dense_othonna.lod{level}"
        write_glb(output / f"{stem}.glb", [model], [full if level == 0 else material], [png_bytes(photo)] if level == 0 else [])
        levels.append(len(model["idx"]))
        bounds.append(model["pos"])
    (output / "dense_othonna.lods").write_text("foliage 0.061 0.16 chain\n")
    texture = write_etc(output / "dense_othonna.m1.etc", photo, True)
    pos = np.concatenate(bounds)
    return {"name": "dense_othonna", "source": slug, "triangles": levels, "texture_bytes": texture,
            "min": pos.min(0).round(3).tolist(), "max": pos.max(0).round(3).tolist()}


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("sources", type=Path)
    args.add_argument("output", type=Path)
    args.add_argument("--study", action="store_true")
    args.add_argument("--boulder", action="store_true")
    opts = args.parse_args()
    opts.output.mkdir(parents=True, exist_ok=True)
    if opts.boulder:
        print(json.dumps(build_boulder(opts.sources, opts.output)), flush=True)
        sys.exit()
    for asset in STUDY_ASSETS if opts.study else ASSETS:
        print(json.dumps(build(*asset, opts.sources, opts.output, study=opts.study)), flush=True)
    plant = build_succulent if opts.study else build_othonna
    print(json.dumps(plant(opts.sources, opts.output)), flush=True)
