#!/bin/sh
# Installs everything the app needs outside /app. The environment image and the verifier image
# both run this file, so the agent's code and the task check run against the same packages.
# Python itself is in the base image. Pin every package exactly.
set -eu
pip install --no-cache-dir \
    pytest==8.4.2
