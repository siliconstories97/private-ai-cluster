#!/usr/bin/env python3
"""Guru, the private AI chat: a small, password-protected web page served by the Pi.

Each person logs in with their own name (see users.py) and sees only their
own chats and Memory.

The browser talks to this server. This server talks to Ollama on each phone
through that phone's SSH tunnel. The phones and their Pi ports are listed in
~/.config/private-ai/phones.conf (for example "node1 11434"), so the page can
offer a phone menu. Ollama itself is never exposed to the network.

Only the Python standard library is used, so there is nothing to install.

Run:   python3 webchat/server.py
Stop:  Ctrl+C
"""

import hmac
import json
import os
import re
import secrets
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import store  # saved chats and the Memory list (webchat/store.py)
import users  # who may log in (webchat/users.py)

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
CONFIG_FILE = Path(
    os.environ.get(
        "CHAT_CONFIG", Path.home() / ".config" / "private-ai-chat" / "config.json"
    )
)

LISTEN_HOST = os.environ.get("CHAT_HOST", "0.0.0.0")  # reachable on home Wi-Fi
LISTEN_PORT = int(os.environ.get("CHAT_PORT", "8080"))
# HTTPS: the certificate and its private key, made by scripts/pi/make-chat-cert.sh.
# With both set, the page is served as https:// and nobody on the Wi-Fi can
# read the password, the login cookie or the chats. CHAT_CA is the home
# certificate authority's public certificate, offered at /ca.crt so each
# iPad or phone can be told to trust it once. See docs/guides/https-at-home.md.
CERT_FILE = os.environ.get("CHAT_CERT", "")
KEY_FILE = os.environ.get("CHAT_KEY", "")
CA_FILE = os.environ.get("CHAT_CA", "")
TLS = bool(CERT_FILE)
PHONES_CONF = Path(
    os.environ.get(
        "PHONES_CONF", Path.home() / ".config" / "private-ai" / "phones.conf"
    )
)
# Setting OLLAMA_URL skips phones.conf and uses that one address.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "").rstrip("/")
DEFAULT_MODEL = os.environ.get("CHAT_MODEL", "gemma3:1b")
# How much of a chat is sent to the model, in characters (about 4 per token).
# gemma3 on the phone reads about 4096 tokens at once, and needs room left
# over to write its answer, so only the newest messages that fit are sent.
CONTEXT_CHARS = int(os.environ.get("CHAT_CONTEXT_CHARS", "8000"))

SYSTEM_PROMPT = (
    "You are Guru, a helpful assistant running privately on the user's own "
    "phone. Answer clearly and briefly."
)

# The page's files, and the type the browser is told each one is.
STATIC_FILES = {
    "/app.js": "text/javascript; charset=utf-8",
    "/login.js": "text/javascript; charset=utf-8",
    "/markdown.js": "text/javascript; charset=utf-8",
    "/theme.js": "text/javascript; charset=utf-8",
    "/style.css": "text/css; charset=utf-8",
    "/icon.svg": "image/svg+xml",
    "/apple-touch-icon.png": "image/png",
    # The serif font (Source Serif 4), stored here so it works with no internet.
    "/fonts/source-serif-4.woff2": "font/woff2",
    "/fonts/source-serif-4-italic.woff2": "font/woff2",
}

SESSION_HOURS = 12
# HttpOnly: page scripts can't read the cookie. SameSite=Strict: other
# websites can't make your browser send it. Secure (only with HTTPS): the
# browser never sends it over plain, readable http://.
COOKIE_FLAGS = "HttpOnly; SameSite=Strict" + ("; Secure" if TLS else "")
MAX_BODY = 200_000  # bytes; a long chat history fits easily
COOKIE = "chat_session"

# Login throttling: after 5 wrong passwords from one address, wait 60 s.
FAILS = {}
FAILS_LOCK = threading.Lock()
MAX_FAILS = 5
LOCK_SECONDS = 60


