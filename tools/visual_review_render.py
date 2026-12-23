#!/usr/bin/env python3
"""Render offline, camera-matched Blender sheets from a prop-review.json inventory."""

import argparse
import base64
from collections import defaultdict
from fnmatch import fnmatchcase
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent.parent
ASSETS = "src/client/assets"
RENDER_VIEWS = {"close": (0.7, -1, 0.45), "grounding": (0.15, -1, 0.085), "above": (0.2, -0.38, 1)}
SNAPSHOTS = ("baseline", "candidate")
VARIANT_ORDER = {"base": 0, "lod": 100, "impostor": 101, "distant": 102, "grove": 103}


def source(path, revision=None):
    if revision is None:
        file = ROOT / path
        return file.read_bytes() if file.is_file() else None
    result = subprocess.run(
        ["git", "show", f"{revision}:{path}"], cwd=ROOT, capture_output=True, check=False,
    )
    return result.stdout if result.returncode == 0 else None


def prop_metadata(revision):
    renderer = source("src/client/propart.zig", revision).decode()
    harbour = renderer.split("fn harbourKit", 1)[1].split("fn namedModel", 1)[0]
    harbour_names = set(re.findall(r'"([^"]+\.glb)"', harbour))
    props = (source("src/shared/maps/frontier_sandstone.zig", revision) or b"").decode()
    rocks = set(re.findall(r'\.file = "([^"]+\.glb)"[^\n]*?\.group = \.rock\b', props))
    # Older releases assigned only cargo containers to this atlas. Match
    # each snapshot's own renderer when previewing the extra site props.
    site = re.search(r'kit, "construction"\).*?return \.cargo_steel;', renderer, re.S)
    site_names = set(re.findall(r'"([^"]+\.glb)"', site[0])) if site else set()
    return harbour_names, rocks, site_names


def atlas_for(path, family, leafy, metadata):
    harbour_names, rocks, site_names = metadata
    kit, name = family.split("/", 1)
    if kit == "frontier_bend" and name == "bend_brush.glb":
        return "frontier_bend_brush.png"
    if leafy:
        return None
    if kit == "frontier_ph" and (path in rocks or family in rocks):
        return "frontier_rock.jpg"
    if kit == "frontier_bend" and (path in rocks or family in rocks):
        return "frontier_rock.jpg"
    if kit == "frontier_sections" and name.startswith(("cut.", "buttress.")):
        return "frontier_rock.jpg"
    if kit == "forest" and not path.endswith((".impostor.glb", ".distant.glb")) and name not in {
        "pine.glb", "pine_hp.glb", "pines.glb", "oak.glb", "maple.glb", "birch.glb",
        "young.glb", "tent.glb", "walltent.glb", "flower.glb",
    }:
        return "forest_camp.jpg"
    if kit == "islands" and (name in harbour_names or name.startswith(("cube", "dome"))):
        return "islands_harbour.jpg"
    if kit == "japan" and name in {"board.glb", "noren.glb", "kanji.glb", "vending.glb"}:
        return "japan_shopfront.jpg"
    if kit == "construction" and (name.startswith("box_") or name in site_names):
        return "cargo_steel.jpg"
    if kit in {"frontier", "alpine"}:
        return f"{kit}.jpg"
    return None


def safe_prop(path):
    parts = PurePosixPath(path)
    if parts.is_absolute() or len(parts.parts) < 2 or ".." in parts.parts or parts.suffix != ".glb":
        raise ValueError(f"invalid prop path in inventory: {path}")
    return parts.as_posix()


def select_families(rows, patterns, maps, changed):
    families = defaultdict(list)
    selected = set()
    for row in rows:
        path, family = safe_prop(row["path"]), safe_prop(row["family"])
        families[family].append(row)
        if ((not maps or set(row["maps"]).intersection(maps))
                and (not changed or row["family_source_changed"])
                and (not patterns or any(fnmatchcase(path, p) or fnmatchcase(family, p) for p in patterns))):
            selected.add(family)
    for family in sorted(selected):
        yield family, sorted(families[family], key=lambda row: (
            VARIANT_ORDER.get(row["variant"], int(row["variant"][3:]) if row["variant"][3:].isdigit() else 200),
            row["path"],
        ))


