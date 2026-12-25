#!/bin/sh
set -eu
repo=$(cd "$(dirname "$0")/../.." && pwd)
export PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib}
dest=$repo/src/client/assets/cars/samtruck

nice -n 19 python3 -I "$repo/tools/cars/strike.py" samtruck --config "$repo/tools/cars/samtruck.json" >/dev/null
rm -f "$dest"/*.etc
python3 -I "$repo/tools/cars/samtruck.py" "$dest"

for glb in "$dest"/body.glb "$dest"/wheel.glb; do
	nice -n 19 python3 "$repo/tools/blender/guns/gunpack.py" --etc "$glb" >/dev/null
	ETC_MAX=1024 nice -n 19 python3 "$repo/tools/etcpack.py" "$glb" >/dev/null
done

du -sh "$dest"
python3 -I "$repo/tools/cars/dropmip.py" "$dest"/wheel.m1.etc 512
python3 -I "$repo/tools/cars/dropmip.py" "$dest"/body.m2.etc 64
python3 -I "$repo/tools/cars/dropmip.py" "$dest"/body.m1.etc 512
