#!/usr/bin/env bash
set -u
out=$1
name=$2
shift 2
base=$HOME/.cache/df-patches/veh-bike18
home=$(mktemp -d "$base/home.XXXX")
mkdir -p "$home/.config/ironflare"
cd "$base/out/bin"
env HOME="$home" XDG_CONFIG_HOME="$home/.config" DISPLAY=:218 DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_NOHUD=1 DF_WIN=1280x720 DF_SHOT="$out/$name.png" DF_SHOTAT=${SHOTAT:-300} "$@" \
	timeout 600 nice -n 19 ./ironflare > "$out/$name.log" 2>&1
echo "$name $?"
rm -rf "$home"
