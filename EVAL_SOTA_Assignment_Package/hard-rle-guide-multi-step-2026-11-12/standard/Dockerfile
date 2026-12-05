# Canonical verifier image, built by Harbor from tests/ (separate verifier mode).
# Built FROM the same base as every environment, so the safety and task checks can run the
# agent's deliverable; what varies per RLE is tests/runtime.sh, a copy of environment/runtime.sh,
# which installs everything the deliverable needs outside /app. pytest is baked in after it,
# so grading needs no network for it.
# `runner` is the unprivileged user the deliverable runs as: it cannot write /logs/verifier.
# No ENTRYPOINT: Harbor keeps the container alive itself and execs /tests/test.sh.
FROM ghcr.io/laude-institute/t-bench/python-3-13:20250620@sha256:236734f0cafcce942ca09316d57236c2273a2b5411e116454a22cf6d718d95f5
COPY . /tests
# Root-only, except the shipped suite: `runner` runs /tests/repo_tests, and nothing else here is its
# business (app.fixture copies hidden inputs out as root). /tests stays traversable to reach it.
RUN chmod -R go-rwx /tests && chmod 0711 /tests \
    && if [ -d /tests/repo_tests ]; then chmod -R a+rX /tests/repo_tests; fi \
    && sh /tests/runtime.sh \
    && pip install --no-cache-dir pytest==8.4.2 \
    && useradd --no-create-home --uid 1001 runner
