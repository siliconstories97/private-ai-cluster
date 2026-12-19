# 10. Automatic checks: linters, tests, stand-ins and CI

Every time a file changes, something could break: a typo in a script, a
link to a file that moved, a change to the chat server that lets a stranger
in. You could re-read everything by hand each time, but you would miss
things and soon stop doing it. This chapter is about letting the computer
do that checking for you, every time, in a few seconds.

The step-by-step guide is
[docs/guides/automatic-checks.md](../guides/automatic-checks.md).

---

## 1. Checks you run, and checks that run themselves

**Idea.** A *check* is a small program that looks at your project and says
"fine" or "here is a problem". There are two places to run checks:

- **Locally**, on your own computer, before you save your work into git.
  Fast: you see a problem in seconds, while the change is still fresh.
- **On GitHub**, on a computer GitHub lends you, every time you open a pull
  request. It can't be forgotten or skipped, and everyone sees the result as
  a green tick or a red cross next to the pull request.

Running checks automatically on a shared server is called **CI**, short for
*continuous integration*: every change is checked as soon as it arrives,
instead of in one big, scary review at the end.

**In our project.** Both places run *the same script*,
[`scripts/check.sh`](../../scripts/check.sh). That way your computer and
GitHub can never disagree about what "passing" means.

**Try it.** Pi, in `~/projects/private-ai-cluster`:

```bash
./scripts/check.sh
```

You should see one block per check, each ending in `PASS`, `FAIL` or
`SKIP`, and a summary line at the end. Then run `echo $?`. It prints `0` if
everything passed, `1` if something failed. That number, the *exit code*,
is how GitHub and git know the result without reading the text.

---

## 2. Linters: spelling checkers for code

**Idea.** A *linter* reads your files without running them and points at
likely mistakes, the way a spelling checker underlines words. It knows the
common traps of a language: in a shell script, forgetting the quotes around
`"$name"` breaks when the name has a space in it.

Some linter rules catch real bugs. Others are only about *style*, such as
how long a line is. A project chooses which style rules it wants and writes
that choice down in a settings file, so the rules are the same for
everyone.

**In our project.**

| Check | Tool | What it looks at |
| --- | --- | --- |
| shell | `shellcheck` | the scripts in `scripts/pi/` and `scripts/phone/` |
| python | Python itself (`ast.parse`) | every `.py` file is valid Python |
| javascript | `node --check` | the chat page's `.js` files |
| markdown | `markdownlint` | every `.md` file is tidy |
| systemd | `systemd-analyze verify` | the `.service` files |
| safety, secrets | our `check_safety.py`, `gitleaks` | secrets and personal details (section 5) |
| workflow | `actionlint` | the GitHub Actions file |

When we first ran the markdown linter it found about 200 problems. Most
were line length (138) and table spacing (20): style, not mistakes. Many
guides keep one paragraph per line, so those two rules are turned off for
the whole repo in
[`.markdownlint-cli2.jsonc`](../../.markdownlint-cli2.jsonc). This learning
guide keeps its 80-character limit, in its own `.markdownlint.jsonc`. The
rest were real: missing blank lines around lists and code blocks (which can
make GitHub show them wrongly), and code blocks with no language. Those
were fixed.

The script also found a problem in itself: `shellcheck` said four
functions in `check.sh` are "never invoked". They are, through `run`, which
it can't follow. So that one note is turned off in the script, with a
comment saying why. A linter is a helper, not a judge.

**Try it.** Pi:

```bash
echo 'echo $1' > /tmp/demo.sh
shellcheck /tmp/demo.sh
```

You should see `SC2086 ... Double quote to prevent globbing and word
splitting`. Change the line to `echo "$1"` and run it again: no output
means no problems. (If `shellcheck` is missing, see the guide.)

---

## 3. Tests, and stand-ins for real devices

**Idea.** A linter reads code. A *test* runs it and checks what it does. A
**unit test** calls one small function and compares the answer with what
you expected. A **functional test** uses the whole program the way a person
would.

But a test must not need your real phone: GitHub's computer can't reach
your home, and a test that needs a phone fails every time the phone sleeps.
So the phone is replaced by a **stand-in** (also called a *fake* or a
*mock*): a tiny program that answers the same questions with canned
replies.

**In our project.**

- [`tests/fake_ollama.py`](../../tests/fake_ollama.py) pretends to be
  Ollama. It lists two pretend models, and answers every question with
  "Hello from the fake phone!", streamed in pieces like the real thing.
- [`tests/test_webchat.py`](../../tests/test_webchat.py) has 21 tests.
  Unit tests check `phones.conf` reading, which messages fit in the
  model's memory, and that chat ids like `../../config` are refused. The
  functional test starts the real `server.py` with a temporary password,
  logs in, makes a chat, asks a question, reads the streamed answer and
  checks the chat was saved. It also checks the safety rules: no cookie for
  a wrong password, no API without logging in, and a sneaky "system"
  message from the browser never reaches the model.
- Everything runs in a temporary folder, so your real password and chats
  are never touched. The whole set takes about 2 seconds.

**Try it.** This one shows a test catching a bug. Pi:

```bash
python3 -m unittest discover -s tests
```

You should see a row of dots, `Ran 21 tests` and `OK`. Now open
`webchat/server.py`, find `MAX_FAILS = 5` and change it to `MAX_FAILS = 0`.
Run the tests again: the server should still pass, because no test checks
the lockout yet. That is a gap! Put the `5` back. (Writing a test for the
lockout is a good next exercise.) Then try a change that *is* covered: in
`build_prompt`, change `"- {m}"` to `"{m}"`. You should see
`FAILED (failures=1)`. Put it back.

