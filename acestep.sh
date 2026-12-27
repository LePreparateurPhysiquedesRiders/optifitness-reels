#!/usr/bin/env bash
# Installe ACE-Step 1.5 (licence MIT, gratuit, sans carte graphique) dans l'espace de travail de Claude. ~3 min, ~6 Go. À lancer seulement pour créer de nouveaux morceaux.
# Puis : ~/opti/ace/venv/bin/python ~/opti/acestep.py "style en anglais" sortie.wav --bpm 150 --dur 80   (environ 3 min 15 par morceau)
set -eu
K="${OPTI_HOME:-$HOME/opti}"; mkdir -p "$K"; cp "$(cd "$(dirname "$0")" && pwd)/acestep.py" "$K"/; A="$K/ace"
if [ ! -d "$A/.git" ]; then git init -q "$A"; git -C "$A" fetch -q --depth 1 https://github.com/ace-step/ACE-Step-1.5 2e59c9d00d62c86ddb3d3b779203a20663f001f7; git -C "$A" checkout -q FETCH_HEAD; fi
cd "$A"
sed -i 's/self.dtype = torch.bfloat16 if resolved_device == "xpu" else torch.float32/self.dtype = torch.bfloat16 if resolved_device in ("xpu", "cpu") else torch.float32/' acestep/core/generation/handler/init_service_orchestrator.py
[ -x venv/bin/python ] || uv venv -q --python 3.12 venv
uv pip install -q --python venv/bin/python torch==2.10.0 torchaudio==2.10.0 torchvision==0.25.0 "transformers>=4.51,<4.58" "diffusers>=0.37" soundfile scipy loguru einops accelerate diskcache "vector-quantize-pytorch>=1.27.15" toml peft pytorch-wavelets pywavelets "setuptools<72" "numba>=0.63.1" matplotlib "torchao>=0.16,<0.17" typer-slim modelscope lightning lycoris-lora tensorboard torchcodec fastapi gradio==6.2.0 python-multipart huggingface_hub
export HF_HUB_DISABLE_XET=1; ok=0
for i in 1 2 3 4; do venv/bin/hf download ACE-Step/Ace-Step1.5 --include "acestep-v15-turbo/*" "vae/*" "Qwen3-Embedding-0.6B/*" --max-workers 2 --local-dir checkpoints >/dev/null 2>&1 && ok=1 && break; sleep 5; done
[ $ok = 1 ] || { echo "Téléchargement des modèles impossible"; exit 1; }
if [ "$(free -g | awk '/Swap/{print $2}')" -lt 4 ]; then (fallocate -l 12G /swapf_ace && chmod 600 /swapf_ace && mkswap /swapf_ace && swapon /swapf_ace) >/dev/null 2>&1 || true; fi
echo "OK $A"
