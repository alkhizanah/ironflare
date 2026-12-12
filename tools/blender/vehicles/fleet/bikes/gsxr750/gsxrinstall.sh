#!/usr/bin/env bash
set -eu
work=${1:-/home/siduck/ssd/veh-bike02/work/gsxr}
src=${GSXR_SRC:-/home/siduck/ssd/veh-bike02/src}
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../../../.." && pwd)

mkdir -p "$work"
env BIKE=gsxr TYRE=Material_3 LAMP=none ALBEDO_FORMAT=AUTO \
	FORK_OBJS="skinned_mesh_chassis,skinned_mesh_details" FORK_YMAX=-0.48 FORK_XMAX=0.34 FORK_AXIS="-0.664,0.675;-0.535,0.975" \
	KEEP_ABOVE="glasses_glass:0.95:0.2" \
	nice -n 10 "$repo/tools/blenderlock.sh" blender -b --factory-startup --python "$here/bikeprep.py" -- "$src/scene.gltf" "$work"
ETC_MAX=2048 bash "$here/bikeinstall.sh" "$work" "$repo/src/client/assets/cars/gsxr"
cp "$src/license.txt" "$repo/src/client/assets/cars/gsxr/license.txt"
