#!/usr/bin/env bash
# Runs on: the Raspberry Pi, any Linux computer, and GitHub Actions.
# Usage:   ./scripts/check.sh        (from anywhere inside the repo)
#
# What it does: runs every automatic check on the repo, one after another,
# and prints PASS, FAIL or SKIP for each. At the end it prints a summary and
# exits with 0 if nothing failed, or 1 if something did. GitHub Actions and
# the pre-commit hook both run this same script, so they always agree.
#
# A check is SKIPPED when its tool isn't installed on this computer (for
# example the Pi may have no Node.js). GitHub Actions sets CHECK_STRICT=1,
# which turns a missing tool into a FAIL, so there every check really runs.
#
# The checks:
#   safety     no keys, tokens, passwords, .env files, home IPs or emails,
#              and Ollama never opened to the network
#   secrets    gitleaks scans every file and every old commit for secrets
#   shell      shellcheck finds mistakes in the shell scripts
#   python     every .py file is valid Python
#   tests      unit tests and a test of the chat server with a fake phone
#   javascript every .js file of the chat page is valid JavaScript
#   markdown   markdownlint checks the .md files are tidy
#   links      links between the .md files point to real files and headings
#   svg        the .svg pictures are valid, run no code and load nothing
#   fonts      the chat page's .woff2 fonts are real, small, licensed and served
#   systemd    the .service files are valid systemd units
#   tracker    the tracker spreadsheet opens and has the columns we use
#   workflow   actionlint checks the GitHub Actions file itself

# The check_* functions below are called through run(), which shellcheck
# can't see, so its "never invoked" and "unreachable" notes are turned off
# here. (Older shellcheck versions, like the Pi's, call it SC2317; newer ones SC2329.)
# shellcheck disable=SC2317,SC2329

set -u
cd "$(dirname "$0")/.." || exit 1

STRICT="${CHECK_STRICT:-0}"
MARKDOWNLINT_VERSION="0.25.0"   # pinned so every computer runs the same rules
PASSED=() FAILED=() SKIPPED=()

if [ -t 1 ]; then GREEN=$'\e[32m' RED=$'\e[31m' YELLOW=$'\e[33m' BOLD=$'\e[1m' OFF=$'\e[0m'
else GREEN="" RED="" YELLOW="" BOLD="" OFF=""; fi

# The repo's files: tracked by git, plus new ones not ignored by .gitignore.
mapfile -t FILES < <(git ls-files --cached --others --exclude-standard | while read -r f; do
  [ -f "$f" ] && printf '%s\n' "$f"; done)
files_ending() { printf '%s\n' "${FILES[@]}" | grep -E "$1\$"; }

# Shell scripts are found by their first line (#!/bin/sh, #!/usr/bin/env bash, ...),
# because some of ours, like scripts/pi/ai-status, have no .sh ending.
shell_scripts() {
  local f
  for f in "${FILES[@]}"; do
    head -n1 "$f" 2>/dev/null | grep -qE '^#!.*/(env )?(ba|da)?sh( |$)' && printf '%s\n' "$f"
  done
}

has() { command -v "$1" >/dev/null 2>&1; }

# run NAME COMMAND...   runs one check and records PASS or FAIL
run() {
  local name="$1"; shift
  printf '%s▶ %s%s\n' "$BOLD" "$name" "$OFF"
  if "$@"; then
    printf '  %sPASS%s\n' "$GREEN" "$OFF"; PASSED+=("$name")
  else
    printf '  %sFAIL%s\n' "$RED" "$OFF"; FAILED+=("$name")
  fi
}

# skip NAME WHY   records a check that couldn't run here
skip() {
  printf '%s▶ %s%s\n' "$BOLD" "$1" "$OFF"
  if [ "$STRICT" = 1 ]; then
    printf '  %sFAIL%s (%s)\n' "$RED" "$OFF" "$2"; FAILED+=("$1")
  else
    printf '  %sSKIP%s (%s)\n' "$YELLOW" "$OFF" "$2"; SKIPPED+=("$1")
  fi
}

# ---------- the checks ----------
check_python_syntax() {
  # ast.parse reads each file exactly like Python would, without running it.
  python3 -c 'import ast, sys
for f in sys.argv[1:]:
    with open(f, encoding="utf-8") as fh:
        ast.parse(fh.read(), f)
print(f"{len(sys.argv) - 1} Python files are valid.")' "$@"
}

