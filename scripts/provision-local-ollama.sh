#!/bin/sh
set -eu
mkdir -p /var/cache/codepulse /opt/codepulse-ollama
archive=/var/cache/codepulse/ollama-0.40.19.tar.zst
if [ ! -f "$archive" ]; then
    curl -fLsS --retry 3 https://github.com/ollama/ollama/releases/download/v0.40.19/ollama-linux-amd64.tar.zst -o "$archive"
fi
actual=$(sha256sum "$archive" | cut -d ' ' -f 1)
test "$actual" = 8eb99f9dd91c82f4c51a2c891415bfbdf07bd43f627d82514c47dfd613d2070f
echo "Official Ollama installer SHA-256 verified: $actual"
tar --zstd -tf "$archive" > /var/cache/codepulse/ollama-files.txt
head -40 /var/cache/codepulse/ollama-files.txt
# Install the binary and CPU backend only; omit unused CUDA/ROCm libraries.
tar --zstd -xf "$archive" -C /opt/codepulse-ollama --wildcards 'bin/ollama' 'lib/ollama/libggml*' 'lib/ollama/libllama*' --no-wildcards-match-slash
