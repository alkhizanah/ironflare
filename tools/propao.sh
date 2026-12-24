#!/usr/bin/env bash
set -eu

map=$1
prefix=$(realpath "${2:-zig-out}")
out=$(mktemp -d)

trap 'rm -rf "$out"' EXIT

(cd "$out" && DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=640x360 DF_MAP="$map" DF_SHOT=propao.png DF_PROPAO="$out" \
    /home/siduck/projects/ironflare/tools/gamelock.sh nice -n 19 "$prefix/bin/ironflare" > /dev/null 2>&1) || true

for f in "$out"/*.ao; do
    [ -e "$f" ] || continue

    name=$(basename "$f")
    kit=${name%%.*}
    dest=src/client/assets/props/$kit

    if [ -d "$dest" ]; then cp "$f" "$dest/${name#*.}"; fi
done

if [ "$map" = islands ] && ls "$out"/islands.*.ao > /dev/null 2>&1; then
    PYTHONPATH=$(ls -d .zig-cache/asset-python/cpython-*/ | head -1) python3 tools/blender/islandkit/open_shade.py src/client/assets/props/islands
fi

echo "$(ls "$out"/*.ao 2>/dev/null | wc -l) files baked for $map"
