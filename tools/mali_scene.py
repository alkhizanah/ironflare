#!/usr/bin/env python3
"""Screen model, scenery, vehicle and baked ground shaders from an Android build with Arm malioc.

Use the clear combat scene by default. These are static shader estimates.
Measure frame times separately on hardware. No game or phone is required.
"""

import argparse
import concurrent.futures
from fnmatch import fnmatchcase
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile


VERSION = b"#version 300 es\n"
MARKER = b"// @scene_lighting"
LIBRARY = b"uniform vec3 fogColor;\nvec3 toLinear("
DRY = b"#define NO_RAIN\n#define NO_LAMPS\n#define NO_WINDOW_LIGHT\n"
NO_FOG = b"#define NO_AIR_FOG\n"
FLAGS = {"clear": DRY + NO_FOG, "hazy": DRY, "weather": b"",
         "night": b"#define NO_RAIN\n" + NO_FOG, "rain": NO_FOG}


# Mirror terrainlib.setFor, gfx.mapDefines and the water flag from each
# map definition. Values are the default release settings without overrides.
# Each row holds the normal, snow, paving and terrainEven uniforms.
ZERO = (0, 0, 0, 0)
PAVING = (0.1, 0.2, 0, 0)
NORMAL = (1.1, 0.8, 0, 0.45)
PALETTES = {
    "construction": (NORMAL, ZERO, PAVING, ZERO),
    "islands": (NORMAL, ZERO, PAVING, ZERO),
    "desert": ((0.83, 0.8, 0, 0.45), ZERO, PAVING, (0.85, 1, 0.5, 0)),
    "forest": ((0.95, 0.72, 1, 0.2), ZERO, PAVING, ZERO),
    "alpine": ((0.8, 0.8, 1, 0.45), (0.86, 0.89, 0.93, 1), PAVING, ZERO),
    "forest-race": ((0.91, 0.65, 1, 0.59), ZERO, PAVING, ZERO),
    "desert-race": (NORMAL, ZERO, PAVING, (0, 0, 0, 1)),
    "suburb": (NORMAL, ZERO, (2, 3, 1, 0), ZERO),
}


def map_defines(level):
    flags = "#define MAP_CONST\n"
    if level in ("alpine", "construction", "desert-race"):
        flags += "#define MAP_DRY\n"
    if level == "forest":
        flags += "#define GROUND_FRAY\n"
    flags += "#define MAP_PRISM float(0)\n#define MAP_COURTYARD float(0)\n"
    for key, values in zip(("NORMAL", "SNOW", "PAVE", "EVEN"), PALETTES[level]):
        flags += f"#define MAP_{key} vec4({', '.join(map(str, values))})\n"
    return flags.encode()


def sources(binary):
    for match in re.finditer(VERSION, binary):
        yield binary[match.end():binary.index(b"\0", match.end())]


def vertices(binary):
    # sceneShader injects its weather flags into the fragment stage only.
    programs = {}
    for body in sources(binary):
        if b"gl_Position =" not in body:
            continue
        # Rigid and animated programs share the same source before GLSL
        # preprocessing. Only the rigid program defines RIGID_MESH.
        if b"vertexBoneWeights" in body and b"boneMatrices[" in body:
            if b"#define HAND_SKIN" in body:
                name = "hands"
            elif b"#define FLAT_STRUCTURE" in body or b"#define SUBURB_STREET" in body:
                name = "street"
            elif b"#define WHEEL_BATCH" in body:
                name = "wheel"
            elif b"#define RIGID_MESH" in body:
                name = "rigid"
            elif b"out vec3 worldNormal;" in body:
                name = "model"
            else:
                name = "model-shadow"
        elif b"in mat4 instanceTransform;" not in body:
            continue
        elif b"out mediump float propCoverage;" in body:
            name = "wall" if b"#define WALL_VERTEX" in body else "scenery"
            if b"#define SINGLE_WALL" in body:
                name = "wall-single"
        elif b"out vec2 uv;" in body and b"vertexNormal" not in body:
            name = "shadow"
        else:
            continue
        # Mobile leaves and viewmodels interpolate sky occlusion. Their
        # vertex and fragment declarations must be paired, even for an
        # offline lighting bypass where the varying is optimized away.
        if name in ("rigid", "scenery") and b"#define VERTEX_SKY\n" in body:
            name += "-sky"
        source = VERSION + body
        if programs.setdefault(name, source) != source:
            raise ValueError(f"Ambiguous scene vertex shader {name}")
    if not programs:
        raise ValueError("No matching scene vertex shaders found in libmain.so")
    return sorted(programs.items())


