#!/usr/bin/env bash
set -euo pipefail
cd /workspaces/moji-voice-studio/voice-studio
export PIP_NO_CACHE_DIR=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
export HF_HOME="$PWD/.model-cache"
export UV_CACHE_DIR="$PWD/.uv-cache"
export UV_PYTHON_INSTALL_DIR="$PWD/.python"
export UV_NO_CACHE=1
trap 'echo "Setup stopped. Existing Piper and Creative Toolkit remain untouched. See error above."' ERR
avail=$(df -Pk . | awk 'NR==2 {print $4}')
if (( avail < 9*1024*1024 )) && [[ ! -x .chatterbox-cpu/bin/python ]]; then echo "Insufficient disk space (need 9 GiB to attempt setup)"; exit 1; fi
if [[ ! -x .chatterbox-cpu/bin/python ]]; then
 if command -v python3.11 >/dev/null; then
   python3.11 -m venv .chatterbox-cpu
 else
   if ! command -v uv >/dev/null; then
     python3 -m venv .bootstrap-tools
     .bootstrap-tools/bin/python -m pip install --no-cache-dir uv
     export PATH="$PWD/.bootstrap-tools/bin:$PATH"
   fi
   uv python install 3.11
   uv venv --seed --python 3.11 .chatterbox-cpu
 fi
fi
P="$PWD/.chatterbox-cpu/bin/python"
"$P" -m pip install --index-url https://download.pytorch.org/whl/cpu 'torch==2.6.0+cpu' 'torchaudio==2.6.0+cpu'
printf 'torch==2.6.0+cpu\ntorchaudio==2.6.0+cpu\n' > .chatterbox-cpu/constraints.txt
"$P" -m pip install -c .chatterbox-cpu/constraints.txt 'chatterbox-tts' 'mcp>=1.12,<2'
"$P" -m pip check
"$P" -c 'import torch; from chatterbox.mtl_tts import ChatterboxMultilingualTTS; assert torch.version.cuda is None'
df -h .
free -h
avail=$(df -Pk . | awk 'NR==2 {print $4}')
ram=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)
if (( avail < 5*1024*1024 || ram < 5*1024*1024 )); then
 echo "CPU packages installed; model test skipped to protect disk/RAM. No Piper removal."
 exit 0
fi
timeout 900 "$P" - <<'PY'
import torch, torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
torch.set_num_threads(2)
model=ChatterboxMultilingualTTS.from_pretrained(device="cpu")
wav=model.generate("Warte mal! Das war doch niemals dein Ernst!", language_id="de")
torchaudio.save("chatterbox-test.wav",wav.cpu(),model.sr)
print("German test audio saved: chatterbox-test.wav")
PY
echo "Test generated. Listen before replacing Piper. No remote MCP connection configured."
