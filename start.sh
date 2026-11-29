#!/bin/bash
# Never enable xtrace: this process inherits private template variables.
set +x
set -eu

prepare_h3() {
    if ! /venv/main/bin/python /opt/h3/unlock_node.py; then
        echo 'H3: unlock preparation failed; continuing without SceneManager.'
    fi
    if [[ -n "${CIVITAI_TOKEN:-}" || -n "${LORA_URLS:-}" || -n "${HF_TOKEN:-}" ]]; then
        mkdir -p "$H3_LOG_DIR"
        # Downloader logs only model names/status, never URLs or secret values.
        nohup bash /root/h3_server_downloads.sh \
            > "$H3_LOG_DIR/downloads.log" 2>&1 < /dev/null &
        echo "H3: model/LoRA downloader started; see $H3_LOG_DIR/downloads.log"
    else
        echo 'H3: CIVITAI_TOKEN, HF_TOKEN and LORA_URLS are missing; automatic downloads skipped.'
    fi
    # Telegram watcher is deliberately NOT started.
}

if [[ "${1:-}" == "--prepare" ]]; then
    # Vast invokes this after workspace sync, before Supervisor starts.
    export COMFY_DIR="${WORKSPACE:-/workspace}/ComfyUI"
    export H3_LOG_DIR="${WORKSPACE:-/workspace}/dl_logs"
    prepare_h3
    exit 0
fi

if [[ -n "${RUNPOD_POD_ID:-}" ]]; then
    echo 'H3: RunPod detected; using direct startup and container-disk models.'
    # Never copy to or use /workspace (it may be a slow network volume).
    export COMFY_DIR=/opt/workspace-internal/ComfyUI
    export H3_LOG_DIR=/var/log/h3
    test -f "$COMFY_DIR/main.py"
    install -d -m 700 /root/.ssh
    touch /root/.ssh/authorized_keys
    chmod 600 /root/.ssh/authorized_keys
    if [[ -n "${PUBLIC_KEY:-}" ]]; then
        while IFS= read -r public_key; do
            [[ -z "$public_key" ]] && continue
            grep -qxF -- "$public_key" /root/.ssh/authorized_keys || \
                printf '%s\n' "$public_key" >> /root/.ssh/authorized_keys
        done <<< "$PUBLIC_KEY"
    else
        echo 'H3: PUBLIC_KEY is missing; direct SSH needs a configured public key.'
    fi
    mkdir -p /run/sshd
    ssh-keygen -A >/dev/null 2>&1
    /usr/sbin/sshd -o PasswordAuthentication=no -o PermitRootLogin=prohibit-password
    echo 'H3: SSH started on TCP port 22.'
    prepare_h3
    cd "$COMFY_DIR"
    # Foreground container controller: forward shutdown and restart after crashes.
    # This path never invokes Vast boot scripts or Supervisor.
    child=''
    stop_requested=false
    stop_comfy() {
        stop_requested=true
        if [[ -n "$child" ]]; then kill -TERM "$child" 2>/dev/null || true; fi
    }
    trap stop_comfy TERM INT
    while [[ "$stop_requested" == false ]]; do
        /venv/main/bin/python main.py --listen 0.0.0.0 --port 8188 --enable-cors-header &
        child=$!
        result=0
        wait "$child" || result=$?
        if [[ "$stop_requested" == true ]]; then
            wait "$child" 2>/dev/null || true
            break
        fi
        child=''
        echo "H3: ComfyUI exited (code $result); restarting in 5 seconds."
        sleep 5 &
        child=$!
        wait "$child" || true
        child=''
    done
    exit 0
elif [[ -n "${VAST_CONTAINERLABEL:-}" || -n "${CONTAINER_ID:-}" ]]; then
    echo 'H3: Vast detected; starting the normal Vast portal and Supervisor.'
    exec /opt/instance-tools/bin/entrypoint.sh --no-update-portal --no-update-vast "$@"
else
    echo 'H3: platform not detected. Expected RUNPOD_POD_ID or VAST_CONTAINERLABEL/CONTAINER_ID.'
    exit 1
fi
