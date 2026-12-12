#!/usr/bin/env bash
set -u

if [ $# -lt 2 ]; then
	echo "usage: tools/raceonline.sh <prefix with bin/> <work dir> [map] [clients] [display]" >&2
	exit 1
fi

prefix=$(realpath "$1")
work=$(realpath -m "$2")
map=${3:-racing}
clients=${4:-3}
disp=${5:-:121}
port=${RACE_PORT:-27615}
size=${RACE_SIZE:-960x540}
limit=${RACE_LIMIT:-420}
xvfb=${XVFB:-Xvfb}

rm -rf "$work"
mkdir -p "$work/shots"

pids=()

cleanup() {
	for p in "${pids[@]}"; do kill "$p" 2>/dev/null; done
	wait 2>/dev/null
}

trap cleanup EXIT

nice -n 19 "$xvfb" "$disp" -screen 0 "${size}x24" -nolisten tcp >"$work/xvfb.log" 2>&1 &
pids+=($!)
sleep 1

nice -n 19 "$prefix/bin/battle-server" --port "$port" --data "$work/race.db" >"$work/server.log" 2>&1 &
pids+=($!)
sleep 1

client() {
	local n=$1 spec=$2
	local home="$work/home$n"

	mkdir -p "$home/.cache/mp"
	env -i PATH="$PATH" HOME="$home" DISPLAY="$disp" DF_HIDDEN=1 DF_TEST=1 DF_MUTE=1 DF_WIN="$size" \
		DF_SERVER="127.0.0.1:$port" DF_NAME="racer$n" DF_PASS="racepass$n" DF_ONLINE="$spec" \
		DF_RACE_LAPS="${RACE_LAPS:-1}" DF_RACE_AUTO=1 DF_RACEREADY="${RACE_READY:-3}" \
		DF_RACESHOTS="$work/shots" DF_RACEEXIT=1 \
		nice -n 19 "$prefix/bin/ironflare" >"$work/client$n.log" 2>&1 &
	pids+=($!)
	echo $! >"$work/client$n.pid"
}

client 1 "create:$map"

code=""

for _ in $(seq 120); do
	room=$(ls "$work/home1/.cache/mp/" 2>/dev/null | head -n1)

	if [ -n "$room" ]; then
		code=$(tr -d '\n' <"$work/home1/.cache/mp/$room")
		break
	fi

	sleep 1
done

if [ -z "$code" ]; then
	echo "no room code from the first client" >&2
	exit 1
fi

echo "room $code"

for n in $(seq 2 "$clients"); do client "$n" "join:$code"; done

start=$(date +%s)
dropped=0
late=0

while :; do
	if [ -n "${RACE_DROP:-}" ] && [ "$dropped" -eq 0 ] && grep -q "raceonline phase running" "$work/client$clients.log"; then
		sleep 6
		kill -9 "$(cat "$work/client$clients.pid")" 2>/dev/null
		dropped=1
		echo "dropped client $clients mid race"
	fi

	if [ -n "${RACE_LATE:-}" ] && [ "$late" -eq 0 ] && grep -q "raceonline phase running" "$work/client1.log"; then
		sleep 4
		client late "join:$code"
		late=1
		echo "late client joined"
	fi


	alive=0

	for f in "$work"/client*.pid; do
		kill -0 "$(cat "$f")" 2>/dev/null && alive=$((alive + 1))
	done

	[ "$alive" -eq 0 ] && break

	if [ $(($(date +%s) - start)) -gt "$limit" ]; then
		echo "timed out with $alive clients still running" >&2
		break
	fi

	sleep 2
done

status=0

last=$clients

[ -n "${RACE_DROP:-}" ] && last=$((clients - 1))

for n in $(seq 1 "$last"); do
	log="$work/client$n.log"

	grep -q "raceonline phase running" "$log" || { echo "client $n never raced" >&2; status=1; }
	grep -q "raceonline finished place" "$log" || { echo "client $n never finished" >&2; status=1; }
	grep -q "raceonline phase results" "$log" || { echo "client $n saw no results" >&2; status=1; }
	grep -h "raceonline" "$log" | sed "s/^/client $n: /"
done

grep -q "heat 1 over" "$work/server.log" || { echo "server never ended the heat" >&2; status=1; }

if [ -n "${RACE_DROP:-}" ]; then
	grep -q "a bot takes the car" "$work/server.log" || { echo "no bot took the dropped car" >&2; status=1; }
fi

if [ -n "${RACE_LATE:-}" ]; then
	grep -q "watching until the next race" "$work/server.log" || { echo "late joiner did not watch" >&2; status=1; }
	grep -q "raceonline phase running" "$work/clientlate.log" || { echo "late joiner never raced" >&2; status=1; }
	grep -h "raceonline" "$work/clientlate.log" | sed "s/^/late: /"
fi
grep -h "race room" "$work/server.log"
ls "$work/shots"

exit $status
