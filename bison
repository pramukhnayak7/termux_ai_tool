#!/bin/sh
# bison — PocketDev launcher (replaces `python -m pocketdev`)
# Use: bison          (interactive chat)
#      bison build "..." --project myapp
# Runs from anywhere by pointing PYTHONPATH at the parent of this repo
# (the repo root itself is the `pocketdev` package).
DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
ROOT="$(CDPATH= cd -- "$DIR/.." && pwd)"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
exec python -m pocketdev "$@"
