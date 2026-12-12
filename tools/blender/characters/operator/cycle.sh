#!/bin/sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
export CHARROOT=${CHARROOT:-$HOME/.cache/df-patches/operator/chars}
G=$CHARROOT/operator
O=${OUTPREFIX:-$HOME/.cache/df-patches/operator/out}
tag=$1
"$here/build.sh" build ao paint gate
env PATH=/usr/bin:/bin nice -n 15 blender -b --factory-startup -t 4 --python "$here/dump_posed.py" -- "$G/model/operator.glb" "$G/work/posed.npz" 2>&1 | grep DUMP
python3 "$here/project.py"
(cd "$here/.." && python3 operator_paint.py pack "$G/new/operator_projected.png" | tail -1)
env PATH=/usr/bin:/bin nice -n 15 blender -b --factory-startup -t 4 --python "$here/posed.py" -- "$G/new/operator.glb" "$G/posed.glb" 2>&1 | grep POSED
"$here/install.sh" "$O/share/ironflare/characters"
S=$HOME/.cache/df-patches/operator/neutral/$tag
MAPS="${MAPS:-forest}" "$here/neutral.sh" "$O" "$S" "$G/posed.glb" ${VIEWSET:-front:0 q:-0.6}
python3 "$here/neutral_cut.py" "$S" "$(echo ${VIEWSET:-front:0 q:-0.6} | tr ' ' '\n' | cut -d: -f1 | paste -sd,)" "$(echo ${MAPS:-forest} | tr ' ' ',')"
