# syntax=docker/dockerfile:1
# No keys, tokens, plaintext nodes, or user models are build inputs.
FROM vastai/comfy:v0.46.0-cuda-13.2-py312
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
USER root

# Fail instead of guessing if the base layout changes.
RUN test -f /opt/workspace-internal/ComfyUI/main.py && \
    test -x /venv/main/bin/python && \
    test -f /etc/vast_boot.d/36-sync-workspace.sh && \
    test -f /etc/vast_boot.d/65-supervisor-launch.sh
RUN apt-get update && apt-get install -y --no-install-recommends \
    aria2 ffmpeg gnupg ca-certificates git openssh-server && rm -rf /var/lib/apt/lists/*

# Every COPY is explicit. The allowlist .dockerignore is a second boundary.
COPY install_nodes.py /opt/h3/install_nodes.py
RUN /venv/main/bin/python /opt/h3/install_nodes.py

# The original launcher installs requirements on restarts. Remove only that
# install command; retain the base logging, environment, supervisor and portal.
RUN /venv/main/bin/python - <<'PY'
from pathlib import Path
p = Path('/opt/supervisor-scripts/comfyui.sh')
s = p.read_text()
line = '    uv pip --no-cache-dir install -r requirements.txt'
assert s.count(line) == 1, 'Base launcher changed; review before building'
p.write_text(s.replace(line, '    : # H3: dependencies were installed at image build time'))
PY
# The base ComfyUI provisioner is unnecessary; all dependencies are built above.
# Boot stage 95 still clears the provisioning blocker and starts services.
RUN rm -f /provisioning.yaml

COPY h3sm.enc /opt/h3/h3sm.enc
COPY start.sh unlock_node.py download_models.py /opt/h3/
COPY h3_server_downloads.sh tg_watcher.py /root/
COPY h3_progress/__init__.py /opt/workspace-internal/ComfyUI/custom_nodes/h3_progress/__init__.py
# Stage 60 is after workspace sync (36), before Supervisor starts (65).
RUN printf '%s\n' '#!/bin/bash' 'bash /opt/h3/start.sh --prepare' \
      > /etc/vast_boot.d/60-h3.sh && \
    chmod 755 /opt/h3/start.sh /root/h3_server_downloads.sh && \
    chmod 644 /opt/h3/h3sm.enc && \
    /venv/main/bin/python -m compileall -q /opt/h3 && \
    bash -n /opt/h3/start.sh /root/h3_server_downloads.sh

# Preserve Vast's authenticated routing: external 8188 -> internal 18188.
# RunPod gets a direct 8188 listener selected in start.sh, with no port collision.
ENV PORTAL_CONFIG="localhost:1111:11111:/:Instance Portal|localhost:8188:18188:/:ComfyUI|localhost:8080:18080:/:Jupyter" \
    OPEN_BUTTON_PORT="1111"
EXPOSE 8188 8080 1111 22
ENTRYPOINT ["/opt/h3/start.sh"]
CMD []
