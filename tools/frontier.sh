#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
props=$root/src/client/assets/props/frontier
cache=$root/.zig-cache/frontier
lib=${MESHOPT_LIB:-$HOME/.cache/battle/libmeshopt.so}
raw=$(mktemp -d "${TMPDIR:-/tmp}/ironflare-frontier.XXXXXX")
trap 'rm -rf "$raw"' EXIT

mkdir -p "$cache" "$props"
env PATH=/usr/bin:/bin INFO="$cache" OUT="$raw" ONLY="${ONLY:-}" blender -b --factory-startup --python-exit-code 1 --python "$root/tools/blender/frontier/fr_build.py" 2>&1 | grep -E "^(BUILT|TOTAL)|Error|Traceback"
[ -f "$lib" ] || "$root/tools/meshlod.sh" "$raw/" >/dev/null
MESHOPT_LIB="$lib" python3 "$root/tools/blender/frontier/fr_lods.py" "$raw"
python3 "$root/tools/blender/frontier/finish.py" "$raw" "$props" "$root/src/client/assets/textures"
for model in "$raw"/*.glb; do
    name=$(basename "$model" .glb)
    [[ "$name" == *.lod* ]] && continue
    for level in lod1.glb lod2.glb lods; do
        [ -f "$raw/$name.$level" ] || rm -f "$props/$name.$level"
    done
    [ ! -f "$raw/$name.lods" ] || cp "$raw/$name.lods" "$props/"
done
python3 "$root/tools/blender/frontier/ground.py"
du -sh "$props"
