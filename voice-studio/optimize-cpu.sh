#!/usr/bin/env bash
set -euo pipefail
P=/workspaces/Moji/creative-toolkit/.venv/bin/python
"$P" -m pip check
V=$("$P" -c 'from importlib.metadata import version; print(version("torch").split("+")[0])')
"$P" -c 'import torch, whisper; assert not torch.cuda.is_available(), "GPU available; aborting"'
"$P" -m pip freeze > "$HOME/moji-toolkit-before-cpu.txt"
"$P" -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==${V}+cpu"
"$P" -c 'import torch, whisper; assert torch.version.cuda is None; print(torch.ones(2)+1)'
"$P" -m pip check
# Remove only NVIDIA distributions not required by any installed distribution.
mapfile -t unused < <("$P" - <<'PY'
from importlib.metadata import distributions
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
ds=list(distributions())
required=set()
for d in ds:
    for r in d.requires or []:
        required.add(canonicalize_name(Requirement(r).name))
for d in ds:
    n=canonicalize_name(d.metadata["Name"])
    if n.startswith("nvidia-") and n not in required:
        print(d.metadata["Name"])
PY
)
if (("${#unused[@]}")); then
  "$P" -m pip uninstall -y "${unused[@]}"
fi
"$P" -m pip check
"$P" -c 'import torch, whisper; print(torch.ones(2)+1)'
df -h /workspaces
echo "Finished. Package inventory: $HOME/moji-toolkit-before-cpu.txt"
