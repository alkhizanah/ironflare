#!/usr/bin/env bash
set -eu
work=$1
dest=$2
src=${ZEROUNO_DIR:-$HOME/ai/models/picks/cars/05-italdesign-zerouno-2017-www-veca/src}
gltfpack=${GLTFPACK:-$HOME/.cache/df-patches/tools/gltfpack/gltfpack}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)

rm -rf "$dest"
mkdir -p "$dest"
cp "$work"/{body,wheel,wheelR}.{nrm,mat}.png "$dest/"
cp "$src/license.txt" "$dest/license.txt"

for part in body body.lod1 body.lod2 body.lod3 wheel wheelR; do
	"$gltfpack" -i "$work/$part.glb" -o "$dest/$part.glb" -noq -kn -km -kv -v | grep "^output: .*triangles"
done

export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}
python3 "$repo/tools/etcpack.py" "$dest"
python3 "$here/pbrpack.py" "$dest"/{body,wheel,wheelR}.{nrm,mat}.png
du -sh "$dest"
