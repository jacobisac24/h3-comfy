#!/bin/bash
# Model downloads only. Never installs nodes, packages, or torch.
set +x
set -eu
export COMFY_DIR="${COMFY_DIR:-${WORKSPACE:-/workspace}/ComfyUI}"
# Prevent two background downloaders from writing the same partial files.
exec flock -n /run/h3-downloads.lock /venv/main/bin/python /opt/h3/download_models.py "$@"