def fragments(binary, mode):
    # Match linkShader and sceneShader in gfx.zig. Avoid ELF offsets and
    # indices, which change when Zig reorders strings or folds constants.
    start = binary.find(LIBRARY)
    if start < 0:
        raise ValueError("Missing shared lighting code")
    library = binary[start:binary.index(b"\0", start)]
    # The renderer selects one filter at map load. Older Android builds
    # compile only the hard-shadow version of these surface programs.
    soft_surface = b"#define TERRAIN_DRY\n#define SOFT_STATIC\n" in binary
    # Dry and rainy combat presets both clear fog. Older builds retained
    # the dynamic scenery program, while still specializing the terrain.
    combat_weather = mode in ("night", "rain")
    specialized = combat_weather and b"#define GROUND_RECEIVER\n" in binary
    # Older builds only shared the tile with the baked road and ground.
    film_flag = b"#define RAIN_FILM 1\n"
    fixed_film = film_flag if mode in ("rain", "weather") and film_flag in binary else b""
    wet_roadside = mode == "weather" and b"#ifdef RAIN_FILM" in binary
    programs = {}

    def chunk(name, prefix, body):
        # Mirror loadStaticChunk. Each map loads just its selected shadow
        # filter, and the interior variant uses the same vertex stage.
        for suffix in ("", "-soft") if soft_surface else ("",):
            flags = prefix.replace(b"#define HARD_STATIC\n", b"#define SOFT_STATIC\n", 1) if suffix else prefix
            source = body.replace(MARKER, library)
            programs[name + suffix] = VERSION + flags + source
            if b"#ifdef STATIC_INTERIOR" in library:
                programs[name + suffix + "-interior"] = VERSION + flags + b"#define STATIC_INTERIOR\n" + source

    for body in sources(binary):
        if MARKER not in body:
            continue
        defines = set(re.findall(rb"^#define (\w+)", body, re.M))
        flags = FLAGS[mode]
        if mode == "rain" and b"#elif defined(FULL_RAIN)" in binary:
            flags += b"#define FULL_RAIN\n"
        weather = flags.replace(DRY, b"#define NO_LAMPS\n#define NO_RAIN\n")
        if combat_weather and not specialized:
            flags = b""
        if b"LIT_SOLID" in defines:
            if b"TERRAIN_BAKE" in defines:
                continue  # Offline road generation.
            race = b"RACE_SURFACE" in defines
            lightmap = b"ROAD_LIGHTMAP" in defines
            if lightmap and mode == "weather" and b"illumination.a" not in body:
                continue  # Midday includes Forest Camp's hazy sky.
            for level in PALETTES:
                if combat_weather and level.endswith("-race"):
                    continue
                if race and not level.endswith("-race"):
                    continue
                prefix = weather + map_defines(level)
                if fixed_film:
                    prefix = fixed_film + prefix
                elif lightmap and mode == "weather" and b"#ifdef RAIN_FILM" in binary:
                    prefix = b"#define RAIN_FILM\n" + prefix
                kind = ("road-baked" if lightmap else "road") if race else "solid"
                plain = (not race and level not in ("suburb", "forest-race", "desert-race")
                         and b"defined(COMBAT_NO_PAINT)" in body)
                if plain:
                    prefix += b"#define COMBAT_NO_PAINT\n"
                if not race and not level.endswith("-race") and (mode == "clear" or (specialized and plain)):
                    if level == "suburb" and (b"#ifdef SUBURB_DECOR" in body or
                                              b"defined(SUBURB_DECOR)" in body):
                        prefix += b"#define SUBURB_DECOR\n"
                    # Older APKs specialize only Suburb. New programs keep
                    # the general GGX calculation on the other combat maps.
                    flat = b"FLAT_STRUCTURE" in body
                    face = b"FLAT_STRUCTURE" if flat else b"SUBURB_STREET"
                    if face in body and (level == "suburb" or (plain and flat)):
                        street = prefix + b"#define " + face + b"\n"
                        if mode == "clear":
                            street += b"#define NO_WINDOW_LIGHT\n"
                        street += b"#define TERRAIN_DRY\n"
                        if b"flat in mediump vec4 streetLight;" in body:
                            street += b"#define HARD_STATIC\n"
                        name = "solid-suburb-street" if level == "suburb" else f"solid-{level}-structure"
                        chunk(name, street, body)
                if (not race and level.endswith("-race") and (mode != "weather" or wet_roadside)
                        and b"defined(ROADSIDE)" in body):
                    unlit = b"" if wet_roadside else b"#define NO_WINDOW_LIGHT\n"
                    extra = b"#define ROADSIDE\n" + unlit + b"#define TERRAIN_DRY\n#define HARD_STATIC\n"
                    chunk(f"solid-{level}-roadside", prefix + extra, body)
                name = f"{kind}-{level}"
                source = VERSION + prefix + body.replace(MARKER, library)
                if programs.setdefault(name, source) != source:
                    raise ValueError(f"Ambiguous solid mesh shader for {level}")
            continue
        if b"#ifdef FRONTIER_BAKED_DETAIL" in body:
            if combat_weather:
                continue
            for name, extra in (("base", b""), ("detail", b"#define FRONTIER_BAKED_DETAIL\n")):
                programs["ground-desert-race-" + name] = VERSION + fixed_film + weather + extra + body.replace(MARKER, library)
            continue
        if b"uniform sampler2D groundCode;" in body:
            if combat_weather and b"#ifdef RUNTIME_GROUND" in body:
                weather += b"#define RUNTIME_GROUND\n"
                if mode == "rain" and b"#ifndef RAIN_FILM" in body:
                    weather = b"#define RAIN_FILM\n" + weather
            # Match the terrain loader's flag order, including the bank shader
            # selected for Suburb chunks whose bounds dip below the waterline.
            baked = weather + b"#define BAKED_NO_PEBBLES\n"
            dry = b"#define MAP_DRY\n"
            matte = mode == "clear" and b"#ifdef MATTE_BANK" in body
            bank = b"#define MATTE_BANK\n" if matte else b""
            # The Desert palette alone retains pebbles. Forest and
            # Alpine never emit paving. Construction, Islands and
            # Suburb share the same dry program.
            no_pave = b"#define NO_PAVEMENT\n"
            for name, extra in (("suburb", baked + dry), ("suburb-bank", baked + bank),
                                ("alpine", baked + no_pave + dry),
                                ("forest-bank", baked + no_pave), ("islands-bank", baked),
                                ("desert", weather + dry), ("desert-bank", weather)):
                source = VERSION + extra + body.replace(MARKER, library)
                if programs.setdefault("ground-" + name, source) != source:
                    raise ValueError(f"Ambiguous baked ground shader for {name}")
            continue
        if b"uniform vec4 carTune;" in body:
            # Renderer.carShader selects the material family. Both the
            # discard and opaque code are present before preprocessing.
            if b"CARLAB" in defines:
                continue
            name = "wheel" if b"WHEEL_BATCH" in defines else "car"
            if b"CAR_OBJECT_NORMAL" in defines:
                name += "-race-object"
            elif b"RACE_CAR_PAINT" in defines:
                name += "-race-mesh" if b"RACE_CAR_MESH" in defines else "-race-paint"
        elif b"HAND_SKIN" in defines:
            name = "hands"
        elif b"VIEWMODEL_GUN" in defines:
            if b"PACKED_VIEW" in defines and mode != "clear" and not specialized:
                continue
            name = "view-packed" if b"PACKED_VIEW" in defines else "view"
        elif b"LIT_PROP" in defines or b"LIT_LEAF" in defines:
            if b"FRONTIER_STATIC_ROCK" in defines:
                name = "frontier-rock"
            elif b"WALL_VERTEX" in defines:
                name = "wall-single" if b"SINGLE_WALL" in defines else "wall"
            elif b"LIT_LEAF" in defines:
                name = "foliage" if b"bounceOcc" in body else "leaf-diffuse"
            else:
                name = "prop-static" if b"STATIC_PROP" in defines else "prop"
            if b"UNLAYERED_PROP" in defines:
                name += "-unlayered"
            name += "-normal" if b"texture(normalMap," in body else "-flat"
            name += "-soft" if b"SOFT_STATIC" in defines else "-hard"
        elif b"BAKED_PROPS" in defines:
            # The general instancing fallback uses fastShader for all three
            # programs, including the depth-equal pass following leaf cutouts.
            name, flags = "instance", b""
            if b"if (sedimentContact &&" not in body and b"discard;" not in body:
                name = "instance-equal"
        elif b"if (tinted > 0.5)" in body:
            # The two generic model programs always use fastShader.
            name, flags = "model", b""
        else:
            continue
        cut = b"discard;" in body and b"OPAQUE_CAR" not in defines
        name += "-cut" if cut else "-open"
        source = VERSION + flags + body.replace(MARKER, library)
        if programs.setdefault(name, source) != source:
            raise ValueError(f"Ambiguous shader name {name}")
    if not programs:
        raise ValueError("No matching GLES fragments found in libmain.so")
    return sorted(programs.items())


