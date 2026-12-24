#!/usr/bin/env bash
set -eu

token_file=${SKETCHFAB_TOKEN_FILE:-$HOME/.cache/sketchfab.token}
out=${OUT:-$HOME/Downloads/drones}

if [ ! -s "$token_file" ]; then
	echo "missing token file $token_file" >&2
	exit 1
fi

token=$(tr -d ' \n' < "$token_file")
mkdir -p "$out"

for uid in "$@"; do
	url=$(curl -fsS -H "Authorization: Token $token" "https://api.sketchfab.com/v3/models/$uid/download" | python3 -c "import json,sys; print(json.load(sys.stdin)['gltf']['url'])")
	mkdir -p "$out/$uid"
	curl -fsS -o "$out/$uid/model.zip" "$url"
	(cd "$out/$uid" && unzip -oq model.zip && rm model.zip)
	curl -fsS -A "Mozilla/5.0" "https://api.sketchfab.com/v3/models/$uid" | python3 -c "
import json,sys
m=json.load(sys.stdin)
print(f\"title: {m['name']}\nsource: {m['viewerUrl']}\nauthor: {m['user']['username']} ({m['user']['profileUrl']})\nlicense: {m['license']['label']}\")" > "$out/$uid/license.txt"
	echo "$out/$uid"
done
