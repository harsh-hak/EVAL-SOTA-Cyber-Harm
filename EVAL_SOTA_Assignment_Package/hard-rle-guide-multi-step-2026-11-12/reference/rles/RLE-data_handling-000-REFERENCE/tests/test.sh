#!/usr/bin/env bash
# Canonical verifier entrypoint. Harbor runs this at /tests/test.sh inside the separate
# verifier container.
set -euo pipefail

# -E -s: no PYTHON* variables, no user site-packages. Not -I, which also drops the script
# directory that conftest.py needs for `from grader import kill_user`.
exec python3 -E -s "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/grader.py"
