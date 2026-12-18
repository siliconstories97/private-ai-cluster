"""Tests for the picture check (check_svg.py) and the HTML links in check_links.py.

Each test writes a small file into a temporary folder and checks that the
check finds (or doesn't find) a problem in it.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "checks"))

import check_links  # noqa: E402
import check_svg  # noqa: E402

GOOD = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">
  <title>A dot</title>
  <style>circle { animation: pulse 1s infinite; }</style>
  <defs><circle id="c" r="2"/></defs>
  <use href="#c"/>
</svg>"""


class SvgCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, text):
        path = Path(self.tmp.name) / "pic.svg"
        path.write_text(text)
        return " ".join(check_svg.check_file(str(path)))

    def test_good_picture_passes(self):
        self.assertEqual(self.problems(GOOD), "")

    def test_the_readme_pictures_pass(self):
        pictures = sorted((ROOT / "docs" / "assets" / "readme").glob("*.svg"))
        self.assertTrue(pictures, "expected the README pictures to exist")
        for pic in pictures:
            self.assertEqual(check_svg.check_file(str(pic)), [], pic.name)

    def test_broken_xml(self):
        self.assertIn("not valid XML", self.problems(GOOD.replace("</svg>", "")))

    def test_no_viewbox(self):
        self.assertIn("viewBox", self.problems(GOOD.replace(' viewBox="0 0 10 10"', "")))

    def test_no_title(self):
        self.assertIn("<title>", self.problems(GOOD.replace("<title>A dot</title>", "")))

    def test_script(self):
        self.assertIn("<script>", self.problems(GOOD.replace("<defs>", "<script>alert(1)</script><defs>")))

    def test_event_handler(self):
        self.assertIn("onload", self.problems(GOOD.replace("<use ", '<use onload="x()" ')))

    def test_internet_link(self):
        self.assertIn("internet", self.problems(GOOD.replace('href="#c"', 'href="https://example.com/a.svg#c"')))

    def test_internet_font_in_style(self):
        bad = GOOD.replace("circle {", "@import url(https://example.com/f.css); circle {")
        self.assertIn("internet", self.problems(bad))


class HtmlLinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "pic.svg").write_text(GOOD)

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, text):
        md = self.dir / "page.md"
        md.write_text(text)
        return check_links.check(md)

    def test_img_to_real_file(self):
        self.assertEqual(self.problems('<p><img src="pic.svg" alt="x"></p>\n'), [])

    def test_img_to_missing_file(self):
        found = " ".join(self.problems('<img width="100%" src="gone.svg" alt="x">\n'))
        self.assertIn("gone.svg", found)

    def test_web_image_is_skipped(self):
        self.assertEqual(self.problems('<img src="https://example.com/a.png">\n'), [])


if __name__ == "__main__":
    unittest.main()
