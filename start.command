#!/bin/bash
# Double-click me, or run ./start.command
export PATH="/opt/homebrew/bin:$PATH"  # ffmpeg, needed for transcribing
cd "$(dirname "$0")" && exec env/bin/python app/server.py
