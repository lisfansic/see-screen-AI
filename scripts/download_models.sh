#!/usr/bin/env bash
set -euo pipefail

MODELS_DIR="${DATA_DIR:-data}/models"
ONNX_MODEL="vision_model.onnx"
HF_MIRROR="https://hf-mirror.com"

mkdir -p "$MODELS_DIR"

# --- MobileCLIP-S0 ---
if [ -f "$MODELS_DIR/$ONNX_MODEL" ]; then
    echo "[download_models] MobileCLIP model exists, skip" >&2
else
    echo "Downloading MobileCLIP-S0 ONNX vision model..." >&2
    python3 << 'PYEOF'
import os, urllib.request
models_dir = os.environ.get("MODELS_DIR", "/data/models")
model_name = "vision_model.onnx"
base_url = "https://hf-mirror.com/Xenova/mobileclip_s0/resolve/main/onnx"
model_path = os.path.join(models_dir, model_name)
if not os.path.exists(model_path):
    url = f"{base_url}/{model_name}"
    print(f"  Downloading {url}")
    urllib.request.urlretrieve(url, model_path)
    print(f"  Saved to {model_path}")
PYEOF

    CONFIG_URL="${HF_MIRROR}/Xenova/mobileclip_s0/resolve/main/preprocessor_config.json"
    python3 -c "
import os, urllib.request
path = os.path.join('$MODELS_DIR', 'preprocessor_config.json')
if not os.path.exists(path):
    try:
        urllib.request.urlretrieve('$CONFIG_URL', path)
        print('  Config saved')
    except Exception as e:
        print(f'  Config download skipped: {e}')
"
    echo "MobileCLIP-S0 ONNX download complete"
fi

# --- BGE-small-zh-v1.5 (独立于 MobileCLIP) ---
BGE_DIR="$MODELS_DIR/bge-small-zh-v1.5"
BGE_BASE="https://www.modelscope.cn/models/onnx-community/bge-small-zh-v1.5-ONNX/resolve/master/onnx"

if [ -f "$BGE_DIR/model_fp16.onnx_data" ]; then
    echo "[download_models] BGE model exists, skipping" >&2
else
    mkdir -p "$BGE_DIR"
    echo "Downloading BGE-small-zh-v1.5 ONNX FP16 model..." >&2
    python3 << 'PYEOF'
import os, urllib.request
bge_dir = os.environ.get("BGE_DIR", "/data/models/bge-small-zh-v1.5")
base = "https://www.modelscope.cn/models/onnx-community/bge-small-zh-v1.5-ONNX/resolve/master/onnx"
files = ["model_fp16.onnx", "model_fp16.onnx_data", "../tokenizer.json", "../config.json"]
for f in files:
    dest = os.path.join(bge_dir, os.path.basename(f.replace("../", "")))
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        print(f"  {os.path.basename(dest)} exists, skip")
        continue
    if f.startswith("../"):
        url = f.replace("../", "https://www.modelscope.cn/models/onnx-community/bge-small-zh-v1.5-ONNX/resolve/master/")
    else:
        url = f"{base}/{f}"
    print(f"  Downloading {url}")
    urllib.request.urlretrieve(url, dest)
    print(f"  Saved {dest} ({os.path.getsize(dest)} bytes)")
PYEOF
    echo "BGE-small-zh-v1.5 ONNX download complete"
fi

ls -lh "$MODELS_DIR/" 2>/dev/null || true
