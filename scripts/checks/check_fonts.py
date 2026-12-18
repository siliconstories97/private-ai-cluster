#!/usr/bin/env python3
"""Check the web fonts the chat page uses (.woff2 files) are sound.

A web font is a file the browser downloads to draw text in a style the
device may not have built in. Guru keeps its fonts on the Pi, next to the
page, so they work with no internet. For each .woff2 file this check makes
sure that:
  1. it really is a WOFF2 font (every one starts with the 4 letters "wOF2");
  2. it is small (under 200 KB), so pages stay quick on a phone;
  3. its licence (OFL.txt, the SIL Open Font License) sits beside it, since
     the licence says it must travel with the font;
  4. server.py serves it, as font/woff2, so the browser can load it.
And for style.css: every font it names exists, and nothing is loaded
from the internet.

Usage: python3 scripts/checks/check_fonts.py FILE.woff2 ...
Prints one line per problem and exits with 1 if there are any.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "webchat" / "static"
MAX_BYTES = 200_000
FONT_URL = re.compile(r'url\("(/fonts/[^"]+)"\)')
REMOTE = re.compile(r"(https?:)?//|@import", re.I)


def check_font(path, served):
    path = Path(path)
    problems = []
    data = path.read_bytes()
    if not data.startswith(b"wOF2"):
        problems.append(f"{path}: not a WOFF2 font (it should start with 'wOF2')")
    if len(data) > MAX_BYTES:
        problems.append(f"{path}: {len(data) // 1000} KB is too big (limit {MAX_BYTES // 1000} KB)")
    if not (path.parent / "OFL.txt").is_file():
        problems.append(f"{path}: no licence file OFL.txt beside it")
    try:
        url = "/" + path.resolve().relative_to(STATIC).as_posix()
    except ValueError:
        url = None
    if served is not None and url and served.get(url) != "font/woff2":
        problems.append(f"{path}: server.py does not serve {url} as font/woff2")
    return problems


def check_css(css_path=STATIC / "style.css"):
    problems = []
    # Comments may mention anything; only the rules themselves load files.
    css = re.sub(r"/\*.*?\*/", "", Path(css_path).read_text(), flags=re.S)
    for url in FONT_URL.findall(css):
        if not (STATIC / url.lstrip("/")).is_file():
            problems.append(f"{css_path}: font {url} does not exist")
    if REMOTE.search(css):
        problems.append(f"{css_path}: loads something from the internet")
    return problems


def served_files():
    """STATIC_FILES from server.py, read without starting the server."""
    sys.dont_write_bytecode = True  # leave no __pycache__ folder behind
    sys.path.insert(0, str(ROOT / "webchat"))
    import server  # noqa: E402  (it only starts when run as a program)
    return server.STATIC_FILES


def main(files):
    served = served_files()
    problems = check_css()
    for f in files:
        problems += check_font(f, served)
    for p in problems:
        print(p)
    if not problems:
        print(f"{len(files)} fonts and style.css are fine.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