def load_config():
    """The cookie-signing key. Stops with a clear message if nobody can log in yet."""
    config = users.read_config(CONFIG_FILE)
    if not users.load_people(USERS_FILE):
        if {"salt", "hash"} <= config.keys():
            sys.exit(
                "Guru now gives each person their own login. Turn the old password into yours "
                f"(your chats and Memory move with it):\n  python3 {HERE / 'users.py'} migrate YOURNAME"
            )
        sys.exit(f"Nobody can log in yet. Add yourself first:\n  python3 {HERE / 'users.py'} add YOURNAME")
    if not config.get("secret"):
        config = users.ensure_secret(CONFIG_FILE)
    return config


USERS_FILE = CONFIG_FILE.with_name("users.json")
_PEOPLE = {"mtime": None, "people": {}}
_PEOPLE_LOCK = threading.Lock()


def people():
    """Everyone who may log in. users.json is read again whenever it changes,
    so adding or removing a person works without restarting Guru."""
    try:
        mtime = USERS_FILE.stat().st_mtime_ns
    except OSError:
        mtime = None
    with _PEOPLE_LOCK:
        if mtime != _PEOPLE["mtime"]:
            _PEOPLE["people"], _PEOPLE["mtime"] = users.load_people(USERS_FILE), mtime
        return _PEOPLE["people"]


CONFIG = None
PHONES = {}  # phone name -> Ollama address on the Pi, in phones.conf order

NAME_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")


def load_phones(conf=PHONES_CONF, override=OLLAMA_URL):
    """Read phones.conf ("NAME PORT" per line) into {name: url}.

    Each name and each port must be unique, the same rule the tunnel follows.
    With no file, fall back to one phone on the usual port 11434.
    """
    if override:
        return {"phone": override}
    if not conf.exists():
        return {"phone": "http://127.0.0.1:11434"}
    phones, ports = {}, set()
    for n, raw in enumerate(conf.read_text().splitlines(), 1):
        line = raw.split("#", 1)[0].split()
        if not line:
            continue
        if len(line) != 2 or not NAME_OK.match(line[0]) or not line[1].isdigit():
            sys.exit(f"{conf} line {n}: expected 'NAME PORT', got: {raw.strip()}")
        name, port = line[0], int(line[1])
        if not 1024 <= port <= 65535:
            sys.exit(f"{conf} line {n}: port {port} must be 1024 to 65535")
        if name in phones or port in ports:
            sys.exit(f"{conf} line {n}: name '{name}' or port {port} is used twice")
        phones[name] = f"http://127.0.0.1:{port}"
        ports.add(port)
    if not phones:
        sys.exit(f"{conf} lists no phones. Add a line like: node1 11434")
    return phones


