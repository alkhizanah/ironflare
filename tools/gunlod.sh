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

mapfile -t files < <(find "$guns" -maxdepth 1 \( -name "Mid_*.glb" -o -name "Optic_*.glb" \) ! -name "*.lod*.glb" ! -name "*.near.glb" ! -name "*.vm*.glb" ! -name "*.phone.glb" | sort)
MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunlod.py" "${files[@]}"
raw=$(python3 -I -c 'import json, sys; print("|".join(json.load(open(sys.argv[1]))))' "$root/tools/meshlod/gunraw.json")
mapfile -t mids < <(printf "%s\n" "${files[@]}" | grep "/Mid_" | grep -Ev "/($raw)\.glb$")
MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunnear.py" "${mids[@]}"
sharp="Buzz|Chatter|HandCannon|Liner|Marksman|ScoutCarbine|Sturm"
mapfile -t plain < <(printf "%s\n" "${mids[@]}" | grep -Ev "/Mid_($sharp)\.glb$")
NEAR_TARGET=12000 NEAR_SUFFIX=vm12 MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunnear.py" "${plain[@]}"
NEAR_TARGET=7000 NEAR_MARGIN=300 NEAR_SUFFIX=vm12.phone MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunnear.py" "${mids[@]}"
MESHOPT_LIB="$lib" python3 -I "$root/tools/meshlod/gunshort.py" $(printf "%s\n" "${files[@]}" | grep "/Mid_")
