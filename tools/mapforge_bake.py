#!/usr/bin/env python3
"""Stage a trusted Blender prop recipe with the existing Ironflare asset tools."""

import argparse
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parent.parent
SCRATCH = Path.home() / "ssd/tmp"
LOD_SCRIPT = ROOT / "tools/meshlod/onelod.py"


def bake_recipe(recipe, ao):
    """Run inside Blender, adding AO and collecting dfkit previews."""
    sys.dont_write_bytecode = True
    stage = Path(os.environ["OUT"])
    sys.path[:0] = [str(recipe.parent), str(ROOT / "tools/blender/kit")]
    # A portable Blender can already have a NumPy build for its own Python.
    try:
        import numpy  # noqa: F401
    except ImportError:
        pass
    import dfkit

    original_bake = dfkit.bake_ao
    original_export = dfkit.export
    original_preview = dfkit.preview

    def bake(ob, *args, **kwargs):
        result = original_bake(ob, *args, **kwargs)
        ob["mapforge_ao_baked"] = True
        return result

    def export(ob, path):
        path = Path(path).resolve()
        if not path.is_relative_to(stage):
            raise ValueError(f"export must use OUT as its destination: {path}")
        if ao and not ob.get("mapforge_ao_baked"):
            colors = ob.data.color_attributes.get("Col")
            if colors and colors.domain == "CORNER" and ob.data.materials and all(ob.data.materials):
                bake(ob)
                print(f"AO {path.name}: baked into vertex colors", flush=True)
            else:
                print(f"AO {path.name}: skipped (requires dfkit corner colors and materials)", flush=True)
        return original_export(ob, path)

    def preview(obs, path, *args, **kwargs):
        relative = Path(path).resolve().relative_to(stage)
        image = stage / "preview" / relative
        image.parent.mkdir(parents=True, exist_ok=True)
        return original_preview(obs, image, *args, **kwargs)

    dfkit.bake_ao = bake
    dfkit.export = export
    dfkit.preview = preview
    runpy.run_path(str(recipe), run_name="__main__")


def glb_files(stage):
    return sorted(path for path in stage.rglob("*") if path.name.endswith((".glb", ".glb.zst")))


def check_triangles(paths, stage, limit):
    from visual_ledger import decompress, glb_metadata

    for path in paths:
        name = str(path.relative_to(stage))
        try:
            data = path.read_bytes()
            info = glb_metadata(decompress(data) if path.suffix == ".zst" else data, name)
        except (ValueError, KeyError, IndexError, TypeError, struct.error) as exc:
            raise ValueError(f"invalid GLB {name}: {exc}") from exc
        if not info["node_triangles"] or info["unsupported_primitives"]:
            raise ValueError(f"{name} must contain drawable triangle-list meshes")
        count = max(info["triangles"], info["node_triangles"])
        if count > limit:
            raise ValueError(f"{name} has {count:,} triangles (limit {limit:,})")
        print(f"{name}: {count:,} triangles, {path.stat().st_size:,} bytes", flush=True)


def lod_candidates(paths):
    filenames = {str(path).removesuffix(".zst") for path in paths}
    for path in paths:
        if path.suffix != ".glb" or ".lod" in path.stem or path.stem.endswith(".impostor"):
            continue
        if any(name.startswith(str(path.with_suffix(".lod"))) for name in filenames):
            print(f"LOD {path.name}: keeping recipe LOD", flush=True)
            continue
        sidecar = re.compile(re.escape(path.stem) + r"\.m\d+n?\.")
        if any(sidecar.match(item.name) for item in path.parent.iterdir()):
            print(f"LOD {path.name}: skipped (recipe material overrides need an authored LOD)", flush=True)
            continue
        with path.open("rb") as stream:
            stream.seek(12)
            length = struct.unpack("<I", stream.read(4))[0]
            stream.seek(20)
            doc = json.loads(stream.read(length))
        meshes = doc["meshes"]
        if len(meshes) == 1 and len(meshes[0]["primitives"]) == 1:
            prim = meshes[0]["primitives"][0]
            attrs = prim["attributes"]
            if ("indices" in prim and {"POSITION", "NORMAL"} <= attrs.keys()
                    and set(attrs) <= {"POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0"}
                    and "targets" not in prim
                    and not any(doc.get(key) for key in ("images", "skins", "animations", "extensionsUsed"))):
                accessors = [doc["accessors"][index] for index in (*attrs.values(), prim["indices"])]
                if all("sparse" not in acc and "bufferView" in acc
                       and "byteStride" not in doc["bufferViews"][acc["bufferView"]] for acc in accessors):
                    yield path
                    continue
        print(f"LOD {path.name}: skipped (unsupported mesh or material layout)", flush=True)


