#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PIP_NO_CACHE_DIR=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
export HF_HOME="$PWD/.model-cache"
avail=$(df -Pk . | awk 'NR==2 {print $4}')
if (( avail < 9*1024*1024 )); then echo "Need at least 9 GiB free before attempting installation"; exit 1; fi
if ! command -v python3.11 >/dev/null; then
  echo "Python 3.11 unavailable. No packages installed. Use a separate compatible runtime."; exit 1
fi
python3.11 -m venv .chatterbox-cpu
P="$PWD/.chatterbox-cpu/bin/python"
"$P" -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.6.0+cpu' 'torchaudio==2.6.0+cpu'
printf 'torch==2.6.0+cpu\ntorchaudio==2.6.0+cpu\n' > .chatterbox-cpu/constraints.txt
"$P" -m pip install -c .chatterbox-cpu/constraints.txt chatterbox-tts 'mcp>=1.12,<2'
"$P" -m pip check
"$P" - <<'PY'
import torch
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
assert torch.version.cuda is None
print("CPU imports successful; model weights not downloaded yet.")
PY
echo "Installation check complete. Piper unchanged. Do not expose an unauthenticated MCP server."
