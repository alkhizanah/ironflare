#!/usr/bin/env python3
"""Build and validate per-map lighting shared by all client targets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "lighting-cache"
HOST = ROOT / "zig-out/bake-host"
REGISTRY = (ROOT / "src/shared/maps/registry.zig").read_text().partition("const all = struct {")[2].partition("};")[0]
VERSION = 1
SAME_BAKE = {
    "d832a64cc0b0badcdac8bdbec7ee449fb9815dc3e5975e93f0d26cd16b02e667":
        "f153f9550d403bdfec0b1e4952db0e129fb52d1b3723d2da9c3a4ab671337f19",
    "b616ea0d10130f86bf95c58482c3b82f6a99e584b88d7d78400cd1f85e3d0d2d":
        "2f9e14e14d1c4c4acf963705c731f8e274cba0733cf051a39b61e5c93b78c879",
    "7b4ac0228c1e0c73944a756988c5d1062b7228a34c5ed22a7acb779fdf8ce7cd":
        "d821fdf77fe06e92aa7af0d559bc703d31c3c26ad19065465f8d9cf631acd45a",
    "f252f1845881ecc8b863d6188271b06ff4881a9c67447c7b7c435e526ba05d2b":
        "bf8c68ac977518289010007da588704e3f0a4fedec640e79f0614bda47ff0435",
    "265394da5876e46cb51736a4beba9a2b2a2a26b35145c076d11226ecd5e02b53":
        "53f8a2535c0a3d6274be80eaae1e65a9ba31c1ee202611d7dc5bb0c674726d5f",
    "05969f76716a9c57d4bee050eb7f2cc9d7381d7eb4ac5488cdb76565f583ada5":
        "adbd1391ef13d0068d1ee098f7cb51b03545db76852fcd233dab43610fb0dec3",
    "c3ca0b9275f673c90333dc7258cb5262a685d98ef3413b89846be24eb15031ca":
        "17902f6c8568c1814df4bff4fa9d90f4e25b0df421d96a604c631734e41fc7f7",
    "0fb069694a986d6c389a0fce4378213ee07c9e09a04027795b190a183ff3bacc":
        "3970ddfbbf8ccb9e304ed39c0ec3d5cfe88c7ff8b2af0e6a0700ca362c552ba2",
}
MAPS = re.findall(r'pub const (\w+) = @import\("\1\.zig"\);', REGISTRY)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def keys(maps):
    common = hashlib.sha256(f"lighting {VERSION}".encode())
    inputs = [
        "tools/bake.sh", "tools/bake_stitch.py", "tools/rebake.sh", "tools/rebake.py",
        "src/client/cover_biomes/*.zig", "src/client/baked/*.r8", "src/client/baked/*.txt",
        "src/client/assets/props/**/*", "src/client/assets/sky/*",
        "src/client/assets/textures/**/*", "src/client/assets/tracks/*",
        "src/shared/maps/**/*",
    ]
    for folder, modules in [
        ("client", "buildingfinish cover daysh frontier_circuit frontier_roadside groundbake lightbake matlib occlude pbrmat propao shadowbounds skyao skysh terrainlib track trackside"),
        ("shared", "courtyard_layout floor geom jumppads map props race_route ramps terrain world"),
    ]:
        inputs.extend(f"src/{folder}/{name}.zig" for name in modules.split())

    individual = {f"src/shared/maps/{name}.zig" for name in MAPS}
    for path in sorted(p for pattern in inputs for p in ROOT.glob(pattern) if p.is_file()):
        rel = path.relative_to(ROOT).as_posix()
        if rel in individual or ("assets/" in rel and path.suffix in {".etc", ".md", ".txt"}):
            continue
        common.update(rel.encode() + b"\0" + digest(path).encode())

    for name in maps:
        key = common.copy()
        for dep in dict.fromkeys([name, name.removesuffix("_race")]):
            key.update(dep.encode() + digest(ROOT / f"src/shared/maps/{dep}.zig").encode())
        yield name, key.hexdigest()


def files(path, name):
    probes = f"tracks/{name}.probes"
    count = len((path / probes).read_text().strip().splitlines())
    if not 1 <= count <= 16:
        raise ValueError(f"{name}: invalid probe count")
    yield probes
    yield f"tracks/{name}.ao.png"
    yield f"tracks/{name}.sky.png"
    for i in range(count):
        yield f"tracks/{name}.probe{i}.jpg"
    for stem in (["lit", "road_lit"] if name.endswith("_race") else ["lit"]):
        yield f"textures/{name}_{stem}.etc"
        yield f"textures/{name}_{stem}.bin.zst"


def checksums(path, name):
    result = {}
    for rel in files(path, name):
        if not (path / rel).stat().st_size:
            raise ValueError(f"empty lighting file: {rel}")
        result[rel] = digest(path / rel)
    return result


def valid(name, key):
    path = CACHE / name
    try:
        manifest = json.loads((path / "manifest.json").read_text())
        baked = SAME_BAKE.get(manifest["key"], manifest["key"])

        return baked == key and manifest["files"] == checksums(path, name)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def generate(name, key):
    env = {k: v for k, v in os.environ.items() if not k.startswith("DF_")}
    env.update(PYTHON=sys.executable, LIT_SIZE="1024", DF_PROBES="9")
    with tempfile.TemporaryDirectory() as tmp:
        env.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
        env.update(BAKE_OUTPUT=tmp, TMPDIR=tempfile.gettempdir(),
                   XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_STATE_HOME=tmp)
        command = ["bash", "tools/bake.sh", name, HOST, "--lighting"]
        if not env.get("DISPLAY"):
            command = ["xvfb-run", "-a", "-s", "-screen 0 1280x720x24 -nolisten tcp", *command]
            env.update(LIBGL_ALWAYS_SOFTWARE="true", GALLIUM_DRIVER="llvmpipe")
        subprocess.run(command, env=env, check=True)
        sums = checksums(Path(tmp), name)
        path = CACHE / name
        path.mkdir(parents=True, exist_ok=True)
        for rel in sums:
            (path / rel).parent.mkdir(exist_ok=True)
            shutil.copyfile(Path(tmp) / rel, path / rel)
        (path / "manifest.json").write_text(json.dumps({"key": key, "files": sums}, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print map names for the release matrix")
    parser.add_argument("--map", choices=MAPS)
    parser.add_argument("--key", action="store_true")
    parser.add_argument("--check", action="store_true", help="fail instead of baking missing or stale files")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--zig", default="zig")
    args = parser.parse_args()
    if args.output:
        args.output = args.output.resolve()
    os.chdir(ROOT)
    if not MAPS:
        parser.error("no maps in the registry")
    if args.list:
        print(json.dumps(MAPS))
        return
    maps = [args.map] if args.map else MAPS
    expected = dict(keys(maps))
    if args.key:
        print(*expected.values(), sep="\n")
        return

    missing = [name for name, key in expected.items() if not valid(name, key)]
    if missing:
        print("Lighting cache miss:", ", ".join(missing), flush=True)
        if args.check or os.environ.get("IRONFLARE_LIGHTING_READONLY") == "1":
            sys.exit("Run python3 tools/lighting.py on a Linux bake host or restore lighting-cache/")
        if not sys.platform.startswith("linux"):
            sys.exit("Generate lighting-cache/ on Linux first. See README.md.")
        if not shutil.which("zstd"):
            sys.exit("Lighting requires the zstd executable on PATH. Install the zstd package.")
        if not os.environ.get("DISPLAY") and not shutil.which("xvfb-run"):
            sys.exit("Lighting requires an X display or xvfb-run with Mesa llvmpipe")
        # Concurrent desktop and Android builds share a single native install.
        import fcntl
        CACHE.mkdir(exist_ok=True)
        with (CACHE / ".lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            missing = [name for name in missing if not valid(name, expected[name])]
            if missing:
                import assetdeps
                assetdeps.ensure()
                temporary_host = not HOST.exists()
                try:
                    subprocess.run([args.zig, "build", "bake-host", "-Drelease", "-p", "zig-out"], check=True)
                    for name in missing:
                        generate(name, expected[name])
                finally:
                    if temporary_host and HOST.is_dir():
                        shutil.rmtree(HOST)

    if args.output:
        for name in maps:
            for rel in files(CACHE / name, name):
                dest = args.output / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(CACHE / name / rel, dest)


if __name__ == "__main__":
    main()
