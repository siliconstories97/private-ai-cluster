#!/usr/bin/env python3
"""Check the .svg pictures (for example the README's drawings) are safe and valid.

An SVG picture is a small text file written in XML, a cousin of HTML. A
browser draws it from shapes and text, and it can even move (animate) with
CSS. For each .svg file this check makes sure that:
  1. it is valid XML, so every browser can draw it;
  2. its outer tag is <svg> with a viewBox (the drawing's size), so it scales
     to fit a phone or a laptop screen;
  3. it has a <title>, the text a screen reader speaks for blind readers;
  4. it runs no code: no <script>, no <foreignObject> and no on...= events
     (GitHub would refuse to show it, and a picture never needs code);
  5. it loads nothing from the internet, so viewing it tells no one anything.

Usage: python3 scripts/checks/check_svg.py FILE.svg ...
Prints one line per problem and exits with 1 if there are any.
"""

import re
import sys
import xml.etree.ElementTree as ET

SVG_NS = "{http://www.w3.org/2000/svg}"
EXTERNAL = re.compile(r"^\s*(https?:)?//", re.I)
CSS_URL = re.compile(r"(url\(\s*['\"]?\s*(https?:)?//|@import)", re.I)


def local(tag):
    """'{http://www.w3.org/2000/svg}rect' -> 'rect'."""
    return tag.rsplit("}", 1)[-1]


def check_file(path):
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as err:
        return [f"{path}: not valid XML ({err})"]
    problems = []
    if root.tag != SVG_NS + "svg":
        problems.append(f"{path}: the outer tag is not <svg xmlns=\"http://www.w3.org/2000/svg\">")
    if not root.get("viewBox"):
        problems.append(f"{path}: <svg> has no viewBox, so it can't scale to the screen")
    if root.find(SVG_NS + "title") is None:
        problems.append(f"{path}: no <title> (screen readers need it)")
    for el in root.iter():
        name = local(el.tag)
        if name in ("script", "foreignObject"):
            problems.append(f"{path}: has a <{name}>; pictures must not run code")
        for attr, value in el.attrib.items():
            attr = local(attr)
            if attr.lower().startswith("on"):
                problems.append(f"{path}: <{name} {attr}=...> runs code")
            if attr == "href" and EXTERNAL.match(value):
                problems.append(f"{path}: loads {value} from the internet")
        if name == "style" and el.text and CSS_URL.search(el.text):
            problems.append(f"{path}: its <style> loads something from the internet")
    return problems


def main(files):
    problems = [p for f in files for p in check_file(f)]
    for p in problems:
        print(p)
    print(f"Checked {len(files)} SVG pictures: {len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