**Try it with a real browser.** You can run Guru on the Pi with no phone at
all. Terminal 1 starts the fake phone; terminal 2 starts a second copy of
the chat page on port 8099, pointed at it:

```bash
python3 tests/fake_ollama.py 11500
```

```bash
OLLAMA_URL=http://localhost:11500 CHAT_PORT=8099 python3 webchat/server.py
```

Open `http://<Pi's IP>:8099`, log in with your usual password and ask
anything. The answer is always "Hello from the fake phone!". Your real
chats appear too, because it is the same data folder. Ctrl+C stops each
one.

---

## 4. Git hooks: checks before each commit

**Idea.** A *hook* is a script git runs by itself at certain moments. The
`pre-commit` hook runs just before a commit is saved. If the hook fails,
git cancels the commit, so a broken change never enters your history.

Hooks live on your own computer and are off until you turn them on, so
they are a helper for you, not a rule for everyone. GitHub's check is the
one that can't be skipped.

**In our project.** [`.githooks/pre-commit`](../../.githooks/pre-commit)
just runs `scripts/check.sh`. Turning hooks on is one setting:
`git config core.hooksPath .githooks`. The guide has the steps.

**Try it.** After turning the hook on, add a line `echo $UNSET` to the end
of `scripts/pi/ai-status`, then `git add` and `git commit`. You should see
the checks run and `Commit stopped: a check failed`. Undo it with
`git checkout -- scripts/pi/ai-status` (and `git restore --staged` first if
you added it).

---

## 5. Keeping secrets and personal details out

**Idea.** Anything you push to GitHub stays in the repo's *history*, even
after you delete the file in a later commit. So a password or token that
slips in once must be treated as leaked: change it. The best defence is a
check that stops it *before* the commit.

A *secret scanner* looks for text shaped like a secret. A GitHub token
always starts with `ghp_` followed by 36 letters and digits; a private key
starts with `-----BEGIN ... PRIVATE KEY-----`. These shapes are easy to
spot with a *pattern* (a regular expression).

**In our project.** Two scanners, because each catches things the other
misses:

- [`check_safety.py`](../../scripts/checks/check_safety.py) is our own
  small scanner. It knows *this* project: secret files (`.env`, SSH keys),
  common tokens, passwords written into code, a copy of Guru's
  `config.json`, and the personal details CLAUDE.md keeps out of the repo:
  home IP addresses, Tailscale addresses (`100.64.x.x` to `100.127.x.x`),
  email addresses and Termux usernames (`u0_a...`).
  Made-up example values that the docs use on purpose are listed in
  [`safety-examples.txt`](../../scripts/checks/safety-examples.txt), so a
  *real* address stands out. When this check was first run, it flagged
  three values in chapters 3 and 8 that might have been real (a phone IP,
  a Pi IP and a Termux username). They were swapped for the made-up ones.
- **gitleaks** is a well-known open-source scanner that knows hundreds of
  secret formats. It also scans *every old commit*, which our script
  doesn't. It runs on GitHub; on the Pi it's skipped unless installed.

Its tests (`tests/test_safety.py`) build fake secrets out of pieces, like
`"gh" + "p_" + ...`, so the test file itself never looks like a leak.

**Try it.** Pi, in the project folder. The first line writes the Pi's
real Wi-Fi address (from `hostname -I`) into a new file, by accident on
purpose:

```bash
echo "the Pi is at $(hostname -I | cut -d' ' -f1)" > leak-test.md
./scripts/check.sh
```

You should see the safety check `FAIL` with `contains a home network
address`, followed by your Pi's address. Then delete the file with
`rm leak-test.md` and run the checks again: all `PASS`.

---

## 6. GitHub Actions: CI for free

**Idea.** GitHub Actions is GitHub's CI. You describe a *workflow* in a
YAML file in `.github/workflows/`: *when* to run (on a pull request) and
*what* to do (a list of steps). GitHub starts a fresh, empty Linux computer,
does the steps, shows the result and throws the computer away.

Because the computer starts empty every time, the workflow must install
everything it needs. Tool versions are *pinned* (written down exactly), so
a new release of a tool can't suddenly turn a green tick red.

**In our project.**
[`.github/workflows/checks.yml`](../../.github/workflows/checks.yml) runs
on every pull request and every push to `main`. It gets the code, installs
Python 3.13 (the Pi's version), Node.js, `shellcheck`, `actionlint` and
`gitleaks` (checked against its published checksum), and
runs `scripts/check.sh` with `CHECK_STRICT=1`. "Strict" means a missing
tool counts as a failure there, so on GitHub every check really runs. On
the Pi, a missing tool is only a `SKIP`. The workflow may only *read* the
code (`permissions: contents: read`), and private repos get 2,000 free
minutes a month; one run takes about a minute.

**Try it.** Open the repo on GitHub, then the **Actions** tab. Click the
newest run of **Checks** and open its steps: you will see the same output as
on the Pi. On a pull request page, the result is near the bottom, above the
merge button.

---

## What to remember

- Linters read code; tests run it. Both are fast and never get bored.
- A stand-in replaces a device you can't use in a test.
- A secret that reaches GitHub stays in the history: stop it before the
  commit, and change it if it ever slips through.
- One check script, run in two places: a hook before each commit, and CI on
  every pull request.
- A check is only useful if it stays green. When it goes red, fix the cause,
  or decide the rule is only style and switch it off with a comment saying
  why.
