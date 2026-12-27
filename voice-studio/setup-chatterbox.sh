#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3.11 -m venv .chatterbox
source .chatterbox/bin/activate
python -m pip install --upgrade pip
python -m pip install chatterbox-tts 'mcp>=1.12,<2'
mkdir -p references
python chatterbox_server.py
