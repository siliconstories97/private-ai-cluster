#!/usr/bin/env python3
"""A fake Ollama: a stand-in for the phone, for tests and for practice.

It answers the two Ollama requests Guru uses, with canned replies:
  GET  /api/tags   -> a list of two pretend models
  POST /api/chat   -> a streamed answer, one JSON object per line, like Ollama

It never runs a model, so it is instant and needs no phone. The tests start
it on a free port; you can also run it by hand on the Pi:

    python3 tests/fake_ollama.py 11500

and then point the chat page at it (see docs/learn/10-automatic-checks.md).
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODELS = ["gemma3:1b", "fake-model:latest"]
ANSWER = ["Hello", " from", " the", " fake", " phone", "!"]


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # keep test output quiet

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self.send_json({"models": [{"name": m} for m in MODELS]})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if self.path != "/api/chat":
            return self.send_json({"error": "not found"}, 404)
        length = int(self.headers.get("Content-Length", "0"))
        request = json.loads(self.rfile.read(length))
        self.server.requests.append(request)  # so a test can see what was sent
        if request.get("model") not in MODELS:
            return self.send_json({"error": f"model '{request.get('model')}' not found"}, 404)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for piece in ANSWER:
            line = {"model": request["model"], "message": {"role": "assistant", "content": piece},
                    "done": False}
            self.wfile.write(json.dumps(line).encode() + b"\n")
            self.wfile.flush()
        self.wfile.write(json.dumps({"model": request["model"], "done": True}).encode() + b"\n")


def start(port=0):
    """Start the fake in the background. Port 0 means "any free port".
    Returns the server; its address is server.server_address."""
    server = ThreadingHTTPServer(("127.0.0.1", port), FakeOllama)
    server.daemon_threads = True
    server.requests = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 11500
    srv = start(port)
    print(f"Fake Ollama on http://localhost:{port} (Ctrl+C stops it)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
