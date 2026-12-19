"""Tests for scripts/checks/check_safety.py, the secrets and personal-info check.

Each test writes a small file into a temporary folder and checks that the
safety check finds (or doesn't find) a problem in it.

The fake secrets below are glued together from pieces ("gh" + "p_" ...), so
that this file itself never contains anything that looks like a real secret.
Otherwise the secret scanners would, rightly, complain about it.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "checks"))

import check_safety  # noqa: E402

EXAMPLES = check_safety.load_examples()


class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, name, text):
        path = Path(self.tmp.name) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return check_safety.check_file(str(path), EXAMPLES)

    def assertFlags(self, name, text, words):
        found = " ".join(self.problems(name, text))
        self.assertIn(words, found, f"expected '{words}' for {text!r}")

    def assertClean(self, name, text):
        self.assertEqual(self.problems(name, text), [])

    def test_secret_files_by_name(self):
        for name in (".env", ".env.local", "id_ed25519", "id_rsa", "server.pem", "x.key"):
            with self.subTest(name=name):
                self.assertFlags(name, "", "secret file")
        self.assertClean("phones.conf.example", "node1 11434\n")

    def test_tokens_and_keys(self):
        cases = {
            "a private key": "-----BEGIN OPENSSH " + "PRIVATE KEY-----",
            "a GitHub token": "token: " + "gh" + "p_" + "A1b2" * 9,
            "an AI service key": "KEY=" + "sk" + "-ant-" + "x9" * 15,
            "an AWS key": "AK" + "IA" + "ABCDEFGHIJKLMNOP",
            "Guru's password config": '{"salt": "ab", "secret": "' + "1f" * 32 + '"}',
        }
        for words, text in cases.items():
            with self.subTest(words=words):
                self.assertFlags("notes.txt", text + "\n", words)

    def test_password_in_code(self):
        self.assertFlags("run.py", 'password = "' + "hunter" + '22"\n', "password")
        self.assertFlags("run.sh", "API_KEY='" + "abcdef12" + "'\n", "password")
        # Reading a password is fine; only a written-in value is a problem.
        self.assertClean("run.py", 'password = str(data.get("password", ""))\n')
        self.assertClean("run.py", 'password = "' + "hunter" + '22"  # safety: allow\n')

    def test_personal_details(self):
        self.assertFlags("guide.md", "ssh 192.168." + "0.77\n", "home network address")
        self.assertFlags("guide.md", "ping 10.0." + "0.5\n", "home network address")
        self.assertFlags("guide.md", "mail me@" + "example.org\n", "email address")
        self.assertFlags("guide.md", "user u0_a" + "999\n", "Termux username")
        self.assertFlags("cert.sh", "# e.g. 100.12" + "3.45.6\n", "Tailscale address")

    def test_tailscale_examples_and_neighbours_are_fine(self):
        # The made-up example is allowed, and 100.x outside 100.64-100.127 is not Tailscale.
        self.assertClean("guide.md", "Open https://100.101.102.103:8443.\n")
        self.assertClean("guide.md", "Version 100.20.3.4 and 100.200.1.1 are fine.\n")

    def test_examples_and_normal_text_are_fine(self):
        self.assertClean("guide.md", "Open http://192.168.1.50:8080 as user u0_a123.\n")
        self.assertClean("guide.md", "Start ai-tunnel@node1.service, then 127.0.0.1:11434.\n")
        self.assertClean("guide.md", "Version 1.2.3.4 and 8.8.8.8 are not home addresses.\n")

    def test_ollama_must_stay_private(self):
        setting = "OLLAMA_HOST" + "=0.0.0.0"
        self.assertFlags("start.sh", f"export {setting}\n", "opens Ollama")
        self.assertClean("start.sh", f"# never set {setting}\n")
        self.assertClean("guide.md", f"Never set {setting}.\n")



if __name__ == "__main__":
    unittest.main()
