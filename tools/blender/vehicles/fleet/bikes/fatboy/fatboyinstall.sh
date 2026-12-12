#!/usr/bin/env bash
set -eu
work=$1
dest=$2
src=${FATBOY_DIR:-$HOME/ai/models/picks/bikes/10-harley-davidson-fatboy-1990/src}
gltfpack=${GLTFPACK:-$HOME/.cache/df-patches/tools/gltfpack/gltfpack}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)

"$gltfpack" -i "$work/lodsrc.glb" -o "$work/body.lod1.glb" -noq -kv -sv -si 0.35 -se 0.05 -sp -v | grep "^output: .*triangles" || true
"$gltfpack" -i "$work/lodsrc.glb" -o "$work/body.lod2.glb" -noq -kv -sv -si 0.12 -se 0.3 -sp -v | grep "^output: .*triangles" || true
rm -rf "$dest"
mkdir -p "$dest"
cp "$work"/{body,wheelF,wheelR,fork,body.lod1,body.lod2}.glb "$work"/body.{nrm,mat}.png "$dest/"
cp "$src/license.txt" "$dest/license.txt"
export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}
export ETC_MAX=2048
python3 "$repo/tools/etcpack.py" "$dest"
python3 "$here/pbrpack.py" "$dest"/body.{nrm,mat}.png
python3 "$here/bikefix.py" "$dest"
du -sh "$dest"
