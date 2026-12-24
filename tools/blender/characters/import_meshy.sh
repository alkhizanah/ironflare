#!/bin/sh
set -e
if [ $# -lt 2 ]; then
	echo "usage: import_meshy.sh <input.glb> <name> [\"Display name\" \"Theatre\"]" >&2
	echo "  env: TRIS (LOD0 budget, 5000), TEX (base colour size, 1024), INSTALL=1 copies into src/client/assets/characters, WORK, NECK_GAP" >&2
	exit 2
fi
input=$(realpath "$1")
name=$2
label=${3:-}
theatre=${4:-}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
chars=$repo/src/client/assets/characters
work=${WORK:-$HOME/.cache/df-patches/import/$name}
out=$work/out
review=${REVIEW:-$HOME/review}
mkdir -p "$work" "$review"

TRIS=${TRIS:-5000} READY=${READY:-1} WELD=${WELD:-1} BRIDGE_ROUNDS=${BRIDGE_ROUNDS:-0} CULL=${CULL:-0} SHOTS=0 INSTALL=0 WORK=$work "$here/../pipeline/make_asset.sh" --class character "$name" "$input"
PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib} python3 "$here/lods/downsize.py" "$out" "$name" "${TEX:-1024}"
python3 "$here/lods/chartlod.py" "$out" "$name"
POSES=1 env PATH=/usr/bin:/bin nice -n 10 "${BLENDER:-/usr/bin/blender}" -b --factory-startup --python-exit-code 1 --python "$here/lods/char_lods.py" -- "$chars/soldier.glb" "$out" "$name" "$work/render" | grep -E "^RENDERED"
PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib} python3 "$here/lods/card_pack.py" "$work/render" "$out" "$name"
python3 "$here/lods/pose_sheet.py" "$work/render" "$review/import-$name-poses.png" "$name"

if [ "${INSTALL:-0}" = 1 ]; then
	cp "$out"/* "$chars/"
	echo "installed into $chars"

	if [ -n "$label" ]; then
		python3 "$here/register.py" "$repo" "$name" "$label" "${theatre:-$label}"
	fi
fi

echo "outputs: $out"
echo "pose sheet: $review/import-$name-poses.png"
