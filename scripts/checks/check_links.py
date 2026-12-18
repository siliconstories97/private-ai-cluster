#!/usr/bin/env python3
"""Check that links between this repo's Markdown files point somewhere real.

For every [text](target) in a .md file, and every <img src="..."> or
<a href="..."> written in HTML inside it:
  - a web link (https://...) is skipped: checking it would need the internet;
  - a file link (../guides/auto-start.md) must name a file or folder that exists;
  - a heading link (#try-it-yourself, or file.md#part-b) must match a heading
    in that file, using the same rule GitHub uses to turn headings into links.

Usage: python3 scripts/checks/check_links.py FILE.md ...
Prints one line per broken link and exits with 1 if there are any.
"""

import re
import sys
from pathlib import Path

LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML_LINK = re.compile(r"""<(?:img|a|source)\b[^>]*?\b(?:src|href)\s*=\s*["']([^"']+)["']""", re.I)
REF = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.M)
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$")


def strip_code(text):
    """Text without fenced code blocks or `inline code`, where links are not links."""
    out, in_fence = [], False
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            out.append("")
            continue
        out.append("" if in_fence else INLINE_CODE.sub("", line))
    return "\n".join(out)


def slug(heading):
    """GitHub's anchor for a heading: lower case, punctuation dropped, spaces to -."""
    text = re.sub(r"[`*_]|<[^>]+>", "", heading)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # [a](b) -> a
    text = re.sub(r"[^\w\- ]", "", text.lower())
    return text.replace(" ", "-")


def anchors(path, cache={}):
    if path not in cache:
        seen, found = {}, set()
        for line in strip_code(path.read_text(encoding="utf-8")).splitlines():
            m = HEADING.match(line)
            if not m:
                continue
            base = slug(m.group(1))
            n = seen.get(base, 0)
            found.add(base if n == 0 else f"{base}-{n}")  # repeats get -1, -2...
            seen[base] = n + 1
        cache[path] = found
    return cache[path]


def check(md):
    problems = []
    text = strip_code(md.read_text(encoding="utf-8"))
    for target in LINK.findall(text) + REF.findall(text) + HTML_LINK.findall(text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
            continue  # https:, mailto: and other web links
        file_part, _, anchor = target.partition("#")
        dest = (md.parent / file_part).resolve() if file_part else md.resolve()
        if not dest.exists():
            problems.append(f"{md}: link to missing file: {target}")
        elif anchor and dest.suffix == ".md" and anchor.lower() not in anchors(dest):
            problems.append(f"{md}: no heading for #{anchor} in {dest.name}: {target}")
    return problems


def main(files):
    problems = [p for f in files for p in check(Path(f))]
    for p in problems:
        print(p)
    print(f"Checked links in {len(files)} Markdown files: {len(problems)} broken.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
