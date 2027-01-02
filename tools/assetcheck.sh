#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
zig=${ZIG:-zig}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

python3 "$root/tools/lighting.py" --check --output "$work/lighting"

lock=()

for candidate in "$root/tools/blenderlock.sh" "$HOME/projects/ironflare/tools/blenderlock.sh"; do
	if [ -x "$candidate" ]; then
		lock=(env NEED_MB=1500 "$candidate")
		break
	fi
done

"${lock[@]}" "$zig" build-exe -O ReleaseFast --dep shared -Mroot="$root/tools/mapaudit.zig" -Mshared="$root/src/shared/root.zig" --cache-dir "$HOME/.cache/dfassetcheck" -femit-bin="$work/mapaudit"

maps=$(sed -n '/^const all = struct {$/,/^};$/s/^ *pub const \([a-z0-9_]*\) = @import("\1\.zig");$/\1/p' "$root/src/shared/maps/registry.zig")

[ -n "$maps" ] || { echo "assetcheck: no maps in registry.zig" >&2; exit 1; }

for map in $maps; do
	"${lock[@]}" "$work/mapaudit" "$map" --kinds 2>"$work/$map.kinds" || { cat "$work/$map.kinds" >&2; exit 1; }
done

python3 -I - "$root" "$work" "$maps" "$@" <<'PY'
import hashlib
import json
import os
import posixpath
import re
import functools
import struct
import sys
import zipfile
import zlib
import io
import tarfile
import wave
import subprocess
import compression.zstd

root, work, maps = sys.argv[1], sys.argv[2], sys.argv[3].split()
targets = sys.argv[4:]
if targets:
    sys.path.insert(0, os.path.join(root, "tools"))
    import assetdeps
    assetdeps.ensure()

assets = os.path.join(root, "src", "client", "assets")
client = os.path.join(root, "src", "client")
need = {}
errors = []


def source(path):
    with open(os.path.join(client, path)) as f:
        return f.read()


def want(rel, why):
    need.setdefault(posixpath.normpath(rel), set()).add(why)


def asset_path(rel):
    baked = os.path.join(work, "lighting", rel)
    return baked if os.path.isfile(baked) else os.path.join(assets, rel)


def has(rel):
    path = asset_path(rel)

    return os.path.isfile(path) and os.path.getsize(path) > 0


def model(rel, why):
    want(rel, why)

    if not has(rel):
        return

    with open(os.path.join(assets, rel), "rb") as f:
        data = f.read()

    try:
        if rel.endswith(".glb"):
            if data[:4] != b"glTF" or struct.unpack_from("<I", data, 8)[0] != len(data):
                raise ValueError("bad header or truncated")

            doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
        else:
            doc = json.loads(data)
    except (ValueError, struct.error) as e:
        errors.append(f"broken {rel} ({why}): {e}")
        return

    if not doc.get("meshes"):
        errors.append(f"no meshes in {rel} ({why})")

    # samtruck.tankFinish reuses the RGB occlusion image as packed ORM.
    if rel in ("cars/battle_tank/hull.glb", "cars/battle_tank/turret.glb", "cars/t12/hull.glb", "cars/t12/turret.glb", "cars/abrams/hull.glb", "cars/predator/hull.glb", "cars/rover/hull.glb"):
        for material in doc.get("materials") or [{}]:
            ao = material.get("occlusionTexture", {})
            mr = material.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture", {})
            if "index" not in ao or ao.get("index") != mr.get("index") or ao.get("texCoord", 0) or mr.get("texCoord", 0):
                errors.append(f"{rel}: expected one packed occlusion/roughness/metalness texture on UV0")

    for item in doc.get("buffers", []) + doc.get("images", []):
        uri = item.get("uri", "")

        if uri and not uri.startswith("data:"):
            want(posixpath.join(posixpath.dirname(rel), uri.replace("%20", " ")), why)

    if rel.startswith("props/") and rel.endswith(".glb"):
        sidecar = rel[:-4] + ".ao"
        path = os.path.join(assets, sidecar)

        if os.path.isfile(path):
            want(sidecar, why)
            with open(path, "rb") as f:
                version = f.read(1)

            vertices = sum(
                doc["accessors"][prim["attributes"]["POSITION"]]["count"]
                for node in doc.get("nodes", []) if "mesh" in node
                for prim in doc["meshes"][node["mesh"]]["primitives"]
                if prim.get("mode", 4) == 4 and "POSITION" in prim["attributes"]
            )

            if version != b"\x02" or os.path.getsize(path) != vertices + 1:
                errors.append(f"invalid vertex AO {sidecar} ({why})")


