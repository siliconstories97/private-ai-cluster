# Automatic checks before every commit and pull request

**Goal:** every change is checked automatically: on the Pi before each
commit (optional), and on GitHub for every pull request (always). One script,
`scripts/check.sh`, does the checking in both places.

**Learning notes:** the ideas behind this guide (linters, tests, stand-ins,
hooks, CI) are in `docs/learn/10-automatic-checks.md`.

## What gets checked

| Check | What it catches |
| --- | --- |
| safety | secret files (`.env`, SSH keys), tokens and API keys, passwords written in code, a copy of Guru's `config.json`, home IP addresses, Tailscale addresses, email addresses, Termux usernames, a script setting `OLLAMA_HOST=0.0.0.0` |
| secrets | `gitleaks`: hundreds of kinds of secrets, in the files and in every old commit |
| shell | mistakes in the shell scripts (`shellcheck`) |
| python | `.py` files that aren't valid Python |
| tests | the chat server, tested against a fake phone (`tests/`) |
| javascript | `.js` files that aren't valid JavaScript |
| markdown | untidy `.md` files (`markdownlint`, settings in `.markdownlint-cli2.jsonc`) |
| links | links between `.md` files (and HTML `<img src>` pictures in them) that point to a missing file or heading |
| svg | `.svg` pictures that aren't valid, have no `<title>`, run code or load something from the internet |
| systemd | invalid `.service` files |
| tracker | the tracker doesn't open, or lost its "Plan" sheet or "Status" / "Done on" columns |
| workflow | mistakes in `.github/workflows/checks.yml` (`actionlint`) |

## Step 1: run the checks on the Pi

**Pi**, in `~/projects/private-ai-cluster`:

```bash
./scripts/check.sh
```

**You should see** one block per check, then a summary such as:

```text
Summary: 6 passed, 0 failed, 5 skipped
```

`SKIP` means a tool isn't installed on the Pi. That is fine: GitHub runs
every check anyway. It takes a few seconds.

## Step 2 (optional): install the missing tools on the Pi

`shellcheck` is the most useful one to have locally. **Pi** (asks for your
sudo password, so type it yourself):

```bash
sudo apt install shellcheck
```

**You should see** `Setting up shellcheck ...`. For the JavaScript and
markdown checks you would also need Node.js (`sudo apt install nodejs npm`).
`actionlint` is easiest to leave to GitHub.

## Step 3 (optional): run the checks before every commit

Git can run `scripts/check.sh` just before each commit and stop the commit
if a check fails. **Pi**, in the project folder:

```bash
git config core.hooksPath .githooks
```

**You should see** nothing (no news is good news). From now on, `git commit`
prints `Running scripts/check.sh before this commit...` first. If a check
fails you will see `Commit stopped: a check failed`. Fix the problem,
`git add` the fix and commit again.

- The hook checks the files in the folder as they are now, including changes
  you haven't `git add`-ed yet.
- To skip the checks for one commit in an emergency:
  `git commit --no-verify`. GitHub still checks the pull request.
- To turn the hook off again: `git config --unset core.hooksPath`.

## Step 4: read the result on GitHub

Nothing to install: the file `.github/workflows/checks.yml` turns it on.

1. Open a pull request (or push to one). Near the bottom of its page you
   will see **Checks** with a yellow dot while it runs, then a green tick or
   a red cross. One run takes about a minute.
2. Red cross: click **Details** next to it, then open the step **Run all
   checks**. Look for the `FAIL` lines; the lines just above each one say
   what is wrong and in which file.
3. All runs are listed in the repo's **Actions** tab, where **Run workflow**
   also starts one by hand.

## When a check fails

1. Read the lines above `FAIL`. Most tools print the file, the line number
   and a rule name such as `SC2086` or `MD031`. Searching the rule name
   explains it.
2. Fix the file and run `./scripts/check.sh` again.
3. If a rule is only about style and you disagree with it, it can be turned
   off in its settings file, with a comment saying why. Ask Claude first,
   so a real problem isn't hidden.

## When the safety check flags a home address or an email

The docs use a few made-up values on purpose, such as `192.168.1.50` for
the Pi. They are listed in `scripts/checks/safety-examples.txt`. If the
check flags a value:

- **It's real** (your phone's IP, your email): replace it with one of the
  made-up values from that file. If it was already committed, ask Claude:
  removing it from the history takes extra steps.
- **It's made up:** add it to `safety-examples.txt`, one per line.

## Adding a check later

All checks live in `scripts/check.sh`, each as one `run "name" command`
line, with bigger checks in `scripts/checks/` and tests in `tests/`.
New tests are picked up by themselves if their file name starts with
`test_`. Add the tool's install step to `.github/workflows/checks.yml` if
GitHub's computer doesn't have it.