def lighting_bypass(programs):
    """Mirror the A21s diagnostic after surface sampling and before sky occlusion."""
    stages = (
        b"#if defined(WALL_VERTEX) || defined(PACKED_VIEW)",
        b"#ifdef WALL_VERTEX\n    // These surfaces start with unit occlusion.",
        # Earlier APKs used a common sky-visibility expression for all materials.
        b"    float gi = skyVis(n);\n    bakedOcc = min(bakedOcc, gi) * max(gi, 1.0);",
    )
    result = []
    for name, source in programs:
        # Ground and the separate leaf-diffuse shader do not use lit_fs_light.
        for marker in stages:
            if marker in source:
                if source.count(marker) != 1:
                    raise ValueError(f"Ambiguous lighting entry in {name}")
                result.append((name, source.replace(
                    marker, b"    finalColor = vec4(base, 1.0); return;\n" + marker)))
                break
    if not result:
        raise ValueError("No compatible model or scenery lighting entry points")
    return result


def race_albedo(programs):
    """Keep the A21s race probe's albedo, coverage and glass alpha."""
    result = []
    for name, source in programs:
        if name.startswith(("car-", "wheel-")):
            marker = b"#ifdef MATTE_CARS"
            alpha = b"uv.x < -1023.0 ? 0.99 : colDiffuse.a * tint.a"
        elif name.startswith(("leaf-diffuse-", "foliage-", "prop-", "wall-", "frontier-rock-")):
            marker = b"    vec3 n = normalize(worldNormal);"
            alpha = b"1.0"
        else:
            continue
        # Stop after the original cutout test, including the LOD fade mask.
        # Refuse unfamiliar shaders instead of silently removing coverage.
        head, sep, tail = source.partition(b"void main() {")
        if not sep or tail.count(marker) != 1:
            raise ValueError(f"Unknown race shading entry in {name}")
        prefix, _, shading = tail.partition(marker)
        if re.search(rb"\bdiscard\b", shading) or b"texture(texture0, uv)" not in prefix:
            raise ValueError(f"Unknown race coverage in {name}")
        color = b"    finalColor=vec4(tint.rgb * colDiffuse.rgb * texel.rgb, " + alpha + b");\n}\n"
        result.append((name, head + sep + prefix.rstrip() + b"\n" + color))
    if not result:
        raise ValueError("No race foliage, props or cars found")
    return result


