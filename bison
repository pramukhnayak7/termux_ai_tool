#!/bin/sh
# bison — PocketDev launcher (replaces `python -m pocketdev`)
# Use: bison          (interactive chat)
#      bison build "..." --project myapp
exec python -m pocketdev "$@"
