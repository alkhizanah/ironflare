#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
bin=${1:-$root/zig-out/bin/ironflare}
out=${2:-$root/src/client/assets/ui/menu}
cam=${CAM:-0,-0.48,0,0,0.063}
work=${WORK:-$HOME/.cache/df-patches/menu/plate}
disp=:${XNUM:-73}

ledge=$(dirname "$bin")/../share/ironflare/props/menu

rm -rf "$work"
mkdir -p "$work/home/.config/ironflare"
python3 "$root/tools/menuplate.py" ledge "$root/src/client/assets/props/forest/boulder.glb" "$ledge/ledge.glb"
python3 "$root/tools/menuplate.py" camp "$root/src/client/assets/props" "$ledge"
printf 'preset=high\nfov=32\nshadows=2\nmsaa=1\nrender_scale=1\nview_dist=1.5\nvsync=0\ntuning=9\nmaster=0\n' >"$work/home/.config/ironflare/settings.ini"

"$HOME/.cache/df-patches/xvfb/Xvfb" "$disp" -screen 0 6912x2880x24 -nolisten tcp >"$work/xvfb.log" 2>&1 &
xpid=$!
trap 'kill $xpid 2>/dev/null; rm -rf "$ledge"' EXIT
sleep 2

env -u XDG_CONFIG_HOME HOME="$work/home" DISPLAY="$disp" DF_TEST=1 DF_MUTE=1 DF_NOPAD=1 DF_MAP=forest DF_MENUSCENE=1 DF_NOHUD=1 DF_SKIP=1024 \
	DF_WALK="2;$cam;$cam" DF_WALKDIR="$work" DF_WIN=6912x2880 timeout 900 nice -n 19 "$root/tools/gamelock.sh" "$bin" >"$work/game.log" 2>&1

python3 "$root/tools/menuplate.py" "$work/f0001.png" "$out"
