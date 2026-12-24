#!/usr/bin/env bash
set -eu
src=${DRONES_DIR:-$HOME/Downloads/drones}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)
work=${DRONE_WORK:-$repo/zig-out/drone-work}
export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}

declare -A uid=([heavy]=c75dea6e3ae441ac87f292efb17f5bae [lite]=370fa7dd443c409789c9b0a2794a61ac [kamikaze]=87f5bbb5b08641b782bc084ddd4082a7)

for key in "${@:-heavy lite}"; do
	for k in $key; do
		out=$work/$k
		dest=$repo/src/client/assets/cars/drone_$k
		rm -rf "$out"
		nice -n 19 "$repo/tools/blenderlock.sh" blender -b --factory-startup -P "$here/dronebake.py" -- "$k" "$src" "$out" 2>&1 | grep -E "^(NORMALISE|PROPFACES|HUBS|EXPORT|DONE|SOURCE|SURFACE)|Traceback|Error:" || true
		[ -f "$out/body.glb" ] || { echo "bake failed for $k" >&2; exit 1; }
		rm -rf "$dest"
		mkdir -p "$dest"
		cp "$out"/{body.glb,body.lod1.glb,body.lod2.glb,rotors.glb,rotors.txt} "$dest/"
		cp "$src/${uid[$k]}/license.txt" "$dest/license.txt"
		ETC_NORMALS=1 python3 "$repo/tools/etcpack.py" "$dest/body.glb"
		python3 "$repo/tools/etcpack.py" "$dest/rotors.glb"

		if [ "${FAITHFUL:-1}" = 0 ]; then
			cp "$out"/{body.nrm.png,body.mat.png} "$dest/"
			python3 "$here/pbrpack.py" "$dest"/body.{nrm,mat}.png
		fi
		du -sh "$dest"
	done
done
