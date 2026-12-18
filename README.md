# private-ai-cluster

A private AI cluster built from spare phones and a Raspberry Pi. Each
phone runs a local AI model (Ollama in Termux). The Pi reaches the phones
through SSH tunnels and serves **Guru**, a password-protected chat page you
open from a phone, iPad or laptop on your home Wi-Fi. Nothing leaves the
house, and nothing runs in the cloud.

This is also a learning project: every piece comes with a plain-words
explanation and a "try it yourself" exercise in [`docs/learn/`](docs/learn/).

## How it fits together

```text
 phone / iPad / laptop
        │  home Wi-Fi, port 8080, password
        ▼
 Raspberry Pi ── Guru chat page (webchat/server.py), ai-status
        │  one SSH tunnel per phone (keys only)
        ├──▶ node1  OnePlus Nord 2 · Termux · Ollama  (Pi port 11434)
        ├──▶ node2  spare phone (planned)             (Pi port 11435)
        └──▶ node3  spare phone (planned)             (Pi port 11436)
```

- **Ollama has no password**, so it only listens inside each phone. The Pi
  reaches it through an SSH tunnel, never through an open network port.
- **SSH uses keys only**: password login to the phones is turned off.
- **Everything starts by itself**: Termux:Boot starts `sshd` and Ollama when
  a phone boots, a watchdog restarts them if Android closes Termux, and
  systemd services on the Pi bring back the tunnels (`ai-tunnel@NAME`) and
  the chat page after a reboot.

## What works today

- `node1` (OnePlus Nord 2, 8 GB RAM) answers with `gemma3:1b` at about 7
  tokens per second; `gemma3:4b` is pulled and being compared.
- Guru: login, streamed answers with Markdown, light and dark themes, a
  phone picker with up/down dots, saved chats, a Memory list, steering
  (interrupt or queue a message) and code preview.
- `ai-status` on the Pi shows which phones are up.
- Auto-start passed reboot tests of both the phone and the Pi.

## In progress and next

- Compare `gemma3:1b` and `gemma3:4b` (speed, RAM, answer quality).
- Add two more phones as `node2` and `node3`.
- Free enough RAM on `node1` to run a 7 to 8B model such as `llama3.1:8b`,
  without rooting first ([plan](docs/guides/max-ram.md)).

Ideas for later (image understanding, alerts when a phone goes down, chats
spread across phones, a nightly backup) are listed in the tracker, sheet
"Future ideas".

## Where to find things

| Path | What it is |
| --- | --- |
| [`context.md`](context.md) | Short snapshot for Claude: goal, setup, status, decisions, next steps and links |
| [`docs/learn/`](docs/learn/) | The *why*: beginner learning guide, one concept per chapter, plus the [learning log](docs/learn/learning-log.md) |
| [`docs/guides/auto-start.md`](docs/guides/auto-start.md) | Start Ollama, the tunnels and the watchdog automatically after a reboot |
| [`docs/guides/many-phones.md`](docs/guides/many-phones.md) | Run several phones as AI servers: labels, one tunnel per phone, `ai-status` |
| [`docs/guides/ssh-keys-only.md`](docs/guides/ssh-keys-only.md) | Log in to the phone with a key only, no password |
| [`docs/guides/max-ram.md`](docs/guides/max-ram.md) | How to free RAM on the phone for bigger models |
| [`docs/guides/https-at-home.md`](docs/guides/https-at-home.md) | Serve the chat as `https://` with a home certificate, so the Wi-Fi can't read it (security fix F1) |
| [`docs/guides/tailscale.md`](docs/guides/tailscale.md) | Reach the chat away from home over Tailscale, with no router port opened |
| [`webchat/`](webchat/README.md) | Guru, the chat page on the Pi ([concepts](docs/learn/06-web-chat.md), [code walkthrough](docs/learn/06b-web-chat-code.md)) |
| [`scripts/phone/`](scripts/phone/) | Phone scripts: boot script, turn password login off or on |
| [`scripts/pi/`](scripts/pi/) | Pi scripts and services: `ai-tunnel`, `ai-status`, SSH key setup, systemd units |
| [`scripts/check.sh`](scripts/check.sh) | Automatic checks, also run by GitHub on every pull request ([guide](docs/guides/automatic-checks.md)); tests are in [`tests/`](tests/) |
| `private_ai_cluster_tracker.xlsx` | Task tracker snapshot (sheet "Plan") |

On the Pi the project lives in `~/projects/private-ai-cluster`.

## Hardware

- Raspberry Pi (arm64, Debian 13-based OS): tunnels, chat page, status.
- OnePlus Nord 2 (8 GB RAM, stock Android, not rooted) with Termux from
  F-Droid, Termux:Boot and Termux:API.
- Two more spare phones to join as `node2` and `node3`.

## Ground rules

- Never commit passwords, private keys, tokens or `.env` files. Phone
  usernames and IPs are not stored here either.
- Never set `OLLAMA_HOST=0.0.0.0`; reach Ollama through the tunnel.
- Keep stock Android + Termux on the phones for now; no wiping or flashing.