def a21s_screen(perf, mhz):
    """Ideal cost of one fragment invocation per native pixel on one G52 core."""
    # Independent pipelines overlap. The longest path is a compiler estimate,
    # and excludes extra sampling/filtering costs, helpers, and other passes.
    def cost(path):
        cycles = (perf.get(path + "_path_cycles") or {}).get("cycle_count")
        if not cycles or any(not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0 for x in cycles):
            return None
        return max(cycles) * (1600 * 720) / (mhz * 1000)

    return cost("shortest"), cost("longest")


def vertex_stage(name, source, inputs):
    # Mirror the vertex selection in sceneryPrograms and terrainShader.
    family = name.partition("-")[0]
    stage = {"model": "model", "hands": "hands", "wall": "wall", "car": "rigid", "wheel": "wheel",
             "view": "rigid", "ground": "rigid", "solid": "rigid", "road": "rigid"}.get(family, "scenery")
    if b"#define SINGLE_WALL\n" in source:
        stage = "wall-single"
    if b"#define FLAT_STRUCTURE\n" in source or (name == "solid-suburb-street" and "street" in inputs):
        stage = "street"
    if stage in ("rigid", "scenery") and b"#define VERTEX_SKY\n" in source:
        stage += "-sky"
    return stage


def check_sampler_units(reflection):
    # gfx.ground_code_slot and lightbake.vol_slot share texture unit 10.
    # GLSL linking alone accepts this. GLES rejects the draw if both
    # sampler types are active in one program.
    active = set(re.findall(r"^(groundCode|skyVol):", reflection, re.M))
    if len(active) == 2:
        raise ValueError("groundCode (2D) and skyVol (3D) both use texture unit 10")