def glb_chunks(path):
    data = Path(path).read_bytes()
    json_size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + json_size]), data[20 + json_size:]


def write_preview_glb(model, doc, chunks):
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    target = Path(model).with_suffix(".preview.glb")
    target.write_bytes(
        struct.pack("<4sIII4s", b"glTF", 2, 20 + len(header) + len(chunks), len(header), b"JSON")
        + header + chunks
    )
    return str(target)


def suppress_opposite_faces(model):
    doc, chunks = glb_chunks(model)
    buffers = doc.get("buffers", [])
    if len(buffers) != 1 or "uri" in buffers[0] or len(chunks) < 8:
        return model, 0
    size, kind = struct.unpack_from("<I4s", chunks)
    if kind != b"BIN\0" or len(chunks) != size + 8:
        return model, 0
    blob = bytearray(chunks[8:])
    accessors, views = doc.get("accessors", []), doc.get("bufferViews", [])
    components = {5121: "B", 5123: "H", 5125: "I"}
    removed, replacements = 0, {}
    for mesh in doc.get("meshes", []):
        for primitive in mesh["primitives"]:
            index = primitive.get("indices")
            if index is None or primitive.get("mode", 4) != 4:
                continue
            if index in replacements:
                replacement, count = replacements[index]
                primitive["indices"] = replacement
                removed += count
                continue
            original = accessors[index]
            component = components.get(original["componentType"])
            if component is None or original.get("type") != "SCALAR" or "sparse" in original:
                continue
            view = views[original["bufferView"]]
            triangle = struct.Struct("<" + component * 3)
            if view["buffer"] != 0 or view.get("byteStride", triangle.size // 3) != triangle.size // 3:
                continue
            start = view.get("byteOffset", 0) + original.get("byteOffset", 0)
            size = original["count"] * triangle.size // 3
            if original["count"] % 3 or start + size > len(blob):
                continue
            retained = bytearray()
            facing = set()
            for a, b, c in triangle.iter_unpack(blob[start:start + size]):
                front = min((a, b, c), (b, c, a), (c, a, b))
                back = min((a, c, b), (b, a, c), (c, b, a))
                if front == back or back not in facing:
                    facing.add(front)
                    retained.extend(triangle.pack(a, b, c))
            count = (size - len(retained)) // triangle.size
            if not count:
                continue
            blob.extend(bytes(-len(blob) % 4))
            accessor = {**original, "bufferView": len(views), "byteOffset": 0,
                        "count": len(retained) * 3 // triangle.size}
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(retained), "target": 34963})
            blob.extend(retained)
            replacement = len(accessors)
            accessors.append(accessor)
            primitive["indices"] = replacement
            replacements[index] = replacement, count
            removed += count
    if not removed:
        return model, 0
    blob.extend(bytes(-len(blob) % 4))
    buffers[0]["byteLength"] = len(blob)
    return write_preview_glb(model, doc, struct.pack("<I4s", len(blob), b"BIN\0") + blob), removed


def preview_borrowed_textures(model, owner, foliage):
    doc, chunks = glb_chunks(model)
    reference, source_chunks = glb_chunks(owner)
    materials, source_materials = doc.get("materials", []), reference.get("materials", [])
    if len(materials) != len(source_materials):
        return None
    textures = doc.setdefault("textures", [])
    images = doc.setdefault("images", [])
    texture_indices = {}

    def texture_info(info):
        index = info["index"]
        if index not in texture_indices:
            texture = dict(reference["textures"][index])
            if "source" not in texture or "extensions" in texture:
                return None
            image = dict(reference["images"][texture["source"]])
            if "bufferView" in image:
                view = reference["bufferViews"][image.pop("bufferView")]
                if view["buffer"] != 0:
                    return None
                start = 8 + view.get("byteOffset", 0)
                encoded = base64.b64encode(source_chunks[start:start + view["byteLength"]]).decode()
                image["uri"] = f"data:{image['mimeType']};base64,{encoded}"
            if not image.get("uri", "").startswith("data:"):
                return None
            if "sampler" in texture:
                samplers = doc.setdefault("samplers", [])
                samplers.append(reference["samplers"][texture["sampler"]])
                texture["sampler"] = len(samplers) - 1
            texture["source"] = len(images)
            images.append(image)
            texture_indices[index] = len(textures)
            textures.append(texture)
        return {**info, "index": texture_indices[index]}

    for mat, source_mat in zip(materials, source_materials):
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        albedo = source_mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if "baseColorTexture" in pbr or albedo is None:
            continue
        inherited = texture_info(albedo)
        if inherited is None:
            continue
        pbr["baseColorTexture"] = inherited
        if foliage or source_mat.get("alphaMode") == "MASK":
            mat.setdefault("alphaMode", "MASK")
            mat.setdefault("alphaCutoff", 0.45)
        if "normalTexture" in source_mat and (normal := texture_info(source_mat["normalTexture"])):
            mat["normalTexture"] = normal
    if not texture_indices:
        return None
    return write_preview_glb(model, doc, chunks)


