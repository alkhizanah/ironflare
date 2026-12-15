"""Cook Frontier's CC0 Poly Haven glTF scans into the game's prop format.

Pass a directory with one unpacked 1K glTF package per source slug, and an
output directory. Use the same MESHOPT_LIB as tools/meshlod/meshlod.py.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
import fr_strata

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "meshlod"))
import meshlod as mesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "foliage"))
from gltf import write_glb as write_textured_glb


# The cliff scans retain their photographed front on local +Z.
ASSETS = (
    ("escarpment", "namaqualand_cliff_02", (1.55, 1.8, 1.5), (2300, 630, 180)),
    ("broken_cliff", "namaqualand_cliff_01", (1.5, 1.65, 1.55), (1900, 520, 150)),
    ("shelf", "rock_face_01", (2.05, 1.15, 1.4), (1250, 360, 105)),
    ("fracture", "rock_face_02", (1.85, 1.8, 1.75), (1150, 360, 100)),
    ("slab", "namaqualand_boulder_02", (1, 1, 1), (480, 150, 45)),
    ("blocks", "namaqualand_boulder_04", (1, 1, 1), (540, 160, 50)),
    ("shard", "namaqualand_boulder_05", (1, 1, 1), (240, 80, 30)),
    ("talus", "sand_rocks_small_01", (1, 1, 1), (420, 145, 55)),
    ("mesa", "namaqualand_cliff_02", (2.2, 2.5, 2.1), (1600, 410, 110)),
    ("spire", "namaqualand_boulder_04", (1.95, 5.4, 2.05), (860, 260, 90)),
    ("scrub", "didelta_spinosa", (0.63, 0.62, 0.63), (670, 195, 66)),
    ("dry_grass", "grass_bermuda_01", (2.4, 3.0, 2.4), (220, 90, 35)),
    ("quiver_tree", "quiver_tree_01", (1.15, 1.14, 1.15), (1450, 430)),
)

MATERIAL = {"name": "sandstone", "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
PLANTS = {
    "scrub": "didelta_spinosa_small_LOD0",
    "dry_grass": "grass_bermuda_01_seedling_d",
    "quiver_tree": "quiver_tree_01",
}


def source_mesh(path, node_name):
    doc = json.loads(path.read_bytes())
    blob = (path.parent / doc["buffers"][0]["uri"]).read_bytes()
    textures = {}
    if node_name:
        scene = doc["scenes"][doc.get("scene", 0)]
        scene["nodes"] = [i for i in scene["nodes"] if doc["nodes"][i]["name"] == node_name]

    def sample(doc, blob, primitive, material):
        index = material["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        uri = doc["images"][doc["textures"][index]["source"]]["uri"]
        if uri not in textures:
            with Image.open(path.parent / uri) as image:
                textures[uri] = np.asarray(image.convert("RGB"), dtype=np.float32) / 255

        pixels = textures[uri]
        h, w = pixels.shape[:2]
        uv = mesh.accessor(doc, blob, primitive["attributes"]["TEXCOORD_0"])
        x, y = (uv * [w, h] - 0.5).T
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = (x - i)[:, None], (y - j)[:, None]
        a = pixels[j % h, i % w] * (1 - u) + pixels[j % h, (i + 1) % w] * u
        b = pixels[(j + 1) % h, i % w] * (1 - u) + pixels[(j + 1) % h, (i + 1) % w] * u
        return np.column_stack((a * (1 - v) + b * v, np.ones(len(uv))))

    return mesh.gather(doc, blob, texel=sample)


def sandstone_colors(color, height, root):
    # Preserve the scanned fracture and grain detail but remove moss greens.
    luminance = color[:, :3] @ np.array([0.24, 0.68, 0.08])
    mid = np.median(luminance)
    variation = np.clip((luminance - mid) * 0.75, -0.25, 0.23)
    bed = 0.028 * np.sin(height * 4.2 + root * 0.15)
    palette = np.array([0.570, 0.516, 0.417])
    weathering = np.clip(variation * -2, 0.0, 0.35)[:, None] * [0.011, -0.015, -0.028]
    color[:, :3] = np.clip(palette + (variation + bed)[:, None] * [1, 0.98, 0.92] + weathering, 0, 1)

def mesa_form(pos, normal, color, broad):
    # Reproject the photographed face around a closed landform. Resistant
    # beds step outward, softer seams recede, and drainage cuts interrupt
    # the tiers at different depths around the perimeter.
    front = normal[:, 2] > 0.35
    p, c = pos[front], color[front]
    u = np.clip((p[:, 0] - p[:, 0].min()) / np.ptp(p[:, 0]), 0, 1)
    v = np.clip(p[:, 1] / p[:, 1].max(), 0, 1)
    nx, ny = 50, 28
    bins = np.column_stack((u * (nx - 1), v * (ny - 1))).astype(int)
    samples = np.zeros((ny, nx, 5))
    np.add.at(samples, (bins[:, 1], bins[:, 0]), np.column_stack((p[:, 2], c[:, :3], np.ones(len(p)))))
    rows = samples.sum(axis=1)
    valid = samples[..., 4] > 0
    samples[valid, :4] /= samples[valid, 4:5]
    row_mean = rows[:, 0] / np.maximum(rows[:, 4], 1)
    iy, ix = np.nonzero(valid)
    for j, i in zip(*np.nonzero(~valid)):
        k = np.argmin((iy - j) ** 2 * 2 + (ix - i) ** 2)
        samples[j, i, :4] = samples[iy[k], ix[k], :4]
        if rows[j, 4] == 0:
            row_mean[j] = row_mean[iy[k]]
    samples[..., 0] -= row_mean[:, None]

    # Heights and radii describe a talus apron, two cliffs and their shelves.
    profile = np.array([
        (-0.10, 1.00), (0.00, 1.00), (0.07, 0.95), (0.15, 0.87), (0.24, 0.79),
        (0.28, 0.77), (0.30, 0.80), (0.37, 0.79), (0.39, 0.78), (0.40, 0.72),
        (0.45, 0.70), (0.52, 0.71), (0.54, 0.70), (0.56, 0.62), (0.60, 0.59),
        (0.64, 0.57), (0.67, 0.58), (0.72, 0.57), (0.74, 0.54), (0.77, 0.55),
        (0.86, 0.54), (0.89, 0.52), (0.91, 0.53), (0.96, 0.52), (1.00, 0.48),
        (1.03, 0.31), (1.02, 0.13),
    ])
    count = 52
    angle = np.arange(count) * (2 * np.pi / count)
    x, z = np.sin(angle), np.cos(angle)
    x, z = np.sign(x) * np.abs(x) ** 0.71, np.sign(z) * np.abs(z) ** 0.81
    outline = 1 + 0.10 * np.sin(3 * angle + 0.3) + 0.07 * np.cos(7 * angle - 0.5)
    gulches = np.maximum(0, np.cos(6 * angle + (0.4 if broad else 1.6)) - 0.53) ** 2
    width, height, depth = (29, 22, 15.5) if broad else (17, 13.5, 7.0)
    ring, colors = [], []
    for j, (y, r) in enumerate(profile):
        scan_v = min(ny - 1, max(0, round(y * (ny - 1))))
        scan_x = (np.floor((np.sin(angle * 1.5) * 0.5 + 0.5) * (nx - 1))).astype(int)
        terrain = samples[scan_v, scan_x]
        relief = terrain[:, 0].clip(-2.6, 2.6) * min(1, max(0, (y - 0.06) * 4))
        gully = gulches * (0.74 + 0.26 * np.sin(j * 0.65 + angle))
        erosion = 0.018 * np.sin(16 * angle + 0.31 * j) + 0.021 * np.sin(9 * angle + j * 0.18)
        radius = (r * outline - gully * max(0, min(y, 1 - y) * 1.6)) + relief * 0.024 + erosion
        bed_y = y * height + (np.sin(angle * 2) * 0.62 + np.sin(angle * 5 + 1) * 0.38) * max(0.1, y)
        ring.append(np.column_stack((radius * width * x + 2.2 * y, bed_y, radius * depth * z + y * 0.85)))
        shade = (0.98 if j in (5, 10, 16, 18, 22, 23) else 1.04)
        shade *= 0.99 + 0.043 * np.sin(0.4 * j + 2) + 0.048 * np.sin(8 * angle + j * 0.27)
        colors.append(np.column_stack((terrain[:, 1:4] * shade[:, None], np.ones(count))))

    positions = np.vstack(ring + [np.array([[2.2, height * 1.02, 0.85]])]).astype(np.float32)
    rgba = np.vstack(colors + [np.mean(colors[-1], axis=0)]).astype(np.float32)
    faces = []
    for row in range(len(profile) - 1):
        for i in range(count):
            a, b = row * count + i, row * count + (i + 1) % count
            faces.extend(((a, b, a + count), (b, b + count, a + count)))
    top = (len(profile) - 1) * count
    faces.extend((top + i, top + (i + 1) % count, len(positions) - 1) for i in range(count))
    triangles = np.asarray(faces, np.uint32)
    vectors = np.cross(positions[triangles[:, 1]] - positions[triangles[:, 0]],
                       positions[triangles[:, 2]] - positions[triangles[:, 0]])
    normals = np.zeros_like(positions)
    for i in range(3):
        np.add.at(normals, triangles[:, i], vectors)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-7)
    return positions, normals, rgba, triangles.ravel()


def cliff_finish(pos, colors, name):
    x, y, z = pos.T

    # The scan gives fine relief. Tint the softer beds and leave a lighter
    # resistant cap, with the same local heights across projection seams.
    bed = y + fr_strata.dip(x, z)
    ledge = np.sin(bed * 0.83) + 0.48 * np.sin(bed * 1.91 + 0.6)
    height = np.clip(y / (22 if name == "mesa" else 13.5), 0, 1)
    gain = 0.91 + height * 0.14 + ledge * 0.085
    colors[:, :3] *= gain[:, None]
    return colors


def write_rock(path, positions, normals, colors, indices, name):
    # Split UV seams once offline. Rock modules share the same sandstone
    # material at runtime and retain their baked scan colors.
    tri = indices.reshape(-1, 3)
    p = positions[tri]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    dominant = np.argmax(np.abs(n), axis=1)
    pairs = np.column_stack((indices, np.repeat(dominant, 3)))
    keys, mapped = np.unique(pairs, axis=0, return_inverse=True)
    source, axis = keys.T
    p = positions[source]
    u = np.where(axis == 0, p[:, 2], p[:, 0])
    v = np.where(axis == 1, p[:, 2], -p[:, 1])
    projection = np.column_stack((u, v))
    uv = fr_strata.race_uv(name, p, projection) if name in fr_strata.ROCK_TILES else projection * 0.40
    rgba = colors[source]
    if name in ("mesa", "escarpment"):
        rgba = cliff_finish(p, rgba, name)
    primitive = dict(pos=p, nrm=normals[source], col=rgba, uv=uv, idx=mapped.reshape(-1, 3), material=0)
    write_textured_glb(path, [primitive], [MATERIAL], [])


def cook(name, slug, stretch, budgets, sources, output):
    pos, normal, color, indices = source_mesh(sources / slug / f"{slug}.gltf", PLANTS.get(name))
    source_triangles = len(indices) // 3
    low, high = pos.min(0), pos.max(0)
    pos -= [(low[0] + high[0]) * 0.5, 0, (low[2] + high[2]) * 0.5]
    pos *= stretch
    normal /= stretch
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-7)
    if name == "quiver_tree":
        color[:, :3] *= [1.0, 0.94, 0.82]
    elif name in PLANTS:
        tone = np.array([0.67, 0.58, 0.36] if name == "dry_grass" else [0.47, 0.47, 0.29])
        color[:, :3] = color[:, :3] * 0.48 + tone * 0.52
    else:
        sandstone_colors(color, pos[:, 1], pos[:, 0])
    if name in ("mesa", "escarpment"):
        pos, normal, color, indices = mesa_form(pos, normal, color, name == "mesa")

    # The RGB bake is continuous across the source scan's UV islands.
    welded, source = mesh.weld(pos, color, indices)
    positions = np.ascontiguousarray(pos[source])
    colors = np.ascontiguousarray(color[source])
    lock = mesh.protect_flags(positions, colors)
    levels, errors, mins, maxes = [], [], [], []
    for level, budget in enumerate(budgets):
        triangles, error = mesh.simplify(positions, colors, welded, budget * 3, 100, lock, prune=name != "quiver_tree")
        rendered = mesh.build_render(positions, normal, colors, triangles, False, source)
        stem = name if level == 0 else f"{name}.lod{level}"
        path = output / f"{stem}.glb"
        if name in PLANTS:
            mesh.write_glb(path, *rendered, MATERIAL)
        else:
            write_rock(path, *rendered, name)
        levels.append(len(triangles) // 3)
        mins.append(rendered[0].min(0))
        maxes.append(rendered[0].max(0))
        if level:
            # Use the error against the source as a conservative runtime bound.
            errors.append(max(error, errors[-1] if errors else 0.00001))

    tokens = [f"{e:.5f}" for e in errors]
    if name in ("mesa", "escarpment", "broken_cliff", "spire"):
        tokens.append("chain")
    (output / f"{name}.lods").write_text(" ".join(tokens) + "\n")
    return {
        "name": name,
        "source": slug,
        "source_triangles": source_triangles,
        "triangles": levels,
        "min": np.min(mins, axis=0).round(3).tolist(),
        "max": np.max(maxes, axis=0).round(3).tolist(),
        "lod_error_m": errors,
        "texture_bytes": 0,
        "disk_bytes": sum(f.stat().st_size for f in output.glob(f"{name}.*")),
    }


def bake_asphalt(source, output):
    # One mipmapped R8 slice for the Frontier road shader. Keep the dark fine
    # chipseal and reserve the photographed cracks for the strongest creases.
    size = 256
    with Image.open(source / "asphalt_track-diff.jpg") as image:
        asphalt = np.asarray(image.convert("L").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32)
    with Image.open(source / "road_damaged_clean-ao.jpg") as image:
        ao = np.asarray(image.convert("L").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32)
    scan = 123 + (asphalt - asphalt.mean()) * 1.15
    cracks = np.clip((226 - ao) * 0.24, 0, 27)
    output.write_bytes(np.rint(np.clip(scan - cracks, 0, 255)).astype(np.uint8).tobytes())
    study = 128 + (asphalt - np.median(asphalt)) * 6.1 - np.clip((224 - ao) * 1.05, 0, 48)
    output.with_name("frontier_chipseal.r8").write_bytes(np.rint(np.clip(study, 27, 229)).astype(np.uint8).tobytes())


def bake_othonna(sources, output):
    from foliage import dilate, merge, write_etc
    from gltf import Source, png_bytes, write_glb
    from scan import reduce

    name, slug = "othonna", "othonna_cerarioides"
    folder = sources / slug
    source = Source(str(folder / f"{slug}.gltf"))
    parts = source.parts(f"{slug}_d")
    plant = merge(parts)
    low, high = plant["pos"].min(0), plant["pos"].max(0)
    base = (low + high) * 0.5
    base[1] = low[1] + 0.03
    for part in parts:
        part["pos"] = part["pos"] - base
        part["material"] = 0
        part["col"][:, :3] *= [0.94, 0.90, 0.78]
    with Image.open(folder / "textures" / f"{slug}_diff_1k.jpg") as color, Image.open(folder / "alpha.png") as alpha:
        image = color.convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
        image.putalpha(alpha.convert("L").resize(image.size, Image.Resampling.LANCZOS))
        image = dilate(image)

    material = {
        "name": "othonna",
        "alphaMode": "MASK",
        "alphaCutoff": 0.45,
        "doubleSided": True,
        "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1},
    }
    full = {**material, "pbrMetallicRoughness": {**material["pbrMetallicRoughness"], "baseColorTexture": {"index": 0}}}
    levels, mins, maxes = [], [], []
    for level, ratio in enumerate((0.095, 0.041, 0.018)):
        meshes = [reduce(part, ratio, 0.065) for part in parts]
        combined = merge(meshes)
        stem = name if level == 0 else f"{name}.lod{level}"
        write_glb(output / f"{stem}.glb", [combined], [full] if level == 0 else [material],
                  [png_bytes(image)] if level == 0 else [])
        levels.append(len(combined["idx"]))
        mins.append(combined["pos"].min(0))
        maxes.append(combined["pos"].max(0))
    (output / f"{name}.lods").write_text("foliage 0.055 0.13\n")
    compressed = write_etc(output / f"{name}.m1.etc", image, True)
    return {
        "name": name, "source": slug, "source_triangles": len(plant["idx"]),
        "triangles": levels, "min": np.min(mins, axis=0).round(3).tolist(),
        "max": np.max(maxes, axis=0).round(3).tolist(),
        "texture_bytes": compressed, "disk_bytes": sum(f.stat().st_size for f in output.glob(f"{name}.*")),
    }


def bake_rock_texture(source, output):
    from foliage import write_etc

    with Image.open(source) as image:
        rock = np.asarray(image.convert("L").resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32)
    luminance = np.clip(220 + (rock - np.median(rock)) * 1.05, 116, 255)
    tile = Image.fromarray(np.rint(luminance).astype(np.uint8)).convert("RGB")
    tile.save(output.with_suffix(".jpg"), quality=87)
    with Image.open(output.with_suffix(".jpg")) as jpeg:
        write_etc(output.with_suffix(".etc"), jpeg, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--asphalt", type=Path)
    parser.add_argument("--rock-texture", nargs=2, type=Path, metavar=("SOURCE", "OUTPUT"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for asset in ASSETS:
        print(json.dumps(cook(*asset, args.sources, args.output)), flush=True)
    print(json.dumps(bake_othonna(args.sources, args.output)), flush=True)
    if args.asphalt:
        bake_asphalt(args.sources, args.asphalt)
    if args.rock_texture:
        bake_rock_texture(*args.rock_texture)
