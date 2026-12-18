"""Tests for the web font check (scripts/checks/check_fonts.py).

Each test writes a small pretend font into a temporary folder and checks
that the check finds (or doesn't find) the problem in it.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "checks"))

import check_fonts  # noqa: E402

FONTS = ROOT / "webchat" / "static" / "fonts"


class FontCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, data, licence=True):
        path = self.dir / "f.woff2"
        path.write_bytes(data)
        if licence:
            (self.dir / "OFL.txt").write_text("SIL Open Font License")
        return " ".join(check_fonts.check_font(path, None))

    def test_real_fonts_pass(self):
        served = check_fonts.served_files()
        fonts = sorted(FONTS.glob("*.woff2"))
        self.assertTrue(fonts)
        for font in fonts:
            self.assertEqual(check_fonts.check_font(font, served), [], font.name)
        self.assertEqual(check_fonts.check_css(), [])

    def test_good_font_passes(self):
        self.assertEqual(self.problems(b"wOF2" + b"\0" * 100), "")

    def test_not_a_font(self):
        self.assertIn("not a WOFF2", self.problems(b"<html>not a font</html>"))

    def test_too_big(self):
        self.assertIn("too big", self.problems(b"wOF2" + b"\0" * 300_000))

    def test_licence_must_be_beside_it(self):
        self.assertIn("licence", self.problems(b"wOF2", licence=False))

    def test_font_not_served(self):
        font = FONTS / "source-serif-4.woff2"
        self.assertIn("does not serve", " ".join(check_fonts.check_font(font, {})))

    def test_css_that_loads_from_the_internet(self):
        css = self.dir / "style.css"
        css.write_text('/* https://example.com is fine in a comment */\n'
                       '@font-face { src: url("/fonts/missing.woff2"); }\n'
                       'body { background: url("https://example.com/a.png"); }\n')
        found = " ".join(check_fonts.check_css(css))
        self.assertIn("does not exist", found)
        self.assertIn("internet", found)
        css.write_text("/* https://example.com */ body { color: red; }")
        self.assertEqual(check_fonts.check_css(css), [])


if __name__ == "__main__":
    unittest.main()