# Follow the renderer's LOD tokens. Pixel thresholds are not mesh levels.
def prop(stem, name):
    model(stem + ".glb", name)
    plain = re.sub(r"\.(hd|ph)$", "", stem)
    if has(stem + ".lods"):
        want(stem + ".lods", name)
        with open(asset_path(stem + ".lods")) as f:
            tokens = iter(f.read().split())

        level = 0
        for token in tokens:
            if token in ("foliage", "mobile", "lean", "exact"):
                continue
            if token in ("impostor", "distant"):
                next(tokens, None)
                card = f"{stem}.{token}.glb"
                if not has(card):
                    card = f"{plain}.{token}.glb"
                model(card, name)
                continue
            if token == "chain":
                break

            level += 1
            if level > 5 and posixpath.basename(plain) not in {"tower", "apartment", "corner", "shop2", "shop3", "wide", "parlour"}:
                continue
            model(f"{stem}.lod{level}.glb", name)
    elif has(stem + ".lod1.glb"):
        errors.append(f"{stem}.lods missing but {stem}.lod1.glb exists ({name})")

    if has(stem + ".lod.glb"):
        model(stem + ".lod.glb", name)


baked = set(json.loads(subprocess.check_output([sys.executable, os.path.join(root, "tools/lighting.py"), "--list"])))
placed = 0
for name in maps:
    with open(os.path.join(work, name + ".kinds")) as f:
        kinds = [line.split(" ", 1)[1].strip() for line in f if line.startswith("KIND ")]

    # These maps build their scenery independently of the placed prop registry.
    if not kinds and name not in {"neon", "neon_race", "airspace"}:
        errors.append(f"no placed kinds listed for {name}")

    placed += len(kinds)
    for kind in kinds:
        stem = "props/" + kind.rsplit(".", 1)[0]
        variants = [stem + suffix for suffix in (".hd", ".ph") if has(stem + suffix + ".glb")]
        # Some Battle props only ship the two platform-specific models.
        if has(stem + ".glb") or len(variants) < 2:
            prop(stem, name)
        for variant in variants:
            prop(variant, name)
        if has(stem + ".occ"):
            want(stem + ".occ", name)

    if name in baked or name == "neon" or has(f"pvs/{name}.bin"):
        want(f"pvs/{name}.bin", name)

    if name in {"japan", "desert", "islands"} or has(f"pvs/{name}.props"):
        want(f"pvs/{name}.props", name)

    if name not in baked:
        continue

    # A package built from incomplete inputs can still pass a package CRC
    # comparison. Check the generated bakes and all referenced probes too.
    for suffix in ("ao.png", "sky.png", "probes"):
        want(f"tracks/{name}.{suffix}", name)
    stems = ["lit", "road_lit"] if name in {"desert_race", "forest_race"} else ["lit"]
    for stem in stems:
        want(f"textures/{name}_{stem}.etc", name)
        want(f"textures/{name}_{stem}.bin.zst", name)

    probes = f"tracks/{name}.probes"
    if has(probes):
        with open(asset_path(probes)) as f:
            positions = [line for line in f if line.strip()]
        if not positions:
            errors.append(f"{probes}: no reflection probes")
        for i in range(len(positions)):
            want(f"tracks/{name}.probe{i}.jpg", name)

