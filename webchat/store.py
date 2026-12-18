"""Guru's memory: saved chats and the "Memory" list, stored as files on the Pi.

Everything lives in ~/.local/share/private-ai-chat/ (outside the git repo),
readable only by you (folders 700, files 600):

    users/siliman/memory.json          things Guru should always remember
    users/siliman/chats/<id>.json      one file per saved chat

    users/<name>/...                   the same, for each person (users.py)

Every function needs the logged-in person's name, so one person's chats and
Memory are never read from or written to another person's folder. (The
"default" folder is from before per-person logins: `users.py migrate` moves
it to its owner.)

Files are written to a temporary file first and then renamed over the old
one, so a power cut never leaves a half-written chat.
"""

import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

DATA_DIR = Path(
    os.environ.get("CHAT_DATA", Path.home() / ".local" / "share" / "private-ai-chat")
)
ID_OK = re.compile(r"^[0-9a-f]{16}$")  # chat ids are 16 hex characters, nothing else
NAME_OK = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")  # same rule as users.py
MAX_TITLE = 80
MAX_MEMORY_ITEMS = 50
MAX_MEMORY_CHARS = 300
MAX_CHATS = 500

LOCK = threading.Lock()  # one writer at a time


def _user_dir(user):
    if not isinstance(user, str) or not NAME_OK.match(user):
        raise ValueError("bad user name")  # never a path like "../x"
    d = DATA_DIR / "users" / user
    (d / "chats").mkdir(parents=True, exist_ok=True, mode=0o700)
    for p in (DATA_DIR, DATA_DIR / "users", d, d / "chats"):
        os.chmod(p, 0o700)
    return d


def _write(path, obj):
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, path)


def _read(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _chat_path(user, chat_id):
    if not isinstance(chat_id, str) or not ID_OK.match(chat_id):
        return None  # also blocks tricks like "../../config"
    return _user_dir(user) / "chats" / f"{chat_id}.json"


def clean_title(text):
    title = " ".join(str(text).split())[:MAX_TITLE]
    return title or "New chat"


# ---------- chats ----------
def list_chats(user):
    out = []
    for p in (_user_dir(user) / "chats").glob("*.json"):
        c = _read(p, None)
        if isinstance(c, dict) and ID_OK.match(str(c.get("id", ""))):
            out.append({"id": c["id"], "title": c.get("title", "New chat"),
                        "updated": c.get("updated", 0)})
    return sorted(out, key=lambda c: c["updated"], reverse=True)


def create_chat(user, title):
    with LOCK:
        if len(list((_user_dir(user) / "chats").glob("*.json"))) >= MAX_CHATS:
            return None
        chat_id = secrets.token_hex(8)
        now = time.time()
        chat = {"id": chat_id, "title": clean_title(title), "created": now,
                "updated": now, "messages": []}
        _write(_chat_path(user, chat_id), chat)
        return chat


def get_chat(user, chat_id):
    p = _chat_path(user, chat_id)
    if not p or not p.exists():
        return None
    return _read(p, None)


def save_messages(user, chat_id, messages):
    """Replace a chat's messages (the browser sends the whole conversation)."""
    with LOCK:
        p = _chat_path(user, chat_id)
        if not p or not p.exists():
            return False
        chat = _read(p, None) or {}
        chat["messages"] = [
            {"role": m["role"], "content": m["content"]}
            for m in messages if m.get("role") in ("user", "assistant")
        ]
        chat["updated"] = time.time()
        _write(p, chat)
        return True


def rename_chat(user, chat_id, title):
    with LOCK:
        p = _chat_path(user, chat_id)
        if not p or not p.exists():
            return False
        chat = _read(p, None) or {}
        chat["title"] = clean_title(title)
        _write(p, chat)
        return True


def delete_chat(user, chat_id):
    with LOCK:
        p = _chat_path(user, chat_id)
        if not p or not p.exists():
            return False
        p.unlink()
        return True


# ---------- memory ----------
def get_memory(user):
    items = _read(_user_dir(user) / "memory.json", [])
    return [str(i) for i in items if isinstance(i, str)][:MAX_MEMORY_ITEMS]


def set_memory(user, items):
    clean = []
    for i in items:
        text = " ".join(str(i).split())[:MAX_MEMORY_CHARS]
        if text and text not in clean:
            clean.append(text)
    clean = clean[:MAX_MEMORY_ITEMS]
    with LOCK:
        _write(_user_dir(user) / "memory.json", clean)
    return clean
