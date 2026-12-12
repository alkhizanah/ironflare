#!/usr/bin/env bash
set -eu
exec 7>/tmp/claude-1000/a21s.lock
flock 7
exec "$@"
