#!/usr/bin/env bash
set -eu

if [ $# -lt 1 ]; then
	echo "usage: tools/bake.sh <map> [prefix]" >&2
	exit 1
fi

root=$(cd "$(dirname "$0")/.." && pwd)
map=$1
prefix=$(cd "${2:-${BAKE_PREFIX:-$root/zig-out}}" && pwd)
work=$root/zig-out/bake/$map
dest=$root/src/client/assets/tracks

rm -rf "$work"
mkdir -p "$work"

env DISPLAY="${DISPLAY:-:1}" DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=640x360 DF_MAP="$map" DF_NOHUD=1 DF_LINEUP= \
	DF_LIGHTBAKE="$work" DF_PROBEBAKE="$work" \
	nice -n 19 env GAME_SLOTS="${GAME_SLOTS:-3}" "$root/tools/gamelock.sh" timeout 900 "$prefix/bin/ironflare" >"$work/bake.log" 2>&1 || true

if [ ! -f "$work/$map.ao.png" ]; then
	echo "$map: no ao written, see $work/bake.log" >&2
	exit 1
fi

cp "$work/$map.ao.png" "$dest/$map.ao.png"
[ -f "$work/$map.sky.png" ] && cp "$work/$map.sky.png" "$dest/$map.sky.png"

mkdir -p "$work/propao" "$work/exit"
env DISPLAY="${DISPLAY:-:1}" DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=640x360 DF_MAP="$map" DF_NOHUD=1 DF_LINEUP= \
	DF_PROPAO="$work/propao" DF_PROBEBAKE="$work/exit" \
	nice -n 19 env GAME_SLOTS="${GAME_SLOTS:-3}" "$root/tools/gamelock.sh" timeout 900 "$prefix/bin/ironflare" >"$work/propao.log" 2>&1 || true

for f in "$work"/propao/*.ao; do
	[ -f "$f" ] || continue
	name=$(basename "$f")
	kit=${name%%.*}
	target=$root/src/client/assets/props/$kit/${name#*.}

	[ -f "${target%.ao}.glb" ] || continue
	if [ -f "$target" ] && [ "$(wc -c < "$target")" = "$(wc -c < "$f")" ] && cmp -s -n 1 "$target" "$f"; then
		continue
	fi
	cp "$f" "$target"
	echo "$map: refreshed vertex AO $kit/${name#*.}"
done

if [ -f "$work/$map.probes" ]; then
	python3 -I "$root/tools/bake_stitch.py" "$work" "$map" "$dest"
fi

if [ -d "$prefix/share/ironflare/tracks" ]; then
	cp "$dest/$map".ao.png "$dest/$map".sky.png "$dest/$map".probe* "$prefix/share/ironflare/tracks/" 2>/dev/null || true
fi

du -ch "$dest/$map".ao.png "$dest/$map".sky.png "$dest/$map".probe* 2>/dev/null | tail -1 | sed "s/^/$map baked: /"