def generate_lods(paths, work, env):
    candidates = list(lod_candidates(paths))
    if not candidates:
        return
    source = LOD_SCRIPT.parent / "meshoptimizer"
    sources = sorted(source.glob("*.cpp"))
    library = Path.home() / ".cache/battle/libmeshopt.so"
    if not library.is_file() or any(path.stat().st_mtime > library.stat().st_mtime for path in sources):
        library = work / "libmeshopt.so"
        subprocess.run([
            "zig", "c++", "-shared", "-fPIC", "-O2", "-std=c++11", "-fno-exceptions",
            "-fno-rtti", "-o", str(library), *map(str, sources),
        ], cwd=work, env=env, check=True)
    result = subprocess.run(
        ["python3", "-I", "-B", str(LOD_SCRIPT), *map(str, candidates)],
        cwd=work, env={**env, "MESHOPT_LIB": str(library)},
        stdout=subprocess.PIPE, text=True, check=True,
    )
    print(result.stdout, end="", flush=True)
    # The existing LOD script reports per-file failures in its output.
    if any(line.startswith(f"LOD {path.name} failed ")
           for line in result.stdout.splitlines() for path in candidates):
        raise ValueError("far LOD generation failed")


def stage_recipe(args):
    recipe = args.recipe.resolve(strict=True)
    out = args.out.resolve()
    if recipe.suffix != ".py" or not recipe.is_file():
        raise ValueError(f"expected a Blender Python recipe: {recipe}")
    forbidden = [Path("/tmp"), ROOT / "src", ROOT / "deploy"]
    forbidden.extend(ROOT / "zig-out" / kind for kind in ("bin", "lib", "share"))
    if any(out.is_relative_to(path) for path in forbidden):
        raise ValueError(f"choose a staging directory outside shipped assets and /tmp: {out}")
    if args.out.is_symlink() or out.exists():
        raise ValueError(f"output directory already exists: {args.out}")
    blender = shutil.which(args.blender, path="/usr/bin:/bin")
    if blender is None:
        raise ValueError(f"Blender executable not found: {args.blender}")

    with tempfile.TemporaryDirectory(prefix="mapforge-bake-", dir=SCRATCH) as temp:
        work = Path(temp)
        stage = work / "assets"
        stage.mkdir()
        env = os.environ.copy()
        for key in ("PYTHONHOME", "PYTHONPATH"):
            env.pop(key, None)
        env.update(PATH="/usr/bin:/bin", TMPDIR=temp, OUT=str(stage), PYTHONDONTWRITEBYTECODE="1")
        env.update(ZIG_LOCAL_CACHE_DIR=str(work / "zig-cache"), ZIG_GLOBAL_CACHE_DIR=str(work / "zig-global-cache"))
        subprocess.run([
            str(Path(blender).absolute()), "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
            "--python", __file__, "--", str(recipe), "no-ao" if args.no_ao else "ao",
        ], cwd=stage, env=env, check=True)
        if any(path.is_symlink() or not (path.is_file() or path.is_dir()) for path in stage.rglob("*")):
            raise ValueError("recipe outputs must be regular files and directories")

        paths = glb_files(stage)
        if not paths:
            raise ValueError("recipe did not write any GLBs to OUT")
        check_triangles(paths, stage, args.max_tris)
        if not args.no_lod:
            generate_lods(paths, work, env)
            check_triangles(sorted(set(glb_files(stage)) - set(paths)), stage, args.max_tris)

        size = sum(path.stat().st_size for path in stage.rglob("*")
                   if path.is_file() and not path.is_relative_to(stage / "preview"))
        if size > args.max_bytes:
            raise ValueError(f"staged assets total {size:,} bytes (limit {args.max_bytes:,})")

        out.mkdir(parents=True)
        try:
            shutil.copytree(stage, out, dirs_exist_ok=True)
        except BaseException:
            shutil.rmtree(out)
            raise
    print(f"Staged {size:,} asset bytes in {out}")


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def main():
    sys.dont_write_bytecode = True
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recipe", type=Path, help="trusted Python recipe that writes to OUT")
    parser.add_argument("--out", type=Path, required=True, help="new staging directory")
    parser.add_argument("--max-tris", type=positive_int, required=True, help="triangle cap for each exported GLB")
    parser.add_argument("--max-bytes", type=positive_int, required=True, help="total asset bytes, excluding preview/")
    parser.add_argument("--blender", default=os.environ.get("BLENDER_BIN", "blender"), help="Blender executable or absolute path")
    parser.add_argument("--no-ao", action="store_true", help="skip automatic vertex AO")
    parser.add_argument("--no-lod", action="store_true", help="skip automatic far LOD generation")
    args = parser.parse_args()
    try:
        stage_recipe(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"mapforge bake: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if "--" in sys.argv and "--python" in sys.argv:
        script, ao_mode = sys.argv[sys.argv.index("--") + 1:]
        bake_recipe(Path(script), ao_mode == "ao")
    else:
        raise SystemExit(main())
