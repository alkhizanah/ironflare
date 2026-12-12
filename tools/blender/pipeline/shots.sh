#!/bin/sh
set -e
name=$1
assets=$(cd "$2" && pwd)
mkdir -p "$3"
shots=$(cd "$3" && pwd)
game=${GAME:-$HOME/.cache/df-patches/charpipe/out}
tree=$(cd "$(dirname "$0")/../../../.." && pwd)
home=$shots/home
chars=$game/share/ironflare/characters
mkdir -p "$shots" "$home"
for f in glb lod1.glb lod2.glb m1.etc mask.png mask.etc parts normal.png normal.etc; do
	[ -f "$assets/$name.$f" ] || continue
	rm -f "$chars/swat.$f.zst"
	cp "$assets/$name.$f" "$chars/swat.$f"
done
[ -f "$assets/vmhands_$name.jpg" ] && rm -f "$chars/vmhands_swat.jpg.zst" && cp "$assets/vmhands_$name.jpg" "$chars/vmhands_swat.jpg"
n=${DPYNUM:-71}
while [ -e /tmp/.X$n-lock ] || [ -e /tmp/.X11-unix/X$n ]; do
	n=$((n + 1))
	[ $n -le 99 ] || { echo "no free display" >&2; exit 1; }
done
dpy=:$n
"$HOME/.cache/df-patches/xvfb/Xvfb" "$dpy" -screen 0 1920x1080x24 -nolisten tcp >/dev/null 2>&1 &
xpid=$!
trap 'kill $xpid 2>/dev/null' EXIT
sleep 2
run() {
	out=$1
	shift
	(cd "$tree" && env -u XDG_CONFIG_HOME DISPLAY=$dpy DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_SERVER=127.0.0.1 HOME="$home" DF_WIN=${WIN:-1920x1080} DF_MAP=desert DF_SHOTAT=${SHOTAT:-60} DF_SHOT="$shots/$out.png" DF_LOOK=0 "$@" nice -n 19 timeout 300 "$game/bin/ironflare" >"$shots/$out.log" 2>&1) || echo "shot $out failed"
}
for dist in 3 1.5; do
	for spec in front:0 back:3.1416 left:1.5708 right:-1.5708; do
		n=${spec%%:*}
		yaw=${spec#*:}
		run "idle_${dist}_$n" DF_NOHUD=1 DF_SHOWCASE=1 DF_SHOWDIST=$dist DF_SHOWTURN=$yaw DF_SHOWCLIP=idle DF_SHOWTIME=0.5
	done
done
for clip in run aim; do
	run "${clip}_3_front" DF_NOHUD=1 DF_SHOWCASE=1 DF_SHOWDIST=3 DF_SHOWTURN=0.6 DF_SHOWCLIP=$clip DF_SHOWTIME=0.35
done
run empty DF_NOHUD=1 DF_SHOWCASE=1 DF_SHOWDIST=400 DF_SHOWCLIP=idle
run fp DF_HUD=1
ls "$shots"/*.png | wc -l
