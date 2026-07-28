#!/usr/bin/env bash
# Download ONNX model on first run (volume may be empty)
bash scripts/download_models.sh

exec "$@"
