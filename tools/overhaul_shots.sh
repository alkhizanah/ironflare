#!/usr/bin/env bash
set -u

root=$(cd "$(dirname "$0")/.." && pwd)
out=$1
shift
maps=("$@")
times=${SHOT_TIMES:-"9 22 38"}
prefix=${SHOT_PREFIX:-$root/zig-out}

mkdir -p "$out"

shoot() {
	local map=$1 at=$2

	env DISPLAY=:1 DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN=1600x900 DF_MAP="$map" DF_NOHUD=1 \
		DF_RACE_AUTO=1 DF_NITRO= DF_STEP=0.016666667 DF_SHOTSIM="$at" DF_SHOT="$out/${map}_$at.png" \
		nice -n 19 env GAME_SLOTS=6 "$root/tools/gamelock.sh" timeout 240 "$prefix/bin/ironflare" 2>&1 |
		grep -E "track chunks|selfcheck|^frame draws" | sed "s/^/$map $at /"
}

cd "$prefix"

for map in "${maps[@]}"; do
	for at in $times; do
		shoot "$map" "$at" &
	done

	wait
done
