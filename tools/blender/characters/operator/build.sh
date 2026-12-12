#!/bin/sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
export CHARROOT=${CHARROOT:-$HOME/.cache/df-patches/operator/chars}
name=${NAME:-operator}
for stage in ${*:-build ao paint gate}; do
	case $stage in
	build | ao | paint) STAGE=$stage "$here/../opbuild.sh" "$name" ;;
	gate) "$here/gate.sh" "$CHARROOT/$name/model/$name.glb" "$CHARROOT/$name/gate" ;;
	esac
done
