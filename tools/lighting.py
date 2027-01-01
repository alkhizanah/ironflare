#!/usr/bin/env python3
"""Build and validate per-map lighting shared by all client targets."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
# Version 3 applies sky visibility to the broad specular lobe in the ground bake.
VERSION = 3
SAME_BAKE = {
    # Passing vehicle interpolation to live Battle missiles only changes scene().
    # Static geometry, ground lighting and probe rendering are unchanged.
    "886e0398ebb20e12be963c796f5385c6eecdc9e6e324cc873800f1a5bcf40f78":
        "dce2b4f8abaa2d1c6b2c4cc5e1495a7424809a334e8244e344c12ae08c87633d",
    "ba1304b9300fedafca571ae8215fe43ea752346a3d984219c9eb707be74e03e8":
        "6bc855ce40ed76b5d5103438f4c8894391c96debbd6faaba9bc13a9490274c8a",
    "1e885d8d2c84bd34dc446f76bd0062f1f84b5733ad7fe95e2ffa394187be171f":
        "00cda55a6cde56302349287dbe77a6a3073a8d2aff8e0fce987022f061a4f85f",
    "47e27d2a431a2377be5d256d62d360be9342191c6ee2c711a0a8ab4109dba409":
        "1f277cc21cdbfa6f68491e931d4022c363c3548fc2b361bbdddef619e343c6de",
    "45f9230b6b9a0e10db8d1522a3ffbd23221719b9fd194569b28d355f4266b031":
        "7ba168692c2f87d84d21e9af2c3478ed505c065b1a9b40f8c83ec06e680b287e",
    "5944152194300c18aff9c66f553215ead4b410cf1fb2dc87ba3a5b009b51f971":
        "81dc50b89b4185ead8614e2ae8235cd2325751c98a7b631243ce3490253ae7e7",
    "e5e5e3d4b33b7bb4706f3ae38a1ec43479ca7c1f358789a402f13fbdb8444fe0":
        "73840d8d85488dff68b9b3296c8fab9082034b4006a9c2b16b1c41ee2cf63e4f",
    "e727266123d3f675b020add5cfa84aaec00c4f211ff1aed8c7aa27bc11f591ba":
        "625360e63000c07e4c289cbe731ff1e38ef0b399f58d01a0cdfbd784abc8775f",
    "dcb473faee68c4a2568c4268033a0fc1a940f89c2681fb9a2aae92bdb0e68e5a":
        "6dfca7b639118f83e3462f375df55bb46910546df666443c53e57140950ce1e4",
    "671075e47291b470186fdb4c1d85d2aef9831f7ee09ce97973ccdb4079f906d3":
        "83deaafe71e9b5aaef8381b8be45ab0e29f3704e986b8d40253cc2b702fe26f7",
    "9a459abe71a55001d5dc6dec780b4619dbfd6c307558d9ebabf9fdbdbabbe5ca":
        "31791fd800cd2b52793f489283d0baf273d8ddbd40a61837e9380cb36b7d0ed4",
    "1e70065ad1d036ccf4680719f0cee76732b1fd0434dd265d2de731fd26d6cfa0":
        "ed5d68a411ca36f646c49197ebe9a78ece8681996bc162a66bbfb4596fdce9fc",
    "1324444525267f3d6385a9c31975d0b94a460d3e7246fb64af6f0b83ed2e0bf0":
        "d6bc9d16de120050407e1ced8aeffc8105ac89483f56177fc90834c4c05227cb",
    "bac735202dd81b80f49783905db467ab6a66384af54dfc6206e3576811c55110":
        "f6895bd03db0c117ae5c64b5feee948a26e9a45452bf9731695329a880e7f8aa",
    "c538b904c7f26028e27e2404fe203c018dfc9713aada6d959a732887254af907":
        "1042a6752ea6df367d84d0a8f2f5f849fde6ba79ddf060d595dd1a2138fde3ff",
    "5691f727baf6456f1f246e72bec556af2683e1e5067c95c40e07163bb9c2bc5f":
        "5308a7a11d9a80fb6029cf7ff3311cd520265a22fc3063b1b061357c045b8280",
    "c5450a70c779018322791b48610c2d8280dd8f3b5460a6813ab3e2024a4c6b99":
        "5bc4a31b0bc2f083f54f11586882bbeb586e8000725976aeff06c90566fdcbdd",
    "6e9154af17cad58ea65f1b6f0e9b94d2c03f510c023879ca2dcf6bff33d6bfc8":
        "2572899dba4478270a9a05850c86bd7b679f991cebc2b7a78da7018d1ab312e7",
    "ed6f02549f55c72800299e9fc195be3a3c1e76e9e1bb5e6d1d10d336cb58ef6d":
        "cab755512c834a4d4b01a30af672ff140ae2bcc56baaefd20bd4306fc2453283",
    "e25ffbcc37668e9eab7444014d4b826cc26329860fd7b3e25f2370f80f0800ec":
        "466e06605bc0bc214941bf56ecaeb63cbddb714af6b8dc7262503b7da4b5a312",
    "a3e7e9dd741ab751ed3cf0d118f86d8a396dd7ba9f5510712e57b93864c3bbe6":
        "3d88e00bf9bf9c58dea227c2739157f7308ab5752d62b1390072b68133a554a2",
    "415d008f326c0a796fc267fb667ca78d2ca5bc883f1b170c9aa0c5ff43d15aa3":
        "c9aa8cb62ab132088392f48a22d1988cbda73427feeb229f698bf47f63aef3c6",
    "acd1ca3b61996af4a0309f51521c7b04c23e1c065cb3d3d8a51fd7be619b1555":
        "4a7e064a224c3f398bd859b3a691805287c7e3811a4f68168436ebbb34904219",
    "e0e69ccb81d5ebfd0b04c0e5ad86930e7a00298f41686e6e19c9f7b5108fc55d":
        "f6cb41c7913c1700c75cb2459b502f8deae2def7922226d5583e96cc9cac8343",
    "5bd000450bd212789d787a63f58518e8bdb9e39325ab0993802c6813c62a29ba":
        "e311d5d4bc0db4bb14514db525f12ee185fd8347d080e6e5d88730ecdbb1e23c",
    "0eea223adadda8512ad7920c1cb1bcbf55efd89c3b2abe5870442e345af72600":
        "f4561a120f0a1a656631d2e788acc3c213205f30450a47f2e512d91a1e8fc4fa",
    "55434d5102d8415f2c6b9422ded50bf8abb73400219ba4f2a2a500ded2e90f24":
        "e74e4b25f90ea675e6d954253c00217c162d9b0d19fb16cc884b4adb3bba9bb6",
    "38ecbb872d5e706e6ad424cec38e5291518179bfb9aef1f14d4b3d4ee3c5671a":
        "1535645dbce61801e9a0ae890ec4490eafa6ca7d2fa0f024a874e31f38aae3f3",
    "346d837f7a9baabdbd375491ba99eba64b575a3abc1eeac28303c105c06e168d":
        "3f570f488de77ef066aade6d055cc818f8178d562ff96b1c6b63a1bcc67094a4",
    "e5866375ce66f14c30ca4e08a8c101d83d380030ff1c27530925d18420ecccba":
        "438c46d1c993acb601481046dad16eb22a3fb074c68b5181df49ed4c612ade8d",
    "19e975d9772fdc00f51e48b3e9d057fa2e7937f55080ddb6a7b87a3885c623be":
        "36d4582df1576dc6e6c234af7bfc3d1d7d1055afd5938e3bb7c6148db0f89816",
    "d11f2aab430aac207df4dc2937bd0061dd0c232c43e2d79949f7fcc9f0015f4f":
        "fcb48e85580025b1c534068fcb17b2cdf7aa29e2cc33f8b3b39f3066756592d4",
    "960a5be0cc8a7e24e07bf7a2a50f4426dae5ac44a266e4789549438dfa0ded48":
        "d1307cd9ac2383fac046bfcfdf84b38b1153b3a214e50bb3b6736e33f3b96811",
    "c35132344fd5a707878f5169a20e00206c4e1bdb7e1514df09ddb04dd8d1aab6":
        "7ad55284adfb9a2635390f9d466a57be7ed6820809ac3df8df21367573a1dd53",
    "accc2e6cf25f68a9a93c6f31093f119dc137154a95ecd30ff64b4bf6c7e494a8":
        "122560cb62c05207068af875dbf1d0397d7c41c3e289a7c56a333d1e00633a80",
    "6b3188505c615104e9e4ac5319a5f4911b770d964596adc7dc4a2b17753fe16d":
        "2575757b0a9e7360cea8aa82e9da2df4bb6d9f6b9fc156d4536519b572550c9b",
    "d13a861bc8a3e71d0f9384942586219f54f25412bb9acf3e85278d73c35c0667":
        "bced9c71a78b79bc12c925af5bf219d2906d8195a098d749956c09fb13dff043",
    "8900d00cdb584d335dcb0aecc94fca4491ff05e38965964f0e565d2206d562a0":
        "69b484a436b8aea12bcd61bc63144577d50141c010aed61d2d9f04dca59ac69b",
    "820c68cd00d42decbf0262a388484c2813cc16f95c9499976ef9aabce1e98338":
        "f68030a7d9f06538165df451a67f32457e7d50d2170de23f9b605c4e1cd31368",
    "cb42ce5bd793825efd9a7c73cebaac8b5c57faa0154b7a9f5faf1099c723e876":
        "1140965972f7bde5251f9fb7dcd3d4f931c97b55c00e0c96411ff08ac025d50e",
    "1b8733c5e581d0344e2f4e5a9323c85c6990ade07a341fbd7941c347fed4ce89":
        "0068ecb2914cea4d7f4f7f0260001f8a498c267285b1286322366c52e6ded9c2",
    "265044e2c0c125f8abc78daf80ba8dfa84548d95105c59bf3679f10e7173708b":
        "489718d20e9c6f170889560c714cee0b8adf945834a626cadacb40fe4df290ad",
    "b9996c8881818077a08de0fcd9efcd124b4f7b640a81c3cc290b4c6d48d28476":
        "2c9e9b050985062a198be396b16b56dc182d984f3e9f9bc1f5a10add637e7a39",
    "7ed6851af8809daa5f5b09486d28cf1b2760ae649a21f43533434a180d69c0e1":
        "fa65a303ca7cefe89c64a59979f4240deef136d3028290816290a5e47259cd84",
    "fb117dc707a45efcb9619f3236d0c275977b764cb82d9e2fbd82de8635601f3c":
        "68fa01d152a36daafce1c2ab392e3b80f1d6c18f6211d6eb8fe8dc39e401a0d7",
    "ccb2e3c11a39e8997b71edbe2bf0946316c53016838a674a9b8c69bb40a91392":
        "c19233d4f6763b68d5e04df8350f27c4bb856b39d5d3fba5938442511147bf4a",
    "2cc1f8cddf0d0925fa738d9179640c634ec580cd6fd239de749409842ec9dae5":
        "3c892c6e43fc902b02594941b460359b2d0fec7468ca00f2941cf15300c1f8d1",
    "2a16b5be7123d2dbc83b0c2897dfea706cea540feedf076061f712e97fb3c91f":
        "9be9a93ebb602bb1ca3c42bd9c24c53f68755cdf51ae2a758f9ba521c9e36c2d",
}
MAPS = re.findall(r'pub const (\w+) = @import\("\1\.zig"\);', REGISTRY)
UNBAKED = ("battle_", "airspace", "neon")
MAPS = [name for name in MAPS if not name.startswith(UNBAKED)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def owned(name):
    folder = ROOT / "src/shared/maps"
    found, queue = set(), [folder / f"{name}.zig"]
    while queue:
        path = queue.pop()
        if path in found or path.name == "registry.zig" or not path.is_file():
            continue
        found.add(path)
        queue.extend(folder / rel for rel in re.findall(r'@import\("([\w/]+\.zig)"\)', path.read_text()))

    kits = {kit for path in found for kit in re.findall(r'"(\w+)/[^"]+\.glb"', path.read_text())}
    for kit in kits:
        found.update(p for p in (ROOT / "src/client/assets/props" / kit).rglob("*") if p.is_file() and ".pc." not in p.name)

    return found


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
        ("client", "alpinelift buildingfinish campgrove cover daysh flora frontier_circuit frontier_roadside "
                   "gfx groundbake lightbake matlib models occlude pbrmat propao propart raceside "
                   "racewoods render shadowbounds skyao skysh snowscape terrainlib track trackside undergrowth"),
        ("shared", "courtyard_layout floor geom jumppads map props race_route ramps terrain world"),
    ]:
        inputs.extend(f"src/{folder}/{name}.zig" for name in modules.split())

    everyone = MAPS or maps
    owners = {name: owned(name) | owned(name.removesuffix("_race")) for name in {*everyone, *maps}}
    claimed = set().union(*owners.values())
    own = {name: common.copy() for name in owners}
    for path in sorted({p for pattern in inputs for p in ROOT.glob(pattern) if p.is_file() and ".pc." not in p.name}):
        rel = path.relative_to(ROOT).as_posix()
        if "assets/" in rel and path.suffix in {".etc", ".md", ".txt"}:
            continue
        if rel.startswith("src/shared/maps/") and path.name.startswith(UNBAKED):
            continue
        entry = rel.encode() + b"\0" + digest(path).encode()
        for name in maps:
            if path not in claimed or path in owners[name]:
                own[name].update(entry)

    for name in maps:
        yield name, own[name].hexdigest()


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


def workers():
    return max(1, int(os.environ.get("LIGHTING_JOBS", 3)))


def generate(name, key):
    env = {k: v for k, v in os.environ.items() if not k.startswith("DF_")}
    env.setdefault("GAME_SLOTS", str(workers()))
    env.update(PYTHON=sys.executable, LIT_SIZE="1024", DF_PROBES="9", DF_PHONEMODELS="1")
    scratch = Path(os.environ.get("TMPDIR") or ROOT / ".zig-cache/lighting").resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        env.setdefault("XAUTHORITY", str(Path.home() / ".Xauthority"))
        env.update(BAKE_OUTPUT=tmp, TMPDIR=str(scratch),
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
    parser.add_argument("--keep", action="store_true", help="use the lighting at hand, even if it is old, and never bake")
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
        if args.keep:
            print("Using old baked light. Refresh it with: zig build lighting", flush=True)
            maps = [name for name in maps if (CACHE / name / "manifest.json").is_file()]
            missing = []
        elif args.check or os.environ.get("IRONFLARE_LIGHTING_READONLY") == "1":
            sys.exit("Run python3 tools/lighting.py on a Linux bake host or restore lighting-cache/")
    if missing:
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
                    with ThreadPoolExecutor(workers()) as pool:
                        for done in [pool.submit(generate, name, expected[name]) for name in missing]:
                            done.result()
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