check_tests() {
  # PYTHONDONTWRITEBYTECODE: leave no __pycache__ folders behind.
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests 2>&1 | tail -n 25
  return "${PIPESTATUS[0]}"
}

check_javascript() {
  local f ok=0
  for f in "$@"; do node --check "$f" || ok=1; done
  [ "$ok" = 0 ] && echo "$# JavaScript files are valid."
  return "$ok"
}

check_systemd() {
  # systemd-analyze verify reads a unit file the way systemd would. It also
  # checks that the program in ExecStart= exists. On a test computer
  # /usr/local/bin/ai-tunnel isn't installed (the guide copies it there from
  # scripts/pi/), so only that one message is ignored. systemd also reads
  # the computer's own units (under /usr/lib, /etc or /run/systemd), and
  # their warnings are about that computer, not our files, so they are
  # dropped too.
  local f out ok=0
  for f in "$@"; do
    out="$(systemd-analyze verify "$f" 2>&1 \
      | grep -vE 'Command /usr/local/bin/ai-tunnel is not executable' \
      | grep -vE '^/(usr/lib|lib|etc|run)/systemd/')"
    if [ -n "$out" ]; then echo "$out"; ok=1; else echo "$f is valid."; fi
  done
  return "$ok"
}

mapfile -t ALL_PY < <(files_ending '\.py')
mapfile -t ALL_JS < <(files_ending '\.js')
mapfile -t ALL_MD < <(files_ending '\.md')
mapfile -t ALL_SVG < <(files_ending '\.svg')
mapfile -t ALL_FONTS < <(files_ending '\.woff2')
mapfile -t ALL_UNITS < <(files_ending '\.service')
mapfile -t ALL_SH < <(shell_scripts)

run "safety (no secrets or personal info, Ollama stays private)" python3 scripts/checks/check_safety.py "${FILES[@]}"

check_gitleaks() {
  # "git" scans every commit ever made; "dir" scans the files as they are now,
  # including changes not committed yet. --redact hides any secret it finds.
  gitleaks git --no-banner --redact . && gitleaks dir --no-banner --redact .
}

if has gitleaks; then
  run "secrets scan (gitleaks)" check_gitleaks
else
  skip "secrets scan (gitleaks)" "gitleaks is not installed; GitHub runs this check"
fi

if has shellcheck; then
  run "shell scripts (shellcheck)" shellcheck "${ALL_SH[@]}"
else
  skip "shell scripts (shellcheck)" "shellcheck is not installed: sudo apt install shellcheck"
fi

run "python syntax" check_python_syntax "${ALL_PY[@]}"
run "tests (chat server with a fake phone)" check_tests

if has node; then
  run "javascript syntax (node --check)" check_javascript "${ALL_JS[@]}"
else
  skip "javascript syntax (node --check)" "Node.js is not installed"
fi

if has npx; then
  run "markdown style (markdownlint)" \
    npx --yes "markdownlint-cli2@$MARKDOWNLINT_VERSION" "${ALL_MD[@]}"
else
  skip "markdown style (markdownlint)" "Node.js (npx) is not installed"
fi

run "links between docs" python3 scripts/checks/check_links.py "${ALL_MD[@]}"
run "svg pictures" python3 scripts/checks/check_svg.py "${ALL_SVG[@]}"
run "web fonts" python3 scripts/checks/check_fonts.py "${ALL_FONTS[@]}"

if has systemd-analyze; then
  run "systemd units" check_systemd "${ALL_UNITS[@]}"
else
  skip "systemd units" "systemd-analyze is not available on this computer"
fi

run "tracker spreadsheet" python3 scripts/checks/check_tracker.py private_ai_cluster_tracker.xlsx

if has actionlint; then
  run "github workflow (actionlint)" actionlint
else
  skip "github workflow (actionlint)" "actionlint is not installed; GitHub runs this check"
fi

# ---------- summary ----------
echo
printf '%sSummary:%s %s%d passed%s, %s%d failed%s, %s%d skipped%s\n' "$BOLD" "$OFF" \
  "$GREEN" "${#PASSED[@]}" "$OFF" "$RED" "${#FAILED[@]}" "$OFF" "$YELLOW" "${#SKIPPED[@]}" "$OFF"
if [ "${#FAILED[@]}" -gt 0 ]; then
  printf '  failed: %s\n' "${FAILED[@]}"
  echo "Scroll up to the FAIL lines to see what each check found."
  exit 1
fi
[ "${#SKIPPED[@]}" -gt 0 ] && printf '  skipped: %s\n' "${SKIPPED[@]}"
exit 0
