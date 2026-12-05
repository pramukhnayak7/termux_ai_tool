#!/bin/sh
# bison — PocketDev launcher (replaces `python -m pocketdev`)
# Use: bison          (interactive chat)
#      bison build "..." --project myapp
# Runs from anywhere by pointing PYTHONPATH at the parent of this repo
# (the repo root itself is the `pocketdev` package).
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(CDPATH= cd -- "$DIR/.." && pwd)"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
PY="python"
command -v "$PY" >/dev/null 2>&1 || PY="python3"
command -v "$PY" >/dev/null 2>&1 || { echo "bison: python not found" >&2; exit 1; }
exec "$PY" -m pocketdev "$@"