def port_owner(port):
    """Name of the program listening on this Pi port, "" if none, None if unknown.

    Uses `ss`, which lists listening ports. The tunnel's port should belong
    to "ssh". Anything else (such as an Ollama installed on the Pi itself)
    would answer instead of the phone.
    """
    try:
        out = subprocess.run(
            ["ss", "-Hltnp", f"sport = :{port}"],
            capture_output=True, text=True, timeout=2,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if not out.strip():
        return ""
    found = re.search(r'users:\(\("([^"]+)"', out)
    return found.group(1) if found else "another user's program"


def not_tunnel(url):
    """An error message if this Pi port is held by something other than the
    SSH tunnel (so the phone would not be the one answering), else None."""
    port = urlsplit(url).port
    if not url.startswith("http://127.0.0.1:") or port is None:
        return None  # a custom OLLAMA_URL: nothing to check
    owner = port_owner(port)
    if owner in (None, "ssh", ""):
        return None  # unknown, the tunnel, or closed (then Ollama is unreachable anyway)
    return (
        f"Port {port} on the Pi is used by '{owner}', not by the phone's tunnel. "
        "Is Ollama installed on the Pi? (sudo systemctl disable --now ollama)"
    )


def phone_up(url, timeout=2):
    """True if the phone's Ollama answers through its own SSH tunnel."""
    if not_tunnel(url):
        return False
    try:
        with urllib.request.urlopen(url + "/api/tags", timeout=timeout) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def phones_status():
    """[{"name": ..., "up": True/False}] for every phone, checked in parallel."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        checks = {name: pool.submit(phone_up, url) for name, url in PHONES.items()}
    return [{"name": name, "up": c.result()} for name, c in checks.items()]


def unreachable(phone):
    return f"Cannot reach Ollama on {phone or 'the phone'}. Is its SSH tunnel open?"


def phone_url(name):
    """The Ollama address for a phone name; the first phone if none is given.

    Only names from phones.conf are accepted, so the browser can never make
    this server connect to an address of its choosing.
    """
    if not name:
        return next(iter(PHONES.values()))
    return PHONES.get(name)


def build_prompt(messages, memory):
    """What the model is sent: who it is, the Memory list, then the newest
    messages that fit in CONTEXT_CHARS. The full chat is still saved."""
    system = SYSTEM_PROMPT
    if memory:
        system += "\n\nThings the user asked you to remember:\n" + "\n".join(
            f"- {m}" for m in memory
        )
    kept, used = [], len(system)
    for m in reversed(messages):
        if kept and used + len(m["content"]) > CONTEXT_CHARS:
            break  # older messages don't fit; the newest one is always sent
        kept.append(m)
        used += len(m["content"])
    return [{"role": "system", "content": system}] + kept[::-1]


# Logged-out sessions. Each login cookie holds "name.expiry.random.signature". The
# signature alone proves a cookie was made here, so "Log out" also writes the
# cookie's signature into this list, and a listed cookie is refused, even if
# someone copied it before you logged out. An entry is dropped once that
# cookie would have expired anyway, so the list stays small. It is saved next
# to the password config, so a restart doesn't bring logged-out cookies back.
REVOKED_FILE = CONFIG_FILE.with_name("revoked.json")
REVOKED = {}  # signature -> expiry time
REVOKED_LOCK = threading.Lock()


def _sign(text, salt):
    # The person's password salt is signed in too. A new password gets a new
    # salt, so changing someone's password logs out all their old cookies.
    return hmac.new(bytes.fromhex(CONFIG["secret"]), f"{text}.{salt}".encode(), "sha256").hexdigest()


def make_token(name):
    """A new login cookie value for this person. The name is inside the
    signed part, so nobody can edit a cookie to become someone else. The
    random part makes every login different, so logging out on one device
    never logs out another."""
    body = f"{name}.{int(time.time()) + SESSION_HOURS * 3600}.{secrets.token_hex(8)}"
    return f"{body}.{_sign(body, people()[name]['salt'])}"


def token_parts(token):
    """(name, expiry, signature) of a genuine, unexpired cookie of someone who
    may still log in, else None."""
    try:
        name, expires, nonce, sig = token.split(".")
        login = people().get(name)
        if not login:
            return None  # unknown, or removed with users.py remove
        good = hmac.compare_digest(sig, _sign(f"{name}.{expires}.{nonce}", login["salt"]))
        if good and int(expires) > time.time():
            return name, int(expires), sig
    except (ValueError, AttributeError):
        pass
    return None


def token_user(token):
    """The logged-in person's name for this cookie, or None."""
    parts = token_parts(token)
    if not parts:
        return None
    with REVOKED_LOCK:
        return None if parts[2] in REVOKED else parts[0]


def load_revoked(path=None):
    """The saved logged-out list, without entries that have expired."""
    try:
        data = json.loads((path or REVOKED_FILE).read_text())
    except (OSError, ValueError):
        return {}
    now = time.time()
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, (int, float)) and v > now}


def revoke(token):
    """Log this cookie out for good. Only genuine cookies are listed, so a
    stranger can't fill the list with junk."""
    parts = token_parts(token)
    if not parts:
        return False
    _, expires, sig = parts
    now = time.time()
    with REVOKED_LOCK:
        REVOKED[sig] = expires
        for k in [k for k, v in REVOKED.items() if v <= now]:
            del REVOKED[k]
        tmp = REVOKED_FILE.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(REVOKED, f)
        os.replace(tmp, REVOKED_FILE)
    return True