# Airspace loads its own billboards outside the map's placed prop list.
# Check the runtime names independently of the packer's variant selection.
tree_list = re.search(r"const kinds = .*?\{([^}]+)\};", source("airtrees.zig"))
air_trees = re.findall(r'"(\w+)"', tree_list[1]) if tree_list else []
if not air_trees:
    errors.append("could not read the Airspace tree list from airtrees.zig")
air_models = {f"props/forest/{name}.impostor.glb" for name in air_trees}
air_skins = {f"props/forest/{name}.impostor.m1.etc" for name in air_trees}
for rel in sorted(air_models):
    model(rel, "airspace")
for rel in sorted(air_skins):
    want(rel, "airspace")

for rel in re.findall(r'"(props/neon/[\w.]+)"', source("neoncity.zig")):
    want(rel, "neon")

# These shared textures are bound by the renderer, outside the GLB files.
for folder, height in (("launcher", 256), ("strela", 512)):
    for sheet in ("finish", "relief"):
        rel = f"cars/{folder}/{sheet}.png"
        want(rel, "Battle vehicle materials")
        if has(rel):
            with open(asset_path(rel), "rb") as f:
                header = f.read(26)
            if header[16:26] != struct.pack(">IIBB", 512, height, 8, 2):
                errors.append(f"{rel}: expected a 512x{height} RGB8 material sheet")

for part in ("abrams/hull", "predator/hull", "rover/hull"):
    model(f"cars/{part}.glb", "Tank")

for tank in ("battle_tank", "t12"):
    for part in ("hull", "turret"):
        model(f"cars/{tank}/{part}.glb", "Tank")

fleet = source("fleet.zig")
heroes = re.findall(r'\.dir = "(\w+)".*?\.split = (true|false)', fleet)

for folder, split in heroes:
    model(f"cars/{folder}/body.glb", "vehicle")

    if split == "true":
        front = f"cars/{folder}/wheelF.glb"
        if has(front):
            model(front, "vehicle")
            model(f"cars/{folder}/wheelR.glb", "vehicle")
        else:
            model(f"cars/{folder}/wheel.glb", "vehicle")

    if has(f"cars/{folder}/wheelR.glb"):
        model(f"cars/{folder}/wheelR.glb", "vehicle")

crafts = re.findall(r'\.name = "[^"]+", \.dir = "(\w+)"', source("air.zig"))

for folder in crafts:
    model(f"air/{folder}/body.glb", "aircraft")

    if has(f"air/{folder}/gear.glb"):
        model(f"air/{folder}/gear.glb", "aircraft")

if not heroes or not crafts:
    errors.append("could not read vehicle lists from fleet.zig and air.zig")

gunart = source("gunart.zig")
guns = set(re.findall(r'\.file = "(\w+)"', gunart)) | set(re.findall(r'load(?:Glb)?\(dir, "(\w+)"\)', gunart))

for gun in sorted(guns):
    model(f"guns/{gun}.glb", "weapon")

    if gun.startswith("Racket_"):
        for level in (1, 2):
            model(f"guns/{gun}.lod{level}.glb", "racket")
        for suffix in ("", "n", "r"):
            want(f"guns/{gun}.m1{suffix}.etc", "racket")

    for extra in os.listdir(os.path.join(assets, "guns")):
        if re.fullmatch(re.escape(gun) + r"\.m\d+\.etc", extra):
            want("guns/" + extra, "weapon")

audio = source("audio.zig")
clips = re.search(r"pub const Clip = enum \{(.*?)\};", audio, re.S).group(1)
synthesized = {"horn", *re.findall(r"synthClip\(\.(\w+),", audio)}
# These clips are compiled into the client. Follow the actual switch cases
# so a loose sword sound such as sword_draw still needs its packaged OGG.
sword_samples = re.search(r'fn swordSample\(.*?\n\}', audio, re.S).group(0)
embedded = set(re.findall(r'\.(sword_\w+)\b', sword_samples))

