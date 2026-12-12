#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
name=${1:-main}
snap=$root/zig-out/snap/$name
prefix=$root/zig-out
[ "$name" = main ] || prefix=$root/zig-out/agents/$name
mkdir -p "$snap"
rsync -a --delete --exclude zig-out --exclude .zig-cache --exclude .git --exclude 'tools/blender' --exclude 'src/client/assets' "$root/" "$snap/"
ln -sfn "$root/src/client/assets" "$snap/src/client/assets"

for map in desert islands alpine construction japan forest lab; do
	for file in "src/shared/maps/$map.zig" "src/shared/maps/${map}_kit.zig"; do
		git -C "$root" cat-file -e "HEAD:$file" 2>/dev/null && git -C "$root" show "HEAD:$file" >"$snap/$file"
	done
done

cd "$snap"
nice -n 19 zig build -Drelease -p "$prefix" --cache-dir "$root/.zig-cache"
