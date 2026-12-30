#!/usr/bin/env bash
set -eu

lighting=0
if [ "${!#}" = --lighting ]; then
	lighting=1
	set -- "${@:1:$#-1}"
fi

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
	echo "usage: tools/bake.sh <map> [prefix] [--lighting]" >&2
	exit 1
fi

root=$(cd "$(dirname "$0")/.." && pwd)
map=$1
prefix=$(cd "${2:-${BAKE_PREFIX:-$root/zig-out}}" && pwd)
work=$(mktemp -d "${TMPDIR:-$HOME/ssd/tmp}/ironflare-light.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
dest=${BAKE_OUTPUT:-$prefix/bake}/tracks

mkdir -p "$work/tracks" "$dest"

env DISPLAY="${DISPLAY:-:1}" DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=640x360 DF_MAP="$map" DF_NOHUD=1 DF_LINEUP= \
	DF_TOD=midday DF_NOPROBE=1 DF_LIGHTBAKE="$work" DF_PROBEBAKE="$work" \
	nice -n 19 env GAME_SLOTS="${GAME_SLOTS:-3}" "$root/tools/gamelock.sh" timeout "${BAKE_TIMEOUT:-7200}" env HOME="${BAKE_OUTPUT:-$HOME}" "$prefix/bin/ironflare" >"$work/bake.log" 2>&1 || true

for file in ao.png sky.png probes; do
	if [ ! -s "$work/$map.$file" ]; then
		echo "$map: missing $file from lighting bake" >&2
		tail -20 "$work/bake.log" >&2
		exit 1
	fi
done

# Stitch every face before replacing any of the packaged maps.
cp "$work/$map".{ao,sky}.png "$work/tracks/"
"${PYTHON:-python3}" "$root/tools/bake_stitch.py" "$work" "$map" "$work/tracks"

# Only the full art rebuild should rewrite the shared mesh AO sidecars.
if [ "$lighting" = 0 ]; then
	mkdir -p "$work/propao" "$work/exit"
	env DISPLAY="${DISPLAY:-:1}" DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=640x360 DF_MAP="$map" DF_NOHUD=1 DF_LINEUP= \
		DF_PROPAO="$work/propao" DF_PROBEBAKE="$work/exit" \
		nice -n 19 env GAME_SLOTS="${GAME_SLOTS:-3}" "$root/tools/gamelock.sh" timeout "${BAKE_TIMEOUT:-7200}" env HOME="${BAKE_OUTPUT:-$HOME}" "$prefix/bin/ironflare" >"$work/propao.log" 2>&1 || true

	for f in "$work"/propao/*.ao; do
		[ -f "$f" ] || continue
		name=$(basename "$f")
		kit=${name%%.*}
		target=$root/src/client/assets/props/$kit/${name#*.}

		[ -f "${target%.ao}.glb" ] || continue
		# A reshaped mesh can keep its vertex count and the same AO version byte.
		if cmp -s "$target" "$f"; then
			continue
		fi
		cp "$f" "$target"
		echo "$map: refreshed vertex AO $kit/${name#*.}"
	done
fi

# The ground pass loads AO and the directional light volume from the
# desktop install. Refresh those inputs before rendering the ground.
if [ -d "$prefix/share/ironflare/tracks" ]; then
	cp "$work/tracks/"* "$prefix/share/ironflare/tracks/"
elif [ "$lighting" = 1 ]; then
	echo "Missing installed tracks in $prefix" >&2
	exit 1
fi
if [ "$lighting" = 1 ]; then
	PREFIX="$prefix" "$root/tools/rebake.sh" "$map"
fi
cp "$work/tracks/"* "$dest/"

du -ch "$dest/$map".ao.png "$dest/$map".sky.png "$dest/$map".probe* 2>/dev/null | tail -1 | sed "s/^/$map baked: /"