for clip in re.findall(r"^\s*(\w+),", clips, re.M):
    if clip in synthesized:
        continue
    if clip in embedded:
        wav = os.path.join(client, "sworddata", "sfx", clip.removeprefix("sword_") + ".wav")
        try:
            with wave.open(wav, "rb") as stream:
                params = stream.getparams()
                if (params.nchannels, params.sampwidth, params.framerate) != (1, 2, 48000):
                    errors.append(f"expected mono 16-bit 48 kHz PCM in {wav}")
                if not params.nframes or len(stream.readframes(params.nframes)) != 2 * params.nframes:
                    errors.append(f"empty or truncated sound in {wav}")
        except (OSError, EOFError, wave.Error) as exc:
            errors.append(f"invalid embedded sound {wav}: {exc}")
        continue

    want(f"sounds/{'switch' if clip == 'swap' else clip}.ogg", "sound")

for path in os.listdir(client):
    if path.endswith(".zig"):
        for rel in re.findall(r'"((?:sounds|sky|textures|characters)/[\w.-]+\.\w+)"', source(path)):
            if rel.endswith(".glb"):
                model(rel, path)
            else:
                want(rel, path)

want("textures/ground.png", "ground")

for folder, _, files in os.walk(assets):
    for file in sorted(files):
        if not file.endswith(".glb"):
            continue

        path = os.path.join(folder, file)

        with open(path, "rb") as f:
            data = f.read()

        try:
            doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
        except (ValueError, struct.error) as e:
            errors.append(f"broken {os.path.relpath(path, assets)}: {e}")
            continue

        for mesh in doc.get("meshes", []):
            for prim in mesh["primitives"]:
                count = doc["accessors"][prim["attributes"]["POSITION"]]["count"]

                if "indices" in prim and count > 65536:
                    errors.append(f"{os.path.relpath(path, assets)}: {count} indexed vertices in one primitive, raylib truncates to 16 bit (tools/glbsplit.py)")

