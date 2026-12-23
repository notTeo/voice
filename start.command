#!/bin/bash
# Double-click me, or run ./start.command
export PATH="/opt/homebrew/bin:$PATH"  # ffmpeg, needed for transcribing
cd "$(dirname "$0")" || exit 1
if [ ! -x env/bin/python ]; then
  echo "Not installed yet. Follow the Install steps in README.md first."
  exit 1
fi
exec env/bin/python app/server.py "$@"
