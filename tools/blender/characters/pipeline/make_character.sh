#!/bin/sh
exec "$(cd "$(dirname "$0")/../../pipeline" && pwd)/make_asset.sh" --class character "$@"