def stage_jobs(report, selected, scratch, output, views, lods):
    jobs = []
    revision = report["baseline_revision"]
    metadata = {snapshot: prop_metadata(revision if snapshot == "baseline" else None) for snapshot in SNAPSHOTS}
    source_cache, checksums = {}, {}

    def stage(path, snapshot):
        target = scratch / snapshot / path
        if (snapshot, path) not in source_cache:
            data = source(path, revision if snapshot == "baseline" else None)
            if data is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                checksums[str(target)] = hashlib.sha256(data).hexdigest()
            source_cache[snapshot, path] = str(target) if data is not None else None
        return source_cache[snapshot, path]

    for family, rows in selected:
        models = []
        owners = {row["variant"]: row for row in rows}
        for index, row in enumerate(rows if lods else rows[:1]):
            info = {"path": row["path"], "variant": row["variant"], "snapshots": {}}
            for snapshot in SNAPSHOTS:
                path = row["path"]
                model = stage(f"{ASSETS}/props/{path}", snapshot)
                settings = stage(f"{ASSETS}/props/{family.removesuffix('.glb')}.lods", snapshot)
                leafy = bool(settings and "foliage" in Path(settings).read_text().split())
                atlas = atlas_for(path, family, leafy, metadata[snapshot])
                atlas_file = stage(f"{ASSETS}/textures/{atlas}", snapshot) if atlas and model else None
                owner = owners.get("impostor" if row["variant"] == "distant" else "base", {})
                might_borrow = row["variant"] == "distant" or row["variant"][3:].isdigit()
                record = {
                    "glb": model, "atlas": atlas, "atlas_file": atlas_file,
                    "glb_sha256": checksums.get(model), "atlas_sha256": checksums.get(atlas_file),
                    "views": list(dict.fromkeys((*views, "close"))) if index == 0 and lods else (
                        views if index == 0 else ["close"]
                    ),
                }
                info["snapshots"][snapshot] = record
                if model and not atlas and might_borrow and owner:
                    owner_model = stage(f"{ASSETS}/props/{owner['path']}", snapshot)
                    if owner_model:
                        try:
                            borrowed = preview_borrowed_textures(model, owner_model, leafy or row["variant"] == "distant")
                        except (ValueError, IndexError, KeyError, struct.error):
                            borrowed = None
                        if borrowed:
                            record.update(glb=borrowed, embedded_textures_borrowed_from=owner["path"])
                        elif ((owner.get(snapshot) or {}).get("embedded_textures")
                              and not (row.get(snapshot) or {}).get("embedded_textures")):
                            record["warning"] = "No embedded texture match"
                if model:
                    try:
                        filtered, removed = suppress_opposite_faces(record["glb"])
                    except (ValueError, IndexError, KeyError, struct.error):
                        filtered, removed = record["glb"], 0
                    record.update(glb=filtered, preview_opposite_faces_removed=removed)
            models.append(info)
        jobs.append({"family": family, "folder": str(output / family.removesuffix(".glb")), "models": models})
    return jobs


