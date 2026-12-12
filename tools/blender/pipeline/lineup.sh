#!/bin/sh
set -e
game=${GAME:?set GAME to an install prefix}
tree=${TREE:-$(cd "$(dirname "$0")/../../.." && pwd)}
out=$1
shift
work=$(mktemp -d "${TMPDIR:-$HOME/.cache}/lineup.XXXXXX")
home=$work/home
mkdir -p "$home"
n=${DPYNUM:-64}
while [ -e /tmp/.X$n-lock ] || [ -e /tmp/.X11-unix/X$n ]; do
	n=$((n + 1))
done
"$HOME/.cache/df-patches/xvfb/Xvfb" ":$n" -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 &
xpid=$!
trap 'kill $xpid 2>/dev/null' EXIT
sleep 2
shot() {
	name=$1
	shift
	(cd "$tree" && env -u XDG_CONFIG_HOME DISPLAY=:$n DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_SERVER=127.0.0.1 HOME="$home" DF_WIN=1920x1080 DF_MAP=desert DF_NOHUD=1 DF_SHOTAT=${SHOTAT:-60} DF_SHOT="$work/$name.png" DF_SHOWCLIP=idle DF_SHOWTIME=0.5 "$@" nice -n 19 timeout 300 "$game/bin/ironflare" >"$work/$name.log" 2>&1)
}
looks=$LOOKS
reversed=$(echo "$looks" | tr ',' '\n' | tac | paste -sd, -)
shot front DF_LINEUP="$reversed" DF_SHOWDIST=3 DF_LINEGAP=${GAP:-0.95}
shot back DF_LINEUP="$reversed" DF_SHOWDIST=3 DF_LINEGAP=${GAP:-0.95} DF_LINETURN=3.1416
shot pair1 DF_LINEUP="$(echo "$reversed" | cut -d, -f3-4)" DF_SHOWDIST=1.5 DF_LINEGAP=0.8
shot pair2 DF_LINEUP="$(echo "$reversed" | cut -d, -f1-2)" DF_SHOWDIST=1.5 DF_LINEGAP=0.8
python3 "$(dirname "$0")/lineup_sheet.py" "$work" "$out" "$@"
echo "$work"
