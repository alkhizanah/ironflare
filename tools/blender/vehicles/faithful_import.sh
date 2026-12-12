#!/usr/bin/env bash
set -eu
name=${1:?usage: faithful_import.sh <vehicle dir name, e.g. trevita> [out dir]}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../.." && pwd)
out=${2:-$repo/src/client/assets/cars/$name}
models=${MODELS:-$HOME/ai/models}
src=$(awk -v n="$name" '$1 == n { print $2 }' "$repo/tools/cars/sources.txt")

if [ -z "$src" ] || [ "$src" = "-" ]; then
	echo "$name: no source listed in tools/cars/sources.txt" >&2
	exit 2
fi

gltf=$(find "$models/$src" -maxdepth 2 -name scene.gltf | head -1)
[ -n "$gltf" ] || { echo "$name: no scene.gltf under $models/$src" >&2; exit 2; }

read -r front rear class wheel_r head < <(python3 -I - "$repo" "$name" <<'EOF'
import re, sys
repo, name = sys.argv[1:3]
fleet = open(f"{repo}/src/client/fleet.zig").read()
kind = int(re.search(r'\.kind = (\d+), \.dir = "' + re.escape(name) + '"', fleet).group(1))
veh = open(f"{repo}/src/shared/vehicle.zig").read()
axles = veh[veh.index("pub const axles"):]
rows = re.findall(r"\.\{ \.\{ \.x = ([-\d.]+), \.y = ([-\d.]+), \.z = ([-\d.]+) \}, \.\{ \.x = ([-\d.]+), \.y = ([-\d.]+), \.z = ([-\d.]+) \} \}", axles)
block = veh[veh.index("pub const specs"):veh.index("pub const count")]
specs = re.findall(r'^    \.\{ \.name = "[^"]+"(, \.class = \.bike)?[^\n]*\.wheel = ([\d.]+)', block, re.M)
spin = re.search(r'\.kind = ' + str(kind) + r',[^\n]*\.rear_spin = ([\d.]+)', fleet)
r = rows[kind]
wheel = float(specs[kind][1])
rear_r = wheel / float(spin.group(1)) if spin else wheel
hm = re.search(r'\.kind = ' + str(kind) + r',[^\n]*\.head = vec\(([-\d.]+), ([-\d.]+), ([-\d.]+)\)', fleet)
head = ",".join(hm.groups()) if hm else "-"
print(",".join(r[:3]), ",".join(r[3:]), "bike" if specs[kind][0] else "car", f"{wheel},{rear_r:.4f}", head)
EOF
)

work=$(mktemp -d "$HOME/ssd/fast/faithful-$name.XXXX")

if [ "$class" = bike ]; then
	mkdir -p "$work/old"

	for p in body fork wheelF wheelR; do
		git -C "$repo" show "origin/main:src/client/assets/cars/$name/$p.glb" > "$work/old/$p.glb" 2>/dev/null || rm -f "$work/old/$p.glb"
	done

	python3 -I "$repo/tools/cars/faithful_bike.py" "$gltf" "$work/out" --old="$work/old" --front="$front" --rear="$rear" --head="$head" --wheel-r="$wheel_r" ${FAITHFUL_ARGS:-} | tee "$work/report.json"
	[ -f "$work/out/body.glb" ] || { echo "$name: import failed, old files kept" >&2; exit 1; }
	mkdir -p "$out"
	find "$out" -maxdepth 1 -type f \( -name '*.glb' -o -name '*.png' -o -name '*.etc' \) -delete
	cp "$work"/out/*.glb "$work"/out/*.png "$out/"
	lic=$(find "$models/$src" -maxdepth 2 -name license.txt | head -1)
	[ -z "$lic" ] || cp "$lic" "$out/license.txt"
	export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}
	ETC_MAX=${ETC_MAX:-2048} python3 "$repo/tools/etcpack.py" "$out" > /dev/null
	python3 "$repo/tools/blender/vehicles/fleet/pbrpack.py" "$out"/body.{nrm,mat}.png $(ls "$out"/*.k*.png 2>/dev/null) > /dev/null
	rm -rf "$work"
	du -sh "$out"
	exit 0
fi

git -C "$repo" show "origin/main:src/client/assets/cars/$name/body.lod3.glb" > "$work/old.glb" 2>/dev/null || rm -f "$work/old.glb"
python3 -I "$repo/tools/cars/faithful.py" "$gltf" "$work/out" --front="$front" --rear="$rear" --wheel-r="$wheel_r" ${work:+--old="$work/old.glb"} ${FAITHFUL_ARGS:-} | tee "$work/report.json"
[ -f "$work/out/body.glb" ] || { echo "$name: import failed, old files kept" >&2; exit 1; }
mkdir -p "$out"
find "$out" -maxdepth 1 -type f \( -name '*.glb' -o -name '*.png' -o -name '*.etc' \) -delete
cp "$work"/out/*.glb "$work"/out/*.png "$out/"
lic=$(find "$models/$src" -maxdepth 2 -name license.txt | head -1)
[ -z "$lic" ] || cp "$lic" "$out/license.txt"
export PYLIB=${PYLIB:-$HOME/.cache/battle/pylib}
ETC_MAX=${ETC_MAX:-2048} python3 "$repo/tools/etcpack.py" "$out" > /dev/null
python3 "$repo/tools/blender/vehicles/fleet/pbrpack.py" "$out"/*.{nrm,mat}.png $(ls "$out"/*.k*.png 2>/dev/null) > /dev/null
rm -rf "$work"
du -sh "$out"
