#!/usr/bin/env bash
set -eu
work=$1
dest=$2
gltfpack=${GLTFPACK:-$HOME/.cache/df-patches/tools/gltfpack/gltfpack}
lod1=${LOD1:-"-si 0.35 -se 0.05 -sp"}
lod2=${LOD2:-"-si 0.12 -se 0.3 -sp"}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)

"$gltfpack" -i "$work/lodsrc.glb" -o "$work/body.lod1.glb" -noq -kv -sv $lod1 -v | grep "^output: .*triangles"
"$gltfpack" -i "$work/lodsrc.glb" -o "$work/body.lod2.glb" -noq -kv -sv $lod2 -v | grep "^output: .*triangles"
rm -rf "$dest"
mkdir -p "$dest"
cp "$work"/{body,wheelF,wheelR,body.lod1,body.lod2}.glb "$work"/body.{nrm,mat}.png "$dest/"
export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}
ETC_MAX=1024 python3 "$repo/tools/etcpack.py" "$dest"
python3 "$here/pbrpack.py" "$dest"/body.{nrm,mat}.png
python3 "$here/bikefix.py" "$dest"
du -sh "$dest"
