#!/bin/sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
src=$1
weights=$2
ref=$4
hands=$5
work=${3:-$HOME/.cache/df-patches/swat3/work}
base=${src%.fbx}
blender() {
	env PATH=/usr/bin:/bin nice -n 15 /usr/bin/blender -b --factory-startup --python-exit-code 1 "$@"
}
blender --python "$here/rig.py" -- "$src" "$weights" "$work/rig" | grep -E "RIGGED|STRETCHED|FALLBACK"
blender --python "$here/build.py" -- "$work/rig/rigged.blend" "$work/out" | grep -E "TRIS|LOD"
python3 "$here/pack.py" "$base.png" "${base}_normal.png" "$work/out" "$work/new" "$ref" "$hands"