def link_pair(vert, frag):
    result = subprocess.run(["glslangValidator", "-l", "-q", vert, frag],
                            capture_output=True, text=True)
    if result.returncode:
        raise ValueError(f"Cannot link {vert} with {frag}\n{result.stdout}{result.stderr}")
    try:
        check_sampler_units(result.stdout)
    except ValueError as error:
        raise ValueError(f"{frag}: {error}") from error


def compile_shader(compiler, core, path):
    command = [compiler, "--core", core, "--opengles", "--format", "json",
               "-v" if path.suffix == ".vert" else "-f", str(path)]
    report = json.loads(subprocess.check_output(command))
    return report["shaders"][0]["variants"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", nargs="?", help="Android build (default zig-out/ironflare.apk)")
    parser.add_argument("--shader", action="append", metavar="GLOB",
                        help="only analyze matching shader names, repeat to include more")
    parser.add_argument("--export", type=Path, metavar="DIR",
                        help="save the selected GLES sources in a new directory")
    parser.add_argument("--source", type=Path, nargs="+", metavar="FILE",
                        help="compare standalone .frag or .vert files without opening an APK")
    parser.add_argument("--link", action="store_true",
                        help="link each APK fragment with its vertex shader using glslangValidator")
    probe = parser.add_mutually_exclusive_group()
    probe.add_argument("--lighting-bypass", action="store_true",
                       help="analyze a diagnostic textured base color before lighting (offline only)")
    probe.add_argument("--race-albedo", action="store_true",
                       help="isolate foliage, prop and car shading after alpha cutouts (offline only)")
    parser.add_argument("--malioc", default=os.getenv("MALIOC", "malioc"))
    parser.add_argument("--core", default="Mali-G52")
    parser.add_argument("--a21s-mhz", type=float, metavar="MHz",
                        help="show ideal single-pass times at an assumed A21s GPU clock")
    parser.add_argument("--budget-ms", type=float, metavar="MS",
                        help="compare the modeled longest full-screen pass to this budget")
    parser.add_argument("--mode", choices=FLAGS,
                        help="night and rain select combat presets, weather uses dynamic scenery")
    parser.add_argument("--stage", choices=("fragment", "vertex"))
    args = parser.parse_args()
    if args.a21s_mhz is not None:
        if not math.isfinite(args.a21s_mhz) or args.a21s_mhz <= 0:
            parser.error("--a21s-mhz requires a positive finite frequency")
        if args.core != "Mali-G52" or args.stage == "vertex" or any(
                path.suffix != ".frag" for path in args.source or ()):
            parser.error("--a21s-mhz requires Mali-G52 fragment shaders")
    if args.budget_ms is not None:
        if args.a21s_mhz is None:
            parser.error("--budget-ms requires an explicit --a21s-mhz assumption")
        if not math.isfinite(args.budget_ms) or args.budget_ms <= 0:
            parser.error("--budget-ms requires a positive finite time")
    if args.lighting_bypass and (args.source or args.stage == "vertex"):
        parser.error("--lighting-bypass requires APK fragment shaders")
    if args.race_albedo and (args.source or args.stage == "vertex"):
        parser.error("--race-albedo requires APK fragment shaders")
    if args.link:
        if args.source or args.stage == "vertex":
            parser.error("--link requires APK fragment shaders")
        if not shutil.which("glslangValidator"):
            parser.error("--link requires glslangValidator on PATH")
    if not shutil.which(args.malioc):
        parser.error("Set MALIOC to the path of the Arm Mali Offline Compiler")
    try:
        if args.source:
            if args.apk or args.stage or args.mode or args.shader or args.export:
                parser.error("--source takes fully assembled shaders and cannot use APK options")
            suffixes = {path.suffix for path in args.source}
            if suffixes not in ({".vert"}, {".frag"}):
                parser.error("Use only .vert files or only .frag files in a comparison")
            vertex = suffixes == {".vert"}
            if len({path.stem for path in args.source}) != len(args.source):
                parser.error("Give each source a distinct filename")
            programs = [(path.stem, path.read_bytes()) for path in args.source]
            label = "standalone vertices" if vertex else "standalone fragments"
        else:
            vertex = args.stage == "vertex"
            mode = args.mode or "clear"
            with zipfile.ZipFile(args.apk or "zig-out/ironflare.apk") as apk:
                binary = apk.read("lib/arm64-v8a/libmain.so")
            programs = vertices(binary) if vertex else fragments(binary, mode)
            label = "scene vertices" if vertex else f"{mode} fragments"
            if args.lighting_bypass:
                programs = lighting_bypass(programs)
                label += " (diagnostic lighting bypass)"
            if args.race_albedo:
                programs = race_albedo(programs)
                label += " (diagnostic race albedo)"
            if args.shader:
                names = set()
                for pattern in args.shader:
                    matches = {name for name, _ in programs if fnmatchcase(name, pattern)}
                    if not matches:
                        parser.error(f"No shader matches {pattern!r}")
                    names.update(matches)
                programs = [(name, src) for name, src in programs if name in names]
            if args.link:
                inputs = dict(vertices(binary))
            if args.export:
                args.export.mkdir(parents=True, exist_ok=False)
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as error:
        parser.error(f"Cannot prepare scene shaders ({error})")

    def analyze(item):
        name, source = item
        path = Path(args.export or folder, name + (".vert" if vertex else ".frag"))
        path.write_bytes(source)
        if args.link:
            stage = vertex_stage(name, source, inputs)
            # Each worker owns both paths, even when multiple programs share a vertex.
            vert = Path(folder, name + ".vert")
            vert.write_bytes(inputs[stage])
            try:
                link_pair(vert, path)
            except ValueError as error:
                raise SystemExit(str(error)) from error
        variants = compile_shader(args.malioc, args.core, path)
        return "\n".join(format_variant(name, v, len(variants) > 1) for v in variants)

    def format_variant(name, variant, multiple):
        if multiple:
            name += "-" + variant["name"].lower()
        props = {p["name"]: p["value"] for p in variant["properties"]}
        perf = variant["performance"]
        counts = (perf.get("longest_path_cycles") or {}).get("cycle_count") or ()
        cycles = dict(zip(perf["pipelines"], counts))

        def field(key):
            value = cycles.get(key)
            if isinstance(value, (float, int)) and math.isfinite(value) and value >= 0:
                return f"{value:6.2f}"
            return "     -" if key not in perf["pipelines"] else "   n/a"

        extra = ""
        if args.a21s_mhz:
            times = a21s_screen(perf, args.a21s_mhz)
            extra = "".join(f" {ms:8.2f}" if ms is not None else "      n/a" for ms in times)
            if args.budget_ms is not None:
                longest = times[1]
                extra += f" {args.budget_ms - longest:+10.2f}" if longest is not None else "        n/a"
        return (f"{name:33} {props['work_registers_used']:4} {props['thread_occupancy']:4}% "
                f"{props['stack_spill_bytes']:5} {field('arithmetic')} "
                f"{field('load_store')} {field('varying')} {field('texture')}{extra}")

    print(f"{args.core} / {label} / longest path cycles")
    if args.a21s_mhz:
        print(f"Ideal 1600x720 pass at {args.a21s_mhz:g} MHz, one core, one fragment per pixel.")
        print("Short and long path times exclude overdraw, bandwidth, vertices and other passes.")
    extra = " short-ms  long-ms" if args.a21s_mhz else ""
    if args.budget_ms is not None:
        print(f"Margin = {args.budget_ms:g} ms minus the modeled long path. Negative values exceed the pass budget.")
        extra += "  margin-ms"
    print(f"{'shader':33} regs  occ% spill    ALU    L/S   vary    tex{extra}")
    with tempfile.TemporaryDirectory(prefix="ironflare-mali-") as folder:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as workers:
            for line in workers.map(analyze, programs):
                print(line)


if __name__ == "__main__":
    main()
