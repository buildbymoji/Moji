#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 -m venv .venv
source .venv/bin/activate
pip install piper-tts flask
mkdir -p voices
(cd voices && python -m piper.download_voices de_DE-thorsten-medium de_DE-eva_k-x_low)
python app.py
