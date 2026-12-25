#!/bin/sh
set -eu
repo=$(cd "$(dirname "$0")/../.." && pwd)
export PYTHONPATH=${PYLIB:-$HOME/.cache/battle/pylib}
cars=$repo/src/client/assets/cars

for kind in ship_patrol ship_frigate; do
	nice -n 19 python3 -I -c 'import sys, runpy; sys.path[:0] = [sys.argv[1], sys.argv[2]]; sys.argv = sys.argv[3:]; runpy.run_path(sys.argv[0], run_name="__main__")' "$PYTHONPATH" "$repo/tools/cars" "$repo/tools/cars/strike.py" "$kind" --config "$repo/tools/cars/ships.json" >/dev/null
	rm -f "$cars/$kind"/*.etc
done

python3 -I -c "import sys, runpy; sys.path.insert(0, sys.argv[1]); sys.argv = sys.argv[2:]; runpy.run_path(sys.argv[0])" "$PYTHONPATH" "$repo/tools/cars/ships.py" "$cars"

for glb in "$cars"/ship_patrol/body.glb "$cars"/ship_frigate/body.glb; do
	nice -n 19 python3 "$repo/tools/blender/guns/gunpack.py" --etc "$glb" >/dev/null
	ETC_MAX=1024 nice -n 19 python3 "$repo/tools/etcpack.py" "$glb" >/dev/null
done

du -sb "$cars"/ship_patrol "$cars"/ship_frigate