def make_sheets(jobs, tile, views, lods):
    from PIL import Image, ImageDraw

    def make_sheet(folder, name, entries):
        top, label = 28, 25
        image = Image.new("RGB", (tile * 2, top + (tile + label) * len(entries)), "#17212a")
        draw = ImageDraw.Draw(image)

        def fit(text):
            if draw.textlength(text) <= tile - 16:
                return text
            while text and draw.textlength(text + "…") > tile - 16:
                text = text[:-1]
            return text + "…"

        for col, snapshot in enumerate(SNAPSHOTS):
            draw.text((col * tile + 9, 8), snapshot.title(), fill="#ffffff")
        for row_number, (model, view, title) in enumerate(entries):
            y = top + row_number * (tile + label)
            for col, snapshot in enumerate(SNAPSHOTS):
                x = col * tile
                record = model["snapshots"][snapshot]
                rendered = record.get("renders", {}).get(view)
                shade = "#ffffff" if record["status"] == "rendered" else "#ffc988"
                atlas = record.get("atlas")
                caption = f"{title} · {atlas}" if atlas else title
                draw.text((x + 9, y + 6), fit(caption), fill=shade)
                if rendered:
                    with Image.open(folder / rendered) as tile_image:
                        image.paste(tile_image.convert("RGB"), (x, y + label))
                    if record.get("warning"):
                        draw.rectangle((x, y + tile + label - 21, x + tile, y + tile + label), fill="#17212a")
                        draw.text((x + 9, y + tile + label - 17), fit(record["warning"]), fill="#ffc988")
                else:
                    draw.text((x + 9, y + label + (tile // 2)), fit(record["status"].capitalize()), fill=shade)
        image.save(folder / name)

    for job in jobs:
        folder = Path(job["folder"])
        model = job["models"][0]
        make_sheet(folder, "views.png", [(model, view, view.title()) for view in views])
        if lods:
            make_sheet(folder, "lods.png", [
                (model, "close", model["path"].split("/")[-1]) for model in job["models"]
            ])


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path, help="prop-review.json")
    parser.add_argument("--out", type=Path, required=True, help="output outside the inventory folder")
    parser.add_argument("--match", action="append", default=[], help="repeatable case-sensitive path glob")
    parser.add_argument("--map", action="append", default=[], help="repeatable map ID")
    parser.add_argument("--changed", action="store_true", help="select families flagged as changed in the inventory")
    parser.add_argument("--start", type=int, default=0, help="skip this many selected families")
    parser.add_argument("--limit", type=int, default=8, help="maximum families in this run")
    parser.add_argument("--views", nargs="+", choices=RENDER_VIEWS, default=list(RENDER_VIEWS))
    parser.add_argument("--no-lods", action="store_true")
    parser.add_argument("--tile", type=int, default=288, help="square PNG size for each render")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--blender", default="blender", help="Blender executable")
    args = parser.parse_args()
    if args.start < 0 or args.limit < 1 or not 64 <= args.tile <= 1024 or args.threads < 1:
        parser.error("require start >= 0, limit >= 1, 64 <= tile <= 1024 and threads >= 1")
    output = args.out.resolve()
    inventory_folder = args.inventory.resolve().parent
    if output.is_relative_to(inventory_folder):
        parser.error("--out must be outside the inventory folder")
    inventory_data = args.inventory.read_bytes()
    report = json.loads(inventory_data)
    selection = list(select_families(report["props"], args.match, args.map, args.changed))
    selected = selection[args.start:args.start + args.limit]
    if not selected:
        parser.error("no families match this batch")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ironflare-prop-preview-", dir=Path.home() / "ssd/tmp") as temp:
        scratch = Path(temp)
        jobs = stage_jobs(report, selected, scratch, output, args.views, not args.no_lods)
        manifest, rendered = scratch / "jobs.json", scratch / "rendered.json"
        manifest.write_text(json.dumps({"jobs": jobs, "tile": args.tile, "threads": args.threads}))
        env = {**os.environ, "TMPDIR": str(scratch.parent), "PYTHONDONTWRITEBYTECODE": "1"}
        with (output / "blender.log").open("w", encoding="utf-8") as log:
            result = subprocess.run(
                [args.blender, "-b", "--factory-startup", "-t", str(args.threads),
                 "--python-exit-code", "1", "--python", str(Path(__file__).resolve()),
                 "--", "--blender-worker", str(manifest), str(rendered)],
                env=env, stdout=log, stderr=subprocess.STDOUT, check=False,
            )
        if result.returncode != 0:
            parser.exit(1, f"Blender exited with status {result.returncode}. See {output / 'blender.log'}\n")
        jobs = json.loads(rendered.read_text())
        make_sheets(jobs, args.tile, args.views, not args.no_lods)
        for job in jobs:
            for model in job["models"]:
                for record in model["snapshots"].values():
                    record.pop("glb")
                    record.pop("atlas_file")
        (output / "preview.json").write_text(json.dumps({
            "baseline_revision": report["baseline_revision"], "inventory": str(args.inventory.resolve()),
            "inventory_sha256": hashlib.sha256(inventory_data).hexdigest(),
            "renderer": "Blender Cycles CPU", "purpose": "offline source preview",
            "limits": [
                "Uses desktop source atlases and a translucent z=0 placement plane for grounding.",
                "Exact opposite-winding indexed faces are suppressed only in the Cycles preview to prevent coincident self-shadowing.",
                "Numbered and distant LOD previews borrow compatible embedded textures. Runtime ETC2 overrides require in-game review.",
                "Map placement, material layers, AO, world lighting and dynamic LOD selection require in-game review.",
            ],
            "jobs": jobs,
        }, indent=2) + "\n")
    print(f"Rendered batch of {len(jobs)} of {len(selection)} selected families to {output}")


def apply_atlas(meshes, atlas_path, bpy):
    image = bpy.data.images.load(atlas_path, check_existing=True)
    replacements = {}
    for obj in meshes:
        if not obj.data.uv_layers:
            continue
        color = obj.data.color_attributes.active_color
        paint = color.name if color is not None else None
        if not obj.data.materials:
            obj.data.materials.append(bpy.data.materials.new("Default material"))
        for slot in obj.material_slots:
            key = slot.material, paint
            if key not in replacements:
                mat = slot.material.copy() if slot.material else bpy.data.materials.new("Default material")
                mat.use_nodes = True
                nodes, links = mat.node_tree.nodes, mat.node_tree.links
                shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
                if shader is not None:
                    texture = nodes.new("ShaderNodeTexImage")
                    texture.image = image
                    rgb = texture.outputs["Color"]
                    if paint:
                        colors = nodes.new("ShaderNodeVertexColor")
                        colors.layer_name = paint
                        multiply = nodes.new("ShaderNodeMixRGB")
                        multiply.blend_type = "MULTIPLY"
                        multiply.inputs[0].default_value = 1
                        links.new(rgb, multiply.inputs[1])
                        links.new(colors.outputs["Color"], multiply.inputs[2])
                        rgb = multiply.outputs[0]
                    links.new(rgb, shader.inputs["Base Color"])
                    if Path(atlas_path).name == "frontier_bend_brush.png":
                        cutoff = nodes.new("ShaderNodeMath")
                        cutoff.operation = "GREATER_THAN"
                        cutoff.inputs[1].default_value = 0.45
                        links.new(texture.outputs["Alpha"], cutoff.inputs[0])
                        links.new(cutoff.outputs[0], shader.inputs["Alpha"])
                replacements[key] = mat
            slot.material = replacements[key]
    return bool(replacements)


def load_prop(record, bpy):
    record["status"] = "missing GLB"
    if record["glb"] is None:
        return [], []
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=record["glb"])
    except RuntimeError as exc:
        record["status"] = "import failed"
        record["error"] = str(exc)
    nodes = list(set(bpy.data.objects) - before)
    meshes = [obj for obj in nodes if obj.type == "MESH" and obj.data.vertices]
    if record["status"] == "import failed":
        return nodes, []
    if not meshes:
        record["status"] = "no mesh"
        return nodes, []
    if record["atlas"]:
        try:
            if not record["atlas_file"]:
                record["warning"] = "Atlas missing"
            elif not apply_atlas(meshes, record["atlas_file"], bpy):
                record["warning"] = "Atlas has no UV target"
        except RuntimeError as exc:
            record["warning"] = "Atlas load failed"
            record["error"] = str(exc)
    record["status"] = "ready"
    return nodes, meshes


def render_job(job, tile, threads, bpy, vector):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 6
    scene.cycles.use_denoising = True
    scene.render.threads_mode = "FIXED"
    scene.render.threads = threads
    scene.render.resolution_x = scene.render.resolution_y = tile
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Preview sky")
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (0.32, 0.39, 0.50, 1)
    sky.inputs["Strength"].default_value = 0.6
    light = bpy.data.objects.new("Key sun", bpy.data.lights.new("Key sun", "SUN"))
    scene.collection.objects.link(light)
    light.data.energy, light.data.angle = 2.2, 0.14
    light.rotation_euler = (0.6, -0.4, -0.4)
    camera = bpy.data.objects.new("Review camera", bpy.data.cameras.new("Review camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type = "ORTHO"

    loaded = []
    bounds = []
    folder = Path(job["folder"])
    folder.mkdir(parents=True, exist_ok=True)
    for model in job["models"]:
        for snapshot, record in model["snapshots"].items():
            nodes, meshes = load_prop(record, bpy)
            bpy.context.view_layer.update()
            bounds.extend(obj.matrix_world @ vector(point) for obj in meshes for point in obj.bound_box)
            for obj in nodes:
                obj.hide_render = True
            if meshes:
                loaded.append((snapshot, model["variant"], record, meshes))
    if not bounds:
        return
    low, high = (vector([extremum(point[i] for point in bounds) for i in range(3)]) for extremum in (min, max))
    center, diameter = (low + high) / 2, max((high - low).length, 0.1)
    camera.data.clip_start, camera.data.clip_end = diameter * 0.001, diameter * 20
    bpy.ops.mesh.primitive_plane_add(size=diameter * 7, location=(center.x, center.y, 0))
    ground = bpy.context.object
    mat = bpy.data.materials.new("Placement plane")
    mat.use_nodes = True
    surface = mat.node_tree.nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = (0.24, 0.24, 0.24, 1)
    surface.inputs["Alpha"].default_value = 0.6
    ground.data.materials.append(mat)
    job["cameras"] = {}
    for view, direction in RENDER_VIEWS.items():
        eye = vector(direction).normalized()
        rotation = (-eye).to_track_quat("-Z", "Y")
        right, up = (rotation @ vector(axis) for axis in ((1, 0, 0), (0, 1, 0)))
        target = center.copy()
        if view == "grounding":
            target.z = max(0, min(center.z, max(high.z, 0) * 0.32))
        frame = 2.2 * max(max(abs((point - target).dot(axis)) for point in bounds) for axis in (right, up))
        job["cameras"][view] = {
            "location": list(target + eye * diameter * 2), "rotation": list(rotation),
            "scale": max(frame, 0.1),
        }
    for snapshot, variant, record, meshes in loaded:
        for obj in meshes:
            obj.hide_render = False
        record["renders"] = {}
        for view in record["views"]:
            pose = job["cameras"][view]
            camera.location = pose["location"]
            camera.rotation_mode = "QUATERNION"
            camera.rotation_quaternion = pose["rotation"]
            camera.data.ortho_scale = pose["scale"]
            ground.hide_render = view != "grounding"
            target = f"{snapshot}-{variant}-{view}.png"
            scene.render.filepath = str(folder / target)
            bpy.ops.render.render(write_still=True)
            record["renders"][view] = target
        record["status"] = "rendered"
        for obj in meshes:
            obj.hide_render = True


def worker(manifest_path, result_path):
    import bpy
    from mathutils import Vector

    manifest = json.loads(Path(manifest_path).read_text())
    for job in manifest["jobs"]:
        render_job(job, manifest["tile"], manifest["threads"], bpy, Vector)
    Path(result_path).write_text(json.dumps(manifest["jobs"], indent=2))


if __name__ == "__main__":
    if "--blender-worker" in sys.argv:
        worker(*sys.argv[sys.argv.index("--blender-worker") + 1:])
    else:
        run()
