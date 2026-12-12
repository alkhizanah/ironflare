#!/bin/sh
O=$1
S=$2
glb=$3
shift 3
here=$(cd "$(dirname "$0")" && pwd)
tree=$(cd "$here/../../../.." && pwd)
H=${SHOTHOME:-$HOME/.cache/df-patches/operator/home}
mkdir -p "$S" "$H"
for spec in ${*:-front:0 back:3.1416 left:-1.5708 right:1.5708 q:-0.6}; do
	n=${spec%%:*}
	yaw=${spec#*:}
	for m in ${MAPS:-desert forest}; do
		for kind in a e; do
			asset=$glb
			[ $kind = e ] && asset=$here/empty.glb
			(cd "$tree" && env -u XDG_CONFIG_HOME DISPLAY=:1 DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_SERVER=127.0.0.1 vblank_mode=0 nice -n 19 tools/gamelock.sh timeout 120 env HOME="$H" DF_WIN=1920x1080 DF_MAP=$m DF_NOHUD=1 ${CAM:+DF_CAM=$CAM} DF_ASSET="$asset" DF_ASSET_DIST=${DIST:-2.2} DF_ASSET_YAW=$yaw DF_SHOTAT=60 DF_SHOT="$S/${m}_${n}_$kind.png" "$O/bin/ironflare" >"$S/${m}_${n}_$kind.log" 2>&1)
		done
	done
	echo "$n done"
done
