#!/bin/sh
# Installs everything the app needs outside /app: here, the Node.js toolchain. The environment
# image and the verifier image both run this file, so the agent's code and the task check run
# on the same pinned runtime. Dependencies under /app (node_modules, from `npm ci` in the
# Dockerfile) reach the verifier with /app.
# The fetch step, after `COPY app /app`:
#   RUN cd /app && npm ci --omit=dev --no-audit --no-fund
# Pin the version and both sha256s from
# https://nodejs.org/dist/v<VERSION>/SHASUMS256.txt.
set -eu
VERSION=22.12.0
case "$(dpkg --print-architecture)" in
  amd64) ARCH=x64;   SHA=e05a4d65232ae2b27b3d77da2e368522fb46b923335b8e0d5f77624c32484044 ;;
  arm64) ARCH=arm64; SHA=9e7905fdee722f9650a03ae644b51c4c6effd3b98ac93c588700072ab35c9ddb ;;
esac
python3 - "$VERSION" "$ARCH" "$SHA" <<'PY'
import hashlib, sys, urllib.request
version, arch, sha = sys.argv[1:]
url = f"https://nodejs.org/dist/v{version}/node-v{version}-linux-{arch}.tar.gz"
data = urllib.request.urlopen(url, timeout=300).read()
assert hashlib.sha256(data).hexdigest() == sha, f"sha256 mismatch for {url}"
open("/tmp/node.tar.gz", "wb").write(data)
PY
tar -xzf /tmp/node.tar.gz -C /usr/local --strip-components=1 --no-same-owner
rm /tmp/node.tar.gz
node --version
