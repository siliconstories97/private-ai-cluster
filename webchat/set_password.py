#!/usr/bin/env python3
"""Set (or change) the chat page password.

Stores only a salted hash of the password, plus a random key for login
cookies, in ~/.config/private-ai-chat/config.json (readable only by you).
The password itself is never saved, and this file is outside the git repo.

Changing the password also logs out every open browser.
"""

import getpass
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path

CONFIG_FILE = Path(
    os.environ.get(
        "CHAT_CONFIG", Path.home() / ".config" / "private-ai-chat" / "config.json"
    )
)
ROUNDS = 300_000

pw = getpass.getpass("New chat password (typing is hidden): ")
if len(pw) < 10:
    sys.exit("Please use at least 10 characters. Nothing was changed.")
if pw != getpass.getpass("Type it again: "):
    sys.exit("The two passwords did not match. Nothing was changed.")

salt = secrets.token_hex(16)
config = {
    "salt": salt,
    "rounds": ROUNDS,
    "hash": hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), ROUNDS).hex(),
    "secret": secrets.token_hex(32),
}

CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
os.chmod(CONFIG_FILE.parent, 0o700)
fd = os.open(CONFIG_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    json.dump(config, f)
os.chmod(CONFIG_FILE, 0o600)
print(f"Password saved (as a hash) in {CONFIG_FILE}")
