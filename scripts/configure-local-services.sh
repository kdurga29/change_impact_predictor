#!/bin/sh
set -eu
test -x /opt/codepulse-ollama/bin/ollama
id ollama >/dev/null 2>&1 || useradd --system --home-dir /var/lib/ollama --create-home --shell /usr/sbin/nologin ollama
mkdir -p /var/lib/ollama/models
# Preserve the already downloaded originals. No network or model execution here.
cp -an /home/durga/.ollama/models/. /var/lib/ollama/models/
chown -R ollama:ollama /var/lib/ollama
cat > /etc/systemd/system/codepulse-ollama.service <<'EOF'
[Unit]
Description=CodePulse local CPU Ollama runtime
After=network-online.target

[Service]
User=ollama
Group=ollama
WorkingDirectory=/var/lib/ollama
ExecStart=/opt/codepulse-ollama/bin/ollama serve
Environment=OLLAMA_HOST=127.0.0.1:11434
Environment=OLLAMA_NUM_PARALLEL=1
Environment=OLLAMA_MAX_LOADED_MODELS=1
Environment=OLLAMA_CONTEXT_LENGTH=4096
Environment=OLLAMA_MAX_QUEUE=4
Environment=OLLAMA_KEEP_ALIVE=2m
Environment=OLLAMA_NO_CLOUD=1
Environment=OLLAMA_MODELS=/var/lib/ollama/models
Environment=LLAMA_ARG_CACHE_RAM=128
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=/var/lib/ollama
MemoryMax=2200M
MemorySwapMax=512M
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
# Do not consume laptop RAM just because WSL starts. The full-AI supervisor
# starts the integration services it needs; light-AI starts only Ollama on the
# first model request and stops it after its idle window. Disabling does not stop
# any service that is already active.
systemctl disable codepulse-ollama docker redis-server
echo 'Local services configured for on-demand startup; active services were not stopped.'
