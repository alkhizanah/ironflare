#!/usr/bin/env bash
set -eu
slots=${GAME_SLOTS:-3}
got=""
locks=${TMPDIR:-$HOME/ssd/tmp}/ironflare-locks
mkdir -p "$locks"

while [ -z "$got" ]; do
	for i in $(seq 1 "$slots"); do
		exec 8>"$locks/game.$i.lock"

		if flock -n 8; then
			got=$i
			break
		fi
	done

	[ -n "$got" ] || sleep 2
done

exec "$@"
