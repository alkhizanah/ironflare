#!/bin/sh
set -e
game=${GAME:?set GAME to an install prefix}
tree=${TREE:-$(cd "$(dirname "$0")/../../.." && pwd)}
out=$1
count=$2
per=${PER:-6}
work=$(mktemp -d "${TMPDIR:-$HOME/.cache}/roster.XXXXXX")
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
set -- $(python3 "$tree/tools/character_ids.py")
[ "$count" -le "$#" ] || exit 1
i=0
row=0
while [ $i -lt "$count" ]; do
	list=
	j=0
	while [ $j -lt "$per" ] && [ $i -lt "$count" ]; do
		list="$1${list:+,$list}"
		shift
		i=$((i + 1))
		j=$((j + 1))
	done
	(cd "$tree" && env -u XDG_CONFIG_HOME DISPLAY=:$n DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_SERVER=127.0.0.1 HOME="$home" DF_WIN=1920x1080 DF_MAP=desert DF_NOHUD=1 DF_SHOTAT=${SHOTAT:-60} DF_SHOT="$work/row$row.png" DF_SHOWCLIP=idle DF_SHOWTIME=0.5 DF_LINEUP="$list" DF_SHOWDIST=3 DF_LINEGAP=${GAP:-0.9} nice -n 19 timeout 300 "$game/bin/ironflare" >"$work/row$row.log" 2>&1)
	row=$((row + 1))
done
python3 "$(dirname "$0")/roster_sheet.py" "$work" "$out" "$tree" "$per"
