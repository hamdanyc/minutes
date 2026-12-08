#!/usr/bin/env bash
set -eo pipefail

MODEL_BASE="/mnt/abi-ai/gguf-model"
PORT=8080

exec llama server \
    --models-preset "$MODEL_BASE/models.ini" \
    --models-max 1 \
    --host 127.0.0.1 \
    --port "$PORT" \
    --agent \
    --jinja

