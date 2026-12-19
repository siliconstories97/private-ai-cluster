# Project context: Private AI Cluster

_Snapshot: 19 December 2026, morning (IST)._ A short summary for Claude. Each fact lives in one place: tasks and ideas are in the tracker, steps are in `docs/guides/`, concepts are in `docs/learn/`, and the history is in `docs/learn/learning-log.md`.

## Goal

Turn a spare OnePlus Nord 2 into a private, local AI server, used from a Raspberry Pi. Then grow it into a small cluster of phone AI servers (2 more spare phones planned). Later, try cybersecurity practice on my own devices.

## Hardware and software

- **Raspberry Pi:** user `ironpi`, host `raspberrypi`, arm64, Debian 13-based OS. Git, GitHub CLI and Claude Desktop (Linux beta) installed.
- **Phone `node1`:** OnePlus Nord 2, 8 GB RAM (Linux sees 7.3 GiB), stock Android, not rooted. Termux (F-Droid), Termux:Boot, Termux:API, OpenSSH on port 8022, Ollama from the Termux repository. Models `gemma3:1b` and `gemma3:4b`.

## Architecture

- On each phone, Termux runs `sshd` (8022) and `ollama serve` (11434, phone-only). Never set `OLLAMA_HOST=0.0.0.0`.
- The Pi reaches each phone's Ollama through an SSH tunnel (keys only). There is one tunnel per phone, `ai-tunnel@NAME`, kept up by `autossh`.
- Phone labels (`node1`, `node2`, ...) are the `Host` names in `~/.ssh/config` on the Pi. Ports are listed in `~/.config/private-ai/phones.conf` (`node1 11434`, `node2 11435`, ...). `ai-status` shows which phones are up.
- **Guru** (`webchat/`): a Python chat server on the Pi, on port 8080 (HTTPS once `docs/guides/https-at-home.md` is done), run as the systemd user service `webchat`. Each person logs in with their own name and password (`webchat/users.py`, hashes in `~/.config/private-ai-chat/users.json`) and sees only their own chats and Memory (people can also register on the login page while `users.py signup on`, with a security question for "Forgot password?"), stored in `~/.local/share/private-ai-chat/users/NAME/` on the Pi (not backed up yet). Its look is "Warm & friendly" (`style.css` colour tokens, Source Serif 4 served from the Pi; `docs/learn/12-design.md`).
- Auto-start: Termux:Boot plus a 15-minute watchdog on the phone, and systemd on the Pi. Both reboot tests passed on 18 Dec.

## Current status

Working end to end. Every pull request is checked by GitHub Actions (`scripts/check.sh`). `gemma3:1b` on node1 answers at about 7 tokens/s. 8 of 11 tracker tasks are done. Open tasks: compare gemma3:1b with gemma3:4b, add node2 and node3, and a friend's Tailscale test.

## Decisions

- Keep stock Android + Termux. No wiping or flashing (no beginner-friendly build, and a mistake can brick the phone).
- Bigger models (researched 18 Dec, not started): no-root steps first, aiming at `llama3.1:8b`. Root only later, on a spare phone. See `docs/guides/max-ram.md`.
- The Pi's own Ollama stays disabled. It used to take port 11434 and answer instead of node1.
- Security practice: NetHunter Rootless or tools on the Pi; a USB Wi-Fi adapter on the Pi later for monitor mode.
- The chat must work with the router on and no internet. So at home it is served as `https://` with a certificate from our own home CA (security finding F1, `docs/guides/https-at-home.md`), and Tailscale (installed and signed in on the Pi, 18 Dec) is only for reaching it away from home (`docs/guides/tailscale.md`). Never open a router port. The server warns at start-up if it runs open to the Wi-Fi over plain `http://`.

## Gotchas (details in `docs/learn/08-real-devices.md`)

- Locking the screen can drop SSH and stop downloads. Run long jobs in Termux with `termux-wake-lock`, battery set to Unrestricted, phone on charger.
- OnePlus needs **Auto launch** allowed for Termux and Termux:Boot. Running a script by hand doesn't prove it starts at boot.
- If Android closes Termux (`Connection refused` on 8022), type `sshd` in Termux, then on the Pi run `ssh node1 ~/.termux/boot/start-ai-server`.
- The default Termux mirror is slow. Use `termux-change-repo`.

## Where things are

| What | Where |
|---|---|
| Tasks and future ideas | `private_ai_cluster_tracker.xlsx` (sheets "Plan", "Future ideas"). It is a snapshot of the live tracker: <https://claude.ai/artifact/SoR3fGmR62GjwDu1H53zWV> |
| Step-by-step guides | `docs/guides/` (ssh-keys-only, auto-start, many-phones, max-ram, automatic-checks, https-at-home, tailscale), `webchat/README.md` |
| Concepts and exercises | `docs/learn/` (chapters 01 to 12, 06b), `docs/learn/learning-log.md` |
| Automatic checks | `scripts/check.sh` (run before each commit), `tests/`, `.github/workflows/checks.yml` (runs on every PR) |
| Scripts and services | `scripts/phone/`, `scripts/pi/` |
| Repo on the Pi | `~/projects/private-ai-cluster`, private GitHub repo `siliconstories97/private-ai-cluster` |

## Next steps

1. Compare `gemma3:4b` with `gemma3:1b` on node1 (speed, RAM, answer quality) and record the results in the tracker.
2. Add the two spare phones as `node2` and `node3` (`docs/guides/many-phones.md` Part B).
3. A friend tests Guru from their own phone over Tailscale (`docs/guides/tailscale.md` Step 5).
