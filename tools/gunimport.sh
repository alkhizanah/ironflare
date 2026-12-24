#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
src=$1
out=$2
shift 2
lib="$HOME/.cache/battle/libmeshopt.so"
raw="$out/raw"
mkdir -p "$raw"

for gid in "$@"; do
	env PATH=/usr/bin:/bin nice -n 19 blender -b --factory-startup --python "$root/tools/blender/guns/gunimport.py" -- "$src" "$raw" "$gid" 2>&1 | grep -E "^IMPORT|Error|Traceback" || true
	file=$(python3 -I -c "import sys; sys.path.insert(0, '$root/tools/blender/guns'); import gunspec; print(gunspec.GUNS['$gid']['file'])")
	[ -f "$raw/$file.glb" ] || { echo "FAIL $gid $file"; continue; }
	PYTHONPATH="$HOME/.cache/battle/pylib" nice -n 19 python3 "$root/tools/blender/guns/gunpack.py" "$raw/$file.glb" "$out/$file.glb"
	MESHOPT_LIB="$lib" nice -n 19 python3 -I "$root/tools/meshlod/gunnear.py" "$out/$file.glb"
	NEAR_TARGET=12000 NEAR_SUFFIX=vm12 MESHOPT_LIB="$lib" nice -n 19 python3 -I "$root/tools/meshlod/gunnear.py" "$out/$file.glb"
	MESHOPT_LIB="$lib" nice -n 19 python3 -I "$root/tools/meshlod/gunlod.py" "$raw/$file.glb"
	mv "$raw/$file.lod1.glb" "$raw/$file.lod2.glb" "$out/"
	rm -f "$raw/$file.glb"
done
