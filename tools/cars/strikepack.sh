#!/bin/sh
set -eu
repo=$(cd "$(dirname "$0")/../.." && pwd)
export PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib}

for name in "$@"; do
	dest=$repo/src/client/assets/cars/$name
	nice -n 19 python3 -I "$repo/tools/cars/strike.py" "$name" >/dev/null
	rm -f "$dest"/*.etc

	for glb in "$dest"/body.glb "$dest"/turret.glb "$dest"/gun.glb; do
		[ -f "$glb" ] || continue
		nice -n 19 python3 "$repo/tools/blender/guns/gunpack.py" --etc "$glb" >/dev/null
		ETC_MAX=1024 ETC_NORMALS=1 nice -n 19 python3 "$repo/tools/etcpack.py" "$glb" >/dev/null
	done

	echo "$name $(du -sh "$dest" | cut -f1)"
done