class Handler(BaseHTTPRequestHandler):
    server_version = "PrivateAIChat/1.0"
    sys_version = ""

    # ---------- helpers ----------
    def log_message(self, fmt, *args):
        # Short log line; never logs request bodies (your chats stay private).
        sys.stderr.write(f"{self.address_string()} {fmt % args}\n")

    def session_token(self):
        """The login cookie's value from this request, or ""."""
        raw = self.headers.get("Cookie")
        if not raw:
            return ""
        jar = cookies.SimpleCookie()
        try:
            jar.load(raw)
        except cookies.CookieError:
            return ""
        return jar[COOKIE].value if COOKIE in jar else ""

    def user(self):
        """Who is logged in on this request, or None. Every chat and Memory
        call below uses this name, never a name sent by the browser."""
        return token_user(self.session_token())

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
        user = self.user()
        if path == "/":
            if user:
                self.static_file("chat.html", "text/html; charset=utf-8")
            else:
                self.send(303, extra={"Location": "/login"})
        elif path == "/login":
            self.static_file("login.html", "text/html; charset=utf-8")
        elif path == "/ca.crt" and CA_FILE:
            # The home certificate authority's PUBLIC certificate (never its
            # key), so a new device can download it and trust it once.
            self.send(200, Path(CA_FILE).read_bytes(), "application/x-x509-ca-cert")
        elif path in STATIC_FILES:
            # Only these fixed files can be fetched, never any other path.
            self.static_file(path[1:], STATIC_FILES[path])
        elif path == "/api/register":
            # The login page asks this to know whether to show "Create an account".
            self.send_json(200, {"open": users.signup_open(CONFIG_FILE)})
        elif path.startswith("/api/") and not user:
            return self.send_json(401, {"error": "Please log in"})
        elif path == "/api/me":
            self.send_json(200, {"user": user})
        elif path == "/api/chats":
            self.send_json(200, {"chats": store.list_chats(user)})
        elif path.startswith("/api/chats/"):
            chat = store.get_chat(user, path.rsplit("/", 1)[1])
            if not chat:
                return self.send_json(404, {"error": "Chat not found"})
            self.send_json(200, chat)
        elif path == "/api/memory":
            self.send_json(200, {"memory": store.get_memory(user)})
        elif path == "/api/phones":
            self.send_json(200, {"phones": phones_status()})
        elif path == "/api/models":
            query = parse_qs(urlsplit(self.path).query)
            self.models(query.get("phone", [""])[0])
        else:
            self.send(404, b"Not found")

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/login":
            self.login()
        elif path == "/api/register":
            self.register()
        elif path == "/api/forgot/question":
            self.forgot_question()
        elif path == "/api/forgot":
            self.forgot()
        elif path == "/api/logout":
            revoke(self.session_token())  # this cookie stops working everywhere
            self.send_json(
                200, {"ok": True},
                {"Set-Cookie": f"{COOKIE}=; Path=/; Max-Age=0; {COOKIE_FLAGS}"},
            )
        elif path.startswith("/api/") and not (user := self.user()):
            return self.send_json(401, {"error": "Please log in"})
        elif path == "/api/chat":
            self.chat(user)
        elif path == "/api/chats":
            data = self.read_json() or {}
            chat = store.create_chat(user, data.get("title", ""))
            if not chat:
                return self.send_json(400, {"error": "Too many saved chats. Delete some first."})
            self.send_json(200, {"id": chat["id"], "title": chat["title"]})
        elif m := re.fullmatch(r"/api/chats/([0-9a-f]{16})/(rename|delete)", path):
            data = self.read_json() or {}
            if m[2] == "rename":
                ok = store.rename_chat(user, m[1], data.get("title", ""))
            else:
                ok = store.delete_chat(user, m[1])
            self.send_json(200 if ok else 404, {"ok": ok})
        elif path == "/api/memory":
            data = self.read_json()
            if not data or not isinstance(data.get("memory"), list):
                return self.send_json(400, {"error": "Bad request"})
            self.send_json(200, {"memory": store.set_memory(user, data["memory"])})
        else:
            self.send(404, b"Not found")

    # ---------- logging in, registering, forgot password ----------
    def too_many_tries(self):
        """True (and answers 429) if this device made too many wrong tries."""
        with FAILS_LOCK:
            count, since = FAILS.get(self.client_address[0], (0, 0))
            if count >= MAX_FAILS and time.time() - since < LOCK_SECONDS:
                self.send_json(429, {"error": "Too many tries. Wait a minute."})
                return True
        return False

    def wrong_try(self, code, message):
        """Count a wrong password, answer or name, wait a second, and say so."""
        ip = self.client_address[0]
        with FAILS_LOCK:
            count, since = FAILS.get(ip, (0, 0))
            if time.time() - since >= LOCK_SECONDS:
                count = 0
            FAILS[ip] = (count + 1, time.time())
        time.sleep(1)  # slows down guessing
        self.send_json(code, {"error": message})

    def log_in_as(self, name):
        """Give the browser a login cookie for this person."""
        with FAILS_LOCK:
            FAILS.pop(self.client_address[0], None)
        cookie = f"{COOKIE}={make_token(name)}; Path=/; Max-Age={SESSION_HOURS * 3600}; {COOKIE_FLAGS}"
        self.send_json(200, {"ok": True}, {"Set-Cookie": cookie})

    def login(self):
        if self.too_many_tries():
            return
        data = self.read_json() or {}
        name = users.check_password(people(), data.get("name", ""), data.get("password", ""))
        if not name:
            # The same message for a wrong name or a wrong password, so a
            # stranger can't find out which names exist.
            return self.wrong_try(401, "Wrong name or password")
        self.log_in_as(name)

    def register(self):
        """Create an account (only while users.py signup on), then log in."""
        if self.too_many_tries():
            return
        data = self.read_json() or {}
        try:
            name = users.register(data.get("name"), data.get("password"), data.get("question"),
                                  data.get("answer"), CONFIG_FILE, USERS_FILE)
        except ValueError as e:
            return self.wrong_try(400, str(e))
        sys.stderr.write(f"New person registered: {name}\n")
        self.log_in_as(name)

    def forgot_question(self):
        """Forgot password, step 1: show the person's security question."""
        if self.too_many_tries():
            return
        data = self.read_json() or {}
        question = users.get_question(people(), data.get("name"))
        if not question:
            return self.wrong_try(404, "There is no security question for that name. "
                                       "Ask the owner of this Guru to reset your password.")
        self.send_json(200, {"question": question})

    def forgot(self):
        """Forgot password, step 2: the right answer sets a new password."""
        if self.too_many_tries():
            return
        data = self.read_json() or {}
        try:
            name = users.reset_password(data.get("name"), data.get("answer"),
                                        data.get("password"), USERS_FILE)
        except ValueError as e:
            return self.send_json(400, {"error": str(e)})
        if not name:
            return self.wrong_try(401, "That answer is not right.")
        sys.stderr.write(f"Password reset with the security question: {name}\n")
        self.log_in_as(name)

    def models(self, phone):
        url = phone_url(phone)
        if not url:
            return self.send_json(400, {"error": f"Unknown phone: {phone[:40]}"})
        if problem := not_tunnel(url):
            return self.send_json(502, {"error": problem})
        try:
            with urllib.request.urlopen(url + "/api/tags", timeout=10) as r:
                tags = json.loads(r.read())
            names = [m["name"] for m in tags.get("models", [])]
            self.send_json(200, {"models": names, "default": DEFAULT_MODEL})
        except (urllib.error.URLError, OSError, ValueError):
            self.send_json(502, {"error": unreachable(phone)})

    def chat(self, user):
        data = self.read_json()
        if not data or not isinstance(data.get("messages"), list):
            return self.send_json(400, {"error": "Bad request"})
        # Only "user" and "assistant" messages are taken from the browser;
        # the "system" message (who Guru is, the Memory list) is made here.
        messages = [
            {"role": m.get("role"), "content": str(m.get("content", ""))}
            for m in data["messages"]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        ]
        if not messages:
            return self.send_json(400, {"error": "Bad request"})
        chat_id = data.get("chat_id")
        phone = str(data.get("phone") or "")
        url = phone_url(phone)
        if not url:
            return self.send_json(400, {"error": f"Unknown phone: {phone[:40]}"})
        if problem := not_tunnel(url):
            return self.send_json(502, {"error": problem})
        model = str(data.get("model") or DEFAULT_MODEL)
        prompt = build_prompt(messages, store.get_memory(user))
        body = json.dumps({"model": model, "messages": prompt, "stream": True}).encode()
        req = urllib.request.Request(
            url + "/api/chat", body, {"Content-Type": "application/json"}
        )
        try:
            upstream = urllib.request.urlopen(req, timeout=300)
        except urllib.error.HTTPError as e:
            return self.send_json(502, {"error": f"Ollama said: {e.read()[:300].decode(errors='replace')}"})
        except (urllib.error.URLError, OSError):
            return self.send_json(502, {"error": unreachable(phone)})

        # Pass Ollama's stream (one JSON object per line) straight to the browser.
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        answer = []  # the answer's pieces, kept to save the chat afterwards
        try:
            with upstream:
                for line in upstream:
                    try:
                        answer.append(json.loads(line).get("message", {}).get("content", ""))
                    except (ValueError, AttributeError):
                        pass
                    self.wfile.write(line)
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser closed the page, pressed Stop, or sent a new message
        except OSError:
            try:
                self.wfile.write(b'{"error":"Connection to Ollama was lost"}\n')
            except OSError:
                pass
        finally:
            # Save the chat, with the answer so far (also when it was stopped).
            text = "".join(answer)
            if chat_id and text:
                store.save_messages(user, chat_id, messages + [{"role": "assistant", "content": text}])
        self.close_connection = True