# A clean checkout can omit ETC files generated during Android staging.
# Match etcgen.plan's source checksum rule and require the actual APK entry.
missing_etc = {rel for rel in need if rel.endswith(".etc") and not has(rel)}
generated_etc = set()
if missing_etc:
    with open(os.path.join(root, "tools/etcgen.json")) as manifest:
        for recipe in json.load(manifest)["entries"]:
            rel = recipe["p"]
            if rel not in missing_etc or os.path.exists(os.path.join(assets, rel)):
                continue
            src = recipe["src"][0]
            if has(src):
                with open(os.path.join(assets, src), "rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() == recipe["s"]:
                        generated_etc.add(rel)

for rel, why in sorted(need.items()):
    if not has(rel) and rel not in generated_etc:
        errors.append(f"missing {rel} ({', '.join(sorted(why))})")

def crc(path):
    with open(path, "rb") as f:
        return zlib.crc32(f.read())


def unpacked_crc(path, data):
    if data[:4] in (b"IFV3", b"IFV4"):
        from PIL import Image
        with Image.open(io.BytesIO(data[4:]), formats=["AVIF"]) as image:
            image.load()
        return zlib.crc32(data)
    if path.endswith(".png"):
        from PIL import Image
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            image.verify()
        with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
            return zlib.crc32(image.convert("RGBA").tobytes(), zlib.crc32(data[16:29]))

    if not path.endswith(".glb") or data[:4] not in (b"DFI1", b"DFI2"):
        return zlib.crc32(data)

    padded = data[:4] == b"DFI2"
    padding_flag = 1 << 31

    def invalid():
        raise ValueError(f"{path}: invalid GLB geometry table")

    if len(data) < 28:
        invalid()

    version, size, json_size = struct.unpack_from("<III", data, 4)
    start = 28 + json_size

    if (version != 2 or not start <= size < len(data) or
            json_size % 4 or (len(data) - size) % 8 or
            data[16:20] != b"JSON" or data[start - 4:start] != b"BIN\0" or
            struct.unpack_from("<I", data, start - 8)[0] != size - start):
        invalid()

    restored = bytearray(data[:size])
    restored[:4] = b"glTF"
    end = start

    found_padding = False
    for offset, entry in struct.iter_unpack("<II", data[size:]):
        padding = bool(entry & padding_flag)
        count = entry & ~padding_flag
        stride = 8 if padding else 2
        if (padding and not padded or offset < end or offset % 2 or
                count < 128 or count > (size - offset) // stride):
            invalid()
        end = offset + stride * count

        if padding:
            if any(data[offset + 6 * count:end]):
                invalid()
            found_padding = True
            for i in range(count):
                src = offset + 6 * i
                dst = offset + 8 * i
                restored[dst:dst + 8] = data[src:src + 6] + b"\0\0"
            continue

        previous = 0
        for i in range(0, count, 512):
            n = min(512, count - i)
            block = offset + 2 * i
            for j in range(n):
                word = data[block + j] | (data[block + n + j] << 8)
                previous = (previous + ((word >> 1) ^ -(word & 1))) & 65535
                struct.pack_into("<H", restored, block + 2 * j, previous)

    if padded and not found_padding:
        invalid()

    return zlib.crc32(restored)


def packaged(read, names):
    sums = {}

    for name in names:
        data = read(name)

        if name.endswith(".tar.zst"):
            with tarfile.open(fileobj=io.BytesIO(compression.zstd.decompress(data))) as t:
                for m in t.getmembers():
                    if m.isfile():
                        path = name[: -len(".tar.zst")] + "/" + m.name
                        sums[path] = unpacked_crc(path, t.extractfile(m).read())
        elif name.endswith(".zst"):
            path = name[:-4]
            sums.setdefault(path, unpacked_crc(path, compression.zstd.decompress(data)))
        else:
            sums[name] = unpacked_crc(name, data)

    return sums


@functools.cache
def expected(platform):
    output = subprocess.check_output(
        [os.environ.get("ZIG", "zig"), "build", "-p", "zig-out", "-Daudit-assets=" + platform],
        cwd=root, text=True, env={**os.environ, "IRONFLARE_LIGHTING_READONLY": "1"},
    )
    paths = [line.removeprefix("audit-assets=") for line in output.splitlines() if line.startswith("audit-assets=")]
    if len(paths) != 1 or not os.path.isdir(os.path.join(paths[0], "props")):
        sys.exit(f"assetcheck: no {platform} reference assets from the build")
    out = paths[0]
    names = [os.path.relpath(os.path.join(d, f), out) for d, _, fs in os.walk(out) for f in fs]
    return packaged(lambda name: open(os.path.join(out, name), "rb").read(), names)


for target in targets:
    if target.endswith(".apk"):
        z = zipfile.ZipFile(target)
        names = [i.filename[len("assets/"):] for i in z.infolist() if i.filename.startswith("assets/")]
        sums = packaged(lambda name: z.read("assets/" + name), names)
        want_crc = expected("android")
        for rel in sorted(generated_etc - want_crc.keys()):
            errors.append(f"{target}: generation failed for {rel}")
    else:
        base = os.path.join(target, "share", "ironflare")
        names = [os.path.relpath(os.path.join(d, f), base) for d, _, fs in os.walk(base) for f in fs]
        sums = packaged(lambda name: open(os.path.join(base, name), "rb").read(), names)
        want_crc = expected("desktop")

    direct = air_models | air_skins if target.endswith(".apk") else air_models
    for rel in sorted(direct - sums.keys()):
        errors.append(f"{target}: missing Airspace billboard asset {rel}")

    for rel, checksum in sorted(want_crc.items()):
        got = sums.get(rel)

        if got is None:
            errors.append(f"{target}: missing {rel}")
        elif got != checksum:
            errors.append(f"{target}: stale {rel}")

for e in errors:
    print("assetcheck:", e)

print(f"assetcheck: {len(maps)} maps, {placed} placed kinds, {len(need)} files, {len(targets)} packages, {len(errors)} problems")
sys.exit(1 if errors else 0)
PY
