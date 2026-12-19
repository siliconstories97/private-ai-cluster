#!/usr/bin/env python3
"""Check that no file breaks this project's safety rules (see CLAUDE.md).

Secrets (always a FAIL):
  1. Secret files: .env files, SSH keys (id_rsa, id_ed25519...), *.pem, *.key.
  2. A private key pasted into any file.
  3. Tokens and API keys, such as a GitHub token (ghp_...) or an OpenAI or
     Anthropic key (sk-...).
  4. A password written into code, like password = "hunter22".
  5. A copy of Guru's config.json (the password hash and the cookie key).

Personal details (also a FAIL, because CLAUDE.md keeps them out of the repo):
  6. Home network addresses (192.168.x.x, 10.x.x.x, 172.16-31.x.x).
  7. Email addresses.
  8. Termux usernames (u0_a...).
  9. Tailscale addresses (100.64.x.x to 100.127.x.x).

Safety rule:
  10. No script or service opens Ollama to the network (OLLAMA_HOST=0.0.0.0).
      Markdown files and # comments may *mention* the rule, so they are skipped.

Made-up example values that the docs use on purpose are listed in
scripts/checks/safety-examples.txt. A line in code that is meant to look like
a secret (for example a test password) can end with the comment
"safety: allow" to be skipped.

Usage: python3 scripts/checks/check_safety.py FILE ...
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SELF = Path(__file__).resolve()
EXAMPLES_FILE = HERE / "safety-examples.txt"
ALLOW_MARK = "safety: allow"

SECRET_NAMES = re.compile(r"(^|/)(\.env(\..*)?|id_(rsa|dsa|ed25519|ecdsa)|.*\.(pem|key|p12|pfx))$")

# (what it is, pattern). Each pattern is written to match real-looking values only.
SECRETS = [
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})")),
    ("an AI service key (sk-...)", re.compile(r"\bsk-(ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("an AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("a Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("a Tailscale key", re.compile(r"\btskey-[a-z]+-[A-Za-z0-9-]{10,}")),
    ("Guru's password config (config.json)",
     re.compile(r'"(secret|hash)"\s*:\s*"[0-9a-f]{32,}"')),
]
# password = "...", PASSWORD: '...', "password": "..." with a real-looking value.
PASSWORD = re.compile(
    r"""(pass(word|wd)?|secret|token|api_?key)["']?\s*[:=]\s*["'][^"'\s]{6,}["']""", re.I
)

PERSONAL = [
    ("a home network address",
     re.compile(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")),
    ("an email address",
     re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?!service\b|socket\b|timer\b)[A-Za-z]{2,}\b")),
    ("a Termux username", re.compile(r"\bu0_a\d+\b")),
    ("a Tailscale address",
     re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3}\b")),
]

OPEN_OLLAMA = re.compile(r"OLLAMA_HOST\s*=\s*[\"']?0\.0\.0\.0")


def load_examples():
    """Made-up values the docs may use, one per line (# starts a comment)."""
    try:
        lines = EXAMPLES_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {line.split("#", 1)[0].strip() for line in lines} - {""}


def check_file(name, examples):
    """A list of problems found in one file."""
    problems = []
    path = Path(name)
    if path.resolve() in (SELF, EXAMPLES_FILE):
        return problems  # these files contain the patterns they look for
    if SECRET_NAMES.search(name) and not name.endswith(".example"):
        problems.append(f"{name}: looks like a secret file; keep it out of git")
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return problems  # pictures, the spreadsheet and other binary files

    is_doc = path.suffix == ".md"
    for n, line in enumerate(text.splitlines(), 1):
        if ALLOW_MARK in line:
            continue
        for what, pattern in SECRETS:
            if pattern.search(line):
                problems.append(f"{name}:{n}: contains {what}")
        if not is_doc and PASSWORD.search(line):
            problems.append(f"{name}:{n}: a password or token seems to be written in the code")
        for what, pattern in PERSONAL:
            for found in (m.group(0) for m in pattern.finditer(line)):
                if found not in examples:
                    problems.append(f"{name}:{n}: contains {what} ({found}). If it is a made-up "
                                    f"example, add it to {EXAMPLES_FILE.name}")
        if not is_doc and not line.lstrip().startswith("#") and OPEN_OLLAMA.search(line):
            problems.append(f"{name}:{n}: sets OLLAMA_HOST=0.0.0.0, which opens Ollama to the network")
    return problems


def main(files):
    examples = load_examples()
    problems = [p for name in files for p in check_file(name, examples)]
    for p in problems:
        print(p)
    print(f"Checked {len(files)} files: {len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
