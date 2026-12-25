#!/usr/bin/env bash
set -eu

root=$(cd "$(dirname "$0")/../.." && pwd)
name=$1
room=${JET_ROOM:-$root/zig-out/jets}
dest=${JET_DEST:-$root/src/client/assets/air/$name}
source="$room/src/$name"
uid=${2:-$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["uid"])' "$root/tools/jets/jets.json" "$name")}

if [ ! -f "$source/x/scene.gltf" ]; then
	rm -rf "$source"
	mkdir -p "$source/x"
	curl -fsS -A "Mozilla/5.0" "https://api.sketchfab.com/v3/models/$uid" >"$source/meta.json"
	python3 -I "$root/tools/jets/allowed.py" "$source/meta.json"
	curl -fsS -H "Authorization: Token $(cat ~/.config/sketchfab/token)" "https://api.sketchfab.com/v3/models/$uid/download" |
		python3 -I -c 'import json, sys; print("url = \"%s\"" % json.load(sys.stdin)["gltf"]["url"])' |
		curl -fsS -K - -o "$source/model.zip"
	(cd "$source/x" && unzip -oq ../model.zip && rm ../model.zip)
fi

pylib=${PYLIB:-$(ls -d "$root"/.zig-cache/asset-python/cpython-314* "$HOME"/projects/ironflare/.zig-cache/asset-python/cpython-314* 2>/dev/null | head -1)}
PYLIB="$pylib" nice python3 -I "$root/tools/jets/jets.py" --name "$name" --source "$source/x" --dest "$dest" --work "$room/work"
