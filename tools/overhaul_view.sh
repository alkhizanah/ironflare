#!/usr/bin/env bash
set -u

if [ $# -lt 4 ]; then
	echo "usage: tools/overhaul_view.sh <prefix> <map> <out.png> <x,y,z,yaw,pitch> [extra env...]" >&2
	exit 1
fi

root=$(cd "$(dirname "$0")/.." && pwd)
prefix=$(cd "$1" && pwd)
map=$2
out=$(realpath -m "$3")
cam=$4
shift 4

mkdir -p "$(dirname "$out")"
cd "$prefix"

env DISPLAY=:1 DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN="${SHOT_SIZE:-1600x900}" DF_MAP="$map" DF_NOHUD=1 DF_LINEUP= \
	DF_HOLDCAM=1 DF_CAM="$cam" DF_STEP=0.016666667 DF_SHOTAT="${SHOT_AT:-30}" DF_SHOT="$out" "$@" \
	GAME_SLOTS=6 nice -n 19 "$root/tools/gamelock.sh" timeout 240 "$prefix/bin/ironflare" >/dev/null 2>&1

[ -f "$out" ] && echo "$out"
