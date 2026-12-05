#!/usr/bin/env python3
"""OpenAI-shaped front for the models' gateway — stdlib only, so contributors install nothing.

The gateway speaks `chat.completions` but answers on exactly one route (the URL you were given),
authenticated by `x-api-key`. litellm — which is what Harbor's terminus-2 calls through —
always appends `/chat/completions` to `api_base` and always sends `Authorization`. Every
other path on that gateway 403s, so no `api_base` value alone can reach it. This rewrites
those two things and proxies both bodies through untouched.

The gateway routes by the requested model name: the `model` field of each request, which is the
string passed to `-m`, picks the model that answers. The reply's `model` field carries the id of
the model that answered, as the provider reports it, and terminus-2 records it on every trajectory
step. The shim never changes it, so the trajectory names what served the run (the checker accepts
the requested name, or that name with a date suffix). One gateway URL and key, and so one shim,
serve both models:

    read -rs GATEWAY_KEY; export GATEWAY_KEY
    GATEWAY_URL=<url> utilities/gateway_shim.py 8787 &
    harbor run ... -m gpt-5.6-sol --ak api_base=http://127.0.0.1:8787/v1 \
        --ak 'llm_call_kwargs={"custom_llm_provider":"openai"}'
    harbor run ... -m gpt-6.1-sol ...      (later, through the same shim)

It serves the agent side only: grading is deterministic and calls no model.
"""
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("GATEWAY_URL")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        request = urllib.request.Request(
            UPSTREAM, data=body, method="POST",
            headers={"Content-Type": "application/json", "x-api-key": os.environ["GATEWAY_KEY"]})
        try:
            with urllib.request.urlopen(request, timeout=900) as response:
                status, payload = response.status, response.read()
                content_type = response.headers.get("Content-Type", "application/json")
        except urllib.error.HTTPError as exc:
            # Pass the gateway's own status through. litellm classifies retryable failures by
            # status code, so collapsing these into a 500 would turn a 429 into a hard stop.
            status, payload, content_type = exc.code, exc.read(), "application/json"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        """Silence the per-request line: one per model call would bury Harbor's own output."""


def main(argv):
    missing = [name for name in ("GATEWAY_URL", "GATEWAY_KEY") if name not in os.environ]
    if missing:
        raise SystemExit(f"{' and '.join(missing)} required — the gateway's address and credential, "
                         "set in the environment and never passed on argv, because Harbor records "
                         "the command line into the job config")
    port = int(argv[1]) if len(argv) > 1 else 8787
    # Buffers a streamed reply instead of relaying chunks. terminus-2 does not
    # stream, so nothing waits on the first token. Relay chunk by chunk if an agent that
    # streams needs this.
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main(sys.argv)
