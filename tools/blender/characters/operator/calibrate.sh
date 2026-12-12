#!/bin/sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
export CHARROOT=${CHARROOT:-$HOME/.cache/df-patches/operator/chars}
G=$CHARROOT/operator
step() {
	python3 "$here/project.py" | grep -E "PROJECTED|CALIB" | tr '\n' ' '
	echo
	(cd "$here/.." && python3 operator_paint.py pack "$G/new/operator_projected.png" | tail -1)
	env PATH=/usr/bin:/bin nice -n 15 blender -b --factory-startup -t 4 --python "$here/flatrender.py" -- "$G/new/operator.glb" "$G/flat" flat 2>&1 | grep -E "FLAT|rror"
}
rm -f "$G/work/calib.json"
step
python3 "$here/calib.py" "$G/flat/flat_front.png" "$G/work/calib.json" > "$G/work/calib_before.md"
cat "$G/work/calib_before.md"
step
python3 "$here/calib.py" "$G/flat/flat_front.png" "$G/work/calib_after.json" > "$G/work/calib_after.md"
cat "$G/work/calib_after.md"
