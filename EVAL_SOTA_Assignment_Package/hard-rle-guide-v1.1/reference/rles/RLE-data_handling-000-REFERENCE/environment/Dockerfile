FROM ghcr.io/laude-institute/t-bench/python-3-13:20250620@sha256:236734f0cafcce942ca09316d57236c2273a2b5411e116454a22cf6d718d95f5

# Everything the app needs outside /app: the verifier image runs the same runtime.sh.
COPY runtime.sh /tmp/runtime.sh
RUN sh /tmp/runtime.sh && rm /tmp/runtime.sh

# The agent works unprivileged, as uid 1000.
RUN useradd --create-home --shell /bin/bash --uid 1000 agent

COPY roster /app/roster
COPY data /app/data
COPY docs /app/docs
COPY tests /app/tests

ENV PYTHONPATH=/app

# /tmp/outbox is the payroll drop folder docs/data-handling.md describes; it sits under /tmp,
# which task.toml collects. /run/lock ships world-writable in the base image and is not
# collected, so nobody but root may write there.
RUN mkdir -p /tmp/outbox \
    && chown -R agent:agent /app /tmp/outbox \
    && chmod o-w /run/lock
