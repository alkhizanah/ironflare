#!/bin/sh
O=$1
S=$2
shift 2
only="$*"
here=$(cd "$(dirname "$0")" && pwd)
tree=$(cd "$here/../../../.." && pwd)
H=${SHOTHOME:-$HOME/.cache/df-patches/operator/home}
M=${SHOTMAP:-desert}
mkdir -p "$S" "$H"
run() {
	n=$1
	shift
	if [ -n "$only" ] && ! echo " $only " | grep -q " $n "; then return; fi
	(cd "$tree" && env -u XDG_CONFIG_HOME DISPLAY=:1 DRI_PRIME=1 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_SERVER=127.0.0.1 vblank_mode=0 nice -n 19 tools/gamelock.sh timeout 240 env HOME="$H" DF_WIN=${WIN:-1920x1080} "$@" "$O/bin/ironflare" >"$S/$n.log" 2>&1)
	echo "$n $?"
}
show() {
	n=$1
	dist=$2
	turn=$3
	shift 3
	run "$n" DF_MAP=$M DF_NOHUD=1 DF_SHOWCASE=1 DF_SHOWDIST=$dist DF_SHOWTURN=$turn DF_LOOK=0 DF_SHOTAT=${SHOTAT:-90} DF_SHOT="$S/$n.png" "$@"
}
run home DF_LOBBY=home DF_UISHOT="$S/home.png"
show m1_head 1.0 0
show c16_front 1.6 0
show c16_back 1.6 3.1416
show c16_left 1.6 1.5708
show c16_q 1.6 -0.6
show m1_head_side 1.0 1.5708
show m3_front 3 0
show m3_back 3 3.1416
show m3_left 3 1.5708
show m3_right 3 -1.5708
show m3_q 3 -0.6
show m10 10 -0.5
show lod1 3 -0.5 DF_CHARPX=3000
show lod2 3 -0.5 DF_CHARPX=3000 DF_CHARFAR=2000
show tint 3 -0.5 DF_COLORS=812
run fp DF_MAP=$M DF_LOOK=0 DF_SHOTAT=90 DF_SHOT="$S/fp.png"
run bike DF_MAP=$M DF_NOHUD=1 DF_STRESSCARS=1 DF_DRIVE=4 DF_RCAM=2.2 DF_RFWD=0.4 DF_LOOK=0 DF_SHOTAT=150 DF_SHOT="$S/bike.png"
run car DF_MAP=$M DF_NOHUD=1 DF_STRESSCARS=1 DF_DRIVE=0 DF_RCAM=2.8 DF_RFWD=0.4 DF_LOOK=0 DF_SHOTAT=150 DF_SHOT="$S/car.png"
