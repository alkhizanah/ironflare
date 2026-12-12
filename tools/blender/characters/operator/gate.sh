#!/bin/sh
glb=$1
out=$2
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
env PATH=/usr/bin:/bin nice -n 15 blender -b --factory-startup -t 4 --python-exit-code 1 --python "$here/silhouette.py" -- "$glb" "$out" "${GATE:-$here/gate.json}" 2>&1 | grep -E "SIL|NO BONE|Error"
python3 "$here/compare.py" "$here/ref" "$out" "$out" front,back,left,right
python3 "$here/headgate.py" "$here/ref" "$out"