def bind_warning(host, tls=False):
    """A warning if the chat is open to the whole network without encryption.

    Binding to 0.0.0.0 (or :: for IPv6) means every device on the home Wi-Fi
    can reach the page. Over plain http:// they could also read the password
    and the login cookie. With HTTPS (tls=True) that traffic is encrypted, so
    there is nothing to warn about. Returns the warning text, or "".
    """
    if host in ("0.0.0.0", "::") and not tls:
        return (
            "WARNING: the chat is open to every device on your Wi-Fi "
            f"(CHAT_HOST={host}) over unencrypted http://, so the password and "
            "login cookie can be read on the network. Turn on HTTPS: see "
            "docs/guides/https-at-home.md."
        )
    return ""


def tls_context(cert, key):
    """The HTTPS settings: our certificate and key, and only modern TLS."""
    if not key:
        sys.exit("CHAT_CERT is set but CHAT_KEY is not. Set both (see docs/guides/https-at-home.md).")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        ctx.load_cert_chain(cert, key)
    except (OSError, ssl.SSLError) as e:
        sys.exit(f"Cannot load the HTTPS certificate {cert} or key {key}: {e}")
    return ctx


class ChatServer(ThreadingHTTPServer):
    """The web server, with optional HTTPS.

    The encryption handshake runs in each visitor's own thread (not while
    accepting), so one slow or broken visitor can't hold up everyone else.
    """

    daemon_threads = True
    tls = None  # an ssl.SSLContext when HTTPS is on

    def finish_request(self, request, client_address):
        if self.tls:
            try:
                request.settimeout(15)
                request = self.tls.wrap_socket(request, server_side=True)
                request.settimeout(None)
            except (ssl.SSLError, OSError):
                return  # e.g. someone typed http:// instead of https://
        super().finish_request(request, client_address)


def main():
    global CONFIG, PHONES
    CONFIG = load_config()
    PHONES = load_phones()
    REVOKED.update(load_revoked())
    if KEY_FILE and not CERT_FILE:
        sys.exit("CHAT_KEY is set but CHAT_CERT is not. Set both (see docs/guides/https-at-home.md).")
    if warning := bind_warning(LISTEN_HOST, TLS):
        print(warning)
    server = ChatServer((LISTEN_HOST, LISTEN_PORT), Handler)
    if TLS:
        server.tls = tls_context(CERT_FILE, KEY_FILE)
    scheme = "https" if TLS else "http"
    print(f"Chat page running on port {LISTEN_PORT} ({scheme}). Chats are saved in {store.DATA_DIR}")
    print(f"  {len(people())} people can log in (python3 webchat/users.py list)")
    if users.signup_open(CONFIG_FILE):
        print("  Registering is ON: new people can create an account on the login page "
              "(python3 webchat/users.py signup off)")
    for name, url in PHONES.items():
        print(f"  Phone {name}: Ollama at {url}")
    print(f"Open {scheme}://<Pi's IP>:{LISTEN_PORT} on a device on your home Wi-Fi. Ctrl+C stops it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
