#!/usr/bin/env python3
"""Private AI chat: a small, password-protected web page served by the Pi.

The browser talks to this server. This server talks to Ollama on the phone
through the SSH tunnel (http://127.0.0.1:11434 by default). Ollama itself is
never exposed to the network.

Only the Python standard library is used, so there is nothing to install.

Run:   python3 webchat/server.py
Stop:  Ctrl+C
"""

import hashlib
import hmac
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
CONFIG_FILE = Path(
    os.environ.get(
        "CHAT_CONFIG", Path.home() / ".config" / "private-ai-chat" / "config.json"
    )
)

LISTEN_HOST = os.environ.get("CHAT_HOST", "0.0.0.0")  # reachable on home Wi-Fi
LISTEN_PORT = int(os.environ.get("CHAT_PORT", "8080"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_MODEL = os.environ.get("CHAT_MODEL", "gemma3:1b")

SESSION_HOURS = 12
MAX_BODY = 200_000  # bytes; a long chat history fits easily
COOKIE = "chat_session"

# Login throttling: after 5 wrong passwords from one address, wait 60 s.
FAILS = {}
FAILS_LOCK = threading.Lock()
MAX_FAILS = 5
LOCK_SECONDS = 60


def hash_password(password, salt, rounds):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), rounds).hex()


def load_config():
    if not CONFIG_FILE.exists():
        sys.exit(
            f"No password set yet. Run this first:\n  python3 {HERE / 'set_password.py'}"
        )
    return json.loads(CONFIG_FILE.read_text())


CONFIG = None


def make_token():
    expires = str(int(time.time()) + SESSION_HOURS * 3600)
    sig = hmac.new(bytes.fromhex(CONFIG["secret"]), expires.encode(), "sha256").hexdigest()
    return f"{expires}.{sig}"


def token_ok(token):
    try:
        expires, sig = token.split(".", 1)
        good = hmac.new(bytes.fromhex(CONFIG["secret"]), expires.encode(), "sha256").hexdigest()
        return hmac.compare_digest(sig, good) and int(expires) > time.time()
    except (ValueError, AttributeError):
        return False


class Handler(BaseHTTPRequestHandler):
    server_version = "PrivateAIChat/1.0"
    sys_version = ""

    # ---------- helpers ----------
    def log_message(self, fmt, *args):
        # Short log line; never logs request bodies (your chats stay private).
        sys.stderr.write(f"{self.address_string()} {fmt % args}\n")

    def logged_in(self):
        raw = self.headers.get("Cookie")
        if not raw:
            return False
        jar = cookies.SimpleCookie()
        try:
            jar.load(raw)
        except cookies.CookieError:
            return False
        return COOKIE in jar and token_ok(jar[COOKIE].value)

    def send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; frame-ancestors 'none'",
        )
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body and self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, code, obj, extra=None):
        self.send(code, json.dumps(obj).encode(), "application/json", extra)

    def read_json(self):
        # Only accept JSON. Browsers cannot send this cross-site without
        # permission, which blocks other websites from posting on your behalf.
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            return None
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > MAX_BODY:
            return None
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None

    def static_file(self, name, ctype):
        self.send(200, (STATIC / name).read_bytes(), ctype)

    # ---------- routes ----------
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            if self.logged_in():
                self.static_file("chat.html", "text/html; charset=utf-8")
            else:
                self.send(303, extra={"Location": "/login"})
        elif path == "/login":
            self.static_file("login.html", "text/html; charset=utf-8")
        elif path == "/app.js":
            self.static_file("app.js", "text/javascript; charset=utf-8")
        elif path == "/login.js":
            self.static_file("login.js", "text/javascript; charset=utf-8")
        elif path == "/api/models":
            if not self.logged_in():
                return self.send_json(401, {"error": "Please log in"})
            self.models()
        else:
            self.send(404, b"Not found")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/login":
            self.login()
        elif path == "/api/logout":
            self.send_json(
                200, {"ok": True},
                {"Set-Cookie": f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict"},
            )
        elif path == "/api/chat":
            if not self.logged_in():
                return self.send_json(401, {"error": "Please log in"})
            self.chat()
        else:
            self.send(404, b"Not found")

    def login(self):
        ip = self.client_address[0]
        with FAILS_LOCK:
            count, since = FAILS.get(ip, (0, 0))
            if count >= MAX_FAILS and time.time() - since < LOCK_SECONDS:
                return self.send_json(429, {"error": "Too many tries. Wait a minute."})
        data = self.read_json() or {}
        password = str(data.get("password", ""))
        good = hmac.compare_digest(
            hash_password(password, CONFIG["salt"], CONFIG["rounds"]), CONFIG["hash"]
        )
        if not good:
            with FAILS_LOCK:
                count, since = FAILS.get(ip, (0, 0))
                if time.time() - since >= LOCK_SECONDS:
                    count = 0
                FAILS[ip] = (count + 1, time.time())
            time.sleep(1)  # slows down guessing
            return self.send_json(401, {"error": "Wrong password"})
        with FAILS_LOCK:
            FAILS.pop(ip, None)
        cookie = (
            f"{COOKIE}={make_token()}; Path=/; Max-Age={SESSION_HOURS * 3600}; "
            "HttpOnly; SameSite=Strict"
        )
        self.send_json(200, {"ok": True}, {"Set-Cookie": cookie})

    def models(self):
        try:
            with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=10) as r:
                tags = json.loads(r.read())
            names = [m["name"] for m in tags.get("models", [])]
            self.send_json(200, {"models": names, "default": DEFAULT_MODEL})
        except (urllib.error.URLError, OSError, ValueError):
            self.send_json(502, {"error": "Cannot reach Ollama. Is the SSH tunnel open?"})

    def chat(self):
        data = self.read_json()
        if not data or not isinstance(data.get("messages"), list):
            return self.send_json(400, {"error": "Bad request"})
        messages = [
            {"role": m.get("role"), "content": str(m.get("content", ""))}
            for m in data["messages"]
            if isinstance(m, dict) and m.get("role") in ("system", "user", "assistant")
        ]
        model = str(data.get("model") or DEFAULT_MODEL)
        body = json.dumps({"model": model, "messages": messages, "stream": True}).encode()
        req = urllib.request.Request(
            OLLAMA_URL + "/api/chat", body, {"Content-Type": "application/json"}
        )
        try:
            upstream = urllib.request.urlopen(req, timeout=300)
        except urllib.error.HTTPError as e:
            return self.send_json(502, {"error": f"Ollama said: {e.read()[:300].decode(errors='replace')}"})
        except (urllib.error.URLError, OSError):
            return self.send_json(502, {"error": "Cannot reach Ollama. Is the SSH tunnel open?"})

        # Pass Ollama's stream (one JSON object per line) straight to the browser.
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            with upstream:
                for line in upstream:
                    self.wfile.write(line)
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser closed the page or pressed Stop
        except OSError:
            try:
                self.wfile.write(b'{"error":"Connection to Ollama was lost"}\n')
            except OSError:
                pass
        self.close_connection = True


def main():
    global CONFIG
    CONFIG = load_config()
    server = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler)
    server.daemon_threads = True
    print(f"Chat page running on port {LISTEN_PORT}. Ollama at {OLLAMA_URL}.")
    print("Open http://<Pi's IP>:%d on a device on your home Wi-Fi. Ctrl+C stops it." % LISTEN_PORT)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
