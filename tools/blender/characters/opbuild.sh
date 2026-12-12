#!/usr/bin/env bash
set -euo pipefail
name=$1
shift
stage=${STAGE:-all}
cd "$(dirname "$0")/../../.."
root=${CHARROOT:-/home/siduck/ssd/battle/chars/build}
dir=$root/$name
mkdir -p "$dir/work" "$dir/model" "$dir/new"
blender() {
	local rc=75

	while [ "$rc" = 75 ]; do
		rc=0
		env PATH=/usr/bin:/bin nice -n 15 tools/blenderlock.sh blender -b --factory-startup -t "${THREADS:-4}" --python-exit-code 1 "$@" || rc=$?
		[ "$rc" != 75 ] || sleep 20
	done

	return "$rc"
}

if [ "$stage" = all ] || [ "$stage" = build ]; then
	blender --python "tools/blender/characters/${name}_build.py" >"$dir/build.log" 2>&1 || {
		grep -B30 -E "Error|Traceback" "$dir/build.log" | tail -40
		exit 1
	}
	grep -E "TRIS|LOD " "$dir/build.log"
	python3 - "$dir/work/review" "${TAG:-a}" <<'PY'
import sys
from PIL import Image

d, tag = sys.argv[1:]
ims = [Image.open(f"{d}/{tag}_{n}.png").convert("RGB") for n in ("front", "ref", "side", "back", "q")]
c = Image.new("RGB", (2800, 1000))

for i, im in enumerate(ims):
    c.paste(im, (i * 560, 0))

c.save(f"{d}/../sheet.png")
PY
fi

if [ "$stage" = all ] || [ "$stage" = ao ]; then
	SRC="$dir/model/$name.glb" WORK="$dir/work" blender --python tools/blender/characters/swat_ao.py >"$dir/ao.log" 2>&1 || {
		tail -30 "$dir/ao.log"
		exit 1
	}
	grep BAKED "$dir/ao.log"
fi

if [ "$stage" = all ] || [ "$stage" = paint ]; then
	nice -n 15 python3 "tools/blender/characters/${name}_paint.py" "$@" 2>&1 | tail -12
fi
