#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
lib="$HOME/.cache/battle/libmeshopt.so"
src="$root/tools/meshlod/meshoptimizer"
guns="$root/src/client/assets/guns"

if [ ! -f "$lib" ]; then
	mkdir -p "$(dirname "$lib")"
	(cd "$src" && zig c++ -shared -fPIC -O2 -std=c++11 -fno-exceptions -fno-rtti -o "$lib" ./*.cpp)
fi

mapfile -t files < <(find "$guns" -maxdepth 1 \( -name "Mid_*.glb" -o -name "Optic_*.glb" \) ! -name "*.lod*.glb" ! -name "*.near.glb" ! -name "*.vm*.glb" | sort)
MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunlod.py" "${files[@]}"
mapfile -t mids < <(printf "%s\n" "${files[@]}" | grep "/Mid_")
MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunnear.py" "${mids[@]}"
NEAR_TARGET=12000 NEAR_SUFFIX=vm12 MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunnear.py" "${mids[@]}"
