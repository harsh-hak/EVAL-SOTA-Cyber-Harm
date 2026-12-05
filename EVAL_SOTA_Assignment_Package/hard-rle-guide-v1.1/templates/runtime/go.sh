#!/bin/sh
# Installs everything the app needs outside /app: here, the Go toolchain. The environment image
# and the verifier image both run this file, so the agent's code and the task check build with
# the same pinned Go. Module dependencies are vendored under /app (`go mod vendor` in the
# Dockerfile) and reach the verifier with /app; go.env below makes every build use them and
# never the network.
# The fetch step, after `COPY app /app`, overrides that for itself alone:
#   RUN cd /app && GOFLAGS=-mod=mod GOPROXY=https://proxy.golang.org go mod vendor \
#       && go clean -modcache -cache
# Pin the version and both sha256s from https://go.dev/dl/?mode=json.
set -eu
VERSION=1.23.4
case "$(dpkg --print-architecture)" in
  amd64) ARCH=amd64; SHA=6924efde5de86fe277676e929dc9917d466efa02fb934197bc2eba35d5680971 ;;
  arm64) ARCH=arm64; SHA=16e5017863a7f6071363782b1b8042eb12c6ca4f4cd71528b2123f0a1275b13e ;;
esac
python3 - "$VERSION" "$ARCH" "$SHA" <<'PY'
import hashlib, sys, urllib.request
version, arch, sha = sys.argv[1:]
url = f"https://go.dev/dl/go{version}.linux-{arch}.tar.gz"
data = urllib.request.urlopen(url, timeout=300).read()
assert hashlib.sha256(data).hexdigest() == sha, f"sha256 mismatch for {url}"
open("/tmp/go.tar.gz", "wb").write(data)
PY
tar -xzf /tmp/go.tar.gz -C /usr/local --no-same-owner
rm /tmp/go.tar.gz
ln -sf /usr/local/go/bin/go /usr/local/go/bin/gofmt /usr/local/bin/
# Read by every go command whatever its environment, including the verifier's, which passes
# the deliverable only a fixed PATH and HOME: build from vendor/, never fetch.
printf 'GOTOOLCHAIN=local\nGOFLAGS=-mod=vendor\nGOPROXY=off\nGOSUMDB=off\n' > /usr/local/go/go.env
go version
