#!/usr/bin/env bash
set -eu
slots=${BLENDER_SLOTS:-7}
need_mb=${NEED_MB:-3500}
got=""
locks=${TMPDIR:-$HOME/ssd/tmp}/ironflare-locks
mkdir -p "$locks"

while [ -z "$got" ]; do
	for i in $(seq 1 "$slots"); do
		exec 9>"$locks/blender.$i.lock"

		if flock -n 9; then
			got=$i
			break
		fi
	done

	[ -n "$got" ] || sleep 5
done

avail=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
used=$(free -m | awk '/Mem:/ {print $3}')
total=$(free -m | awk '/Mem:/ {print $2}')
if [ "$avail" -lt "$need_mb" ] || [ $((used + need_mb)) -gt 28000 ]; then
	echo "blenderlock: not enough RAM (used ${used} MB, available ${avail} MB), refusing" >&2
	exit 75
fi
exec "$@"
