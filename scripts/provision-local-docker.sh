#!/bin/sh
set -eu
# Called by the operator as root in the existing WSL distribution.
# Refuse to overwrite a pre-existing Docker configuration.
if [ -f /etc/docker/daemon.json ]; then
    cat /etc/docker/daemon.json
    exit 2
fi
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'EOF'
{"userns-remap":"default","features":{"containerd-snapshotter":false},"log-driver":"local"}
EOF
systemctl restart docker
usermod -aG docker durga
docker info --format '{{json .SecurityOptions}}'
redis-cli ping
