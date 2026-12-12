#!/usr/bin/env bash
set -euo pipefail

platform=$1
build=$2
full=$3
root=${4:-}
generator=$(dirname "$0")/update_delta.py
asset=$(basename "$full")
previous_asset=$asset.files-v1.json
args=("$platform" "$full")
if [[ $platform == android ]]; then
    previous_asset=$asset
else
    args+=(--root "$root")
fi

if [[ $build != 0 ]]; then
    workspace=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/ironflare-update.XXXXXXXX")
    trap 'rm -rf "$workspace"' EXIT
    if tags=$(gh release list --exclude-drafts --exclude-pre-releases --limit 6 --json tagName --jq '.[].tagName'); then
        count=0
        while IFS= read -r tag; do
            [[ $tag =~ ^v[0-9]{4}\.[0-9]{2}\.[0-9]{2}-([1-9][0-9]*)$ ]] || continue
            earlier=${BASH_REMATCH[1]}
            (( earlier < build )) || continue
            directory=$workspace/$earlier
            if gh release download "$tag" --pattern "$previous_asset" --dir "$directory"; then
                args+=(--base "$earlier" "$directory/$previous_asset")
                count=$((count + 1))
                if (( count == 3 )); then break; fi
            fi
        done <<< "$tags"
    fi
fi

python3 "$generator" "${args[@]}"
