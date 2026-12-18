# Project context: Private AI Cluster

_Snapshot: 18 December 2026, afternoon (IST)_

## Goal
Turn a spare OnePlus Nord 2 into a private, local AI server, used from a Raspberry Pi. Next, grow it into a small cluster of phone AI servers (2 more spare phones planned). Later, explore cybersecurity practice on my own devices.

## Hardware and software
- **Raspberry Pi:** user `ironpi`, host `raspberrypi`, arm64, Debian 13-based OS. Git 2.47.3, GitHub CLI signed in.
- **Claude Desktop on the Pi:** version 19.9903.1, installed and confirmed working (Linux beta).
- **Phone:** spare OnePlus Nord 2, 8 GB RAM, factory reset, not rooted, stock Android kept.
- **Phone software:** Termux (from F-Droid), OpenSSH 10.6p2 (port 8022), Ollama 0.40.22 from the Termux repository, models `gemma3:1b` and `gemma3:4b` (pulled, not yet compared).

## Architecture
- Termux on the phone runs OpenSSH (port 8022) and Ollama (port 11434).
- The Pi reaches Ollama only through an SSH tunnel (`-L 11434:localhost:11434`).
- Ollama has no password, so do **not** set `OLLAMA_HOST=0.0.0.0`.
- Claude Code on the Pi can run commands on the phone over SSH.
- Web chat page (`webchat/`): a small Python server on the Pi (port 8080, password login) serves a chat page on home Wi-Fi and passes chats to Ollama through the tunnel, shows a "Thinking" animation while the phone works, then the formatted answer (all at once, or word by word in Settings), with light/dark themes and a phone menu with green/red status dots. Setup steps: `webchat/README.md`.
- **Several phones:** each phone has a label (`node1`, `node2`, `node3`; not the model name, so two Nord 2s can't clash). The label is the `Host` name in `~/.ssh/config` on the Pi (with `HostKeyAlias`) and is saved on the phone in `~/.node-name`. The list of phones and their Pi ports is `~/.config/private-ai/phones.conf` on the Pi (`node1 11434`, `node2 11435`, ...). One tunnel per phone: `ai-tunnel@NAME`. `ai-status` on the Pi shows which phone is up or down. Guide: `docs/many-phones.md`.

## Current status
Working end to end. A test question sent from the Pi through the tunnel was answered by `gemma3:1b` on the phone.
- Test result: about 8.8 s total, 3.3 s of it loading the model, about 7 tokens per second.
- 8 of 10 tasks done (see table). SSH to the phone (`node1`) now accepts keys only; password login is refused. The web chat page (now called Guru, with saved chats and a Memory list) works on the real Pi and phone.
- `node1` is moved to the multi-phone setup and `ai-status` shows it UP. The Pi's own Ollama is removed.
- Auto-start works: after a phone reboot (and one unlock) Termux:Boot starts `sshd` and `ollama serve`, and after a Pi reboot the tunnel comes back by itself. `ai-status` showed node1 UP after both, with nothing started by hand.

## Decisions made
- **Keep stock Android + Termux** for now. Wiping the phone (LineageOS, postmarketOS) was discussed and postponed: no beginner-friendly build for this phone, and a flashing mistake can brick it.
- **More RAM for bigger models (18 Dec, researched, not started):** 7 GB free is impossible (Linux sees 7.3 GiB total). Pure Linux and custom ROMs are not realistic on the Nord 2. Plan: no-root steps first (shorter context, 8-bit KV cache, one model at a time, ADB debloat, phantom process killer off), aiming at `llama3.1:8b` (~5.4 GB). Root only later, preferably on a spare phone. Details: `docs/max-ram.md`; concepts: `docs/learn/09-memory-and-bigger-models.md`.
- Security practice for now: NetHunter Rootless through Termux, or tools on the Pi. Wi-Fi monitor mode does not work on the rootless route; a USB Wi-Fi adapter on the Pi is the better way later.
- Project files live in a private GitHub repo: siliconstories97/private-ai-cluster (renamed from private-ai-server on 18 Dec; GitHub redirects the old URL). The Pi folder was renamed to match on the same day: `~/projects/private-ai-cluster`, and the web chat service was updated to the new path. The live tracker is a Claude artifact; the `.xlsx` in the repo is a snapshot and must be re-downloaded to refresh.

## Learning guide
Beginner concept guide in `docs/learn/` (big picture, Ollama, SSH keys, tunnels, auto-start, web chat, many phones, real devices, memory and bigger models), the only place for concept notes, each chapter with a "try it yourself" exercise. `docs/learn/learning-log.md` gets a "what you learned" note for each piece of work.

## Lessons learned
- Locking the phone screen dropped the SSH session and stopped a download. Do big downloads directly in Termux with `termux-wake-lock`, Termux battery set to Unrestricted, phone on charger.
- The default Termux mirror was very slow (about 2.7 kB/s); `termux-change-repo` switches mirror.
- Run `sshd` on the phone again after a restart of Termux, before connecting from the Pi. (Now done by the boot script at phone startup.)
- Android can close Termux after the screen locks or when memory is short (it happened during a long answer). The phone stays on the Wi-Fi but sshd and Ollama are gone (`Connection refused` on 8022). Protection and a 15-minute watchdog: `docs/auto-start.md` Part 5. If Termux is closed, type `sshd` in Termux, then from the Pi: `ssh node1 ~/.termux/boot/start-ai-server`.
- OnePlus blocks apps from starting at boot until they are allowed under Settings > **Auto launch**. Running a script by hand only proves the script works, not the thing that starts it.
- Ollama was also installed on the Pi and held port 11434, so the Pi answered instead of node1 even with the phone off. Keep the Pi's own Ollama disabled (`sudo systemctl disable --now ollama`) unless it gets its own port as a separate node. `ai-tunnel` and `ai-status` now check that the port is held by `ssh`.

## Commands that work
Phone (Termux):
```bash
termux-wake-lock
sshd
ollama serve        # leave running in one session
ollama pull gemma3:1b
ollama run gemma3:1b
```
Pi, terminal 1 (tunnel, keep open; `NAME` is the phone's label, such as `node1`, once key login is set up):
```bash
ssh -p 8022 -L 11434:localhost:11434 USERNAME@PHONE_IP
ssh -N -L 11434:localhost:11434 NAME
```
Pi, terminal 2:
```bash
curl http://localhost:11434/api/generate -d '{"model":"gemma3:1b","prompt":"Explain SSH in two lines","stream":false}'
```
If port 11434 is busy on the Pi, use 11435 as the first number in the tunnel and in `curl`. Each extra phone uses its own Pi port from `phones.conf`.

Pi, all phones at once (after `docs/many-phones.md`):
```bash
ai-status
```

## Auto-start (done)
- `scripts/phone/start-ai-server`: Termux:Boot script that starts `sshd` and `ollama serve` when the phone boots.
- `scripts/pi/ai-tunnel@.service` + `scripts/pi/ai-tunnel`: systemd template service on the Pi, one tunnel per phone (`ai-tunnel@node1`, ...), kept up with `autossh`. Uses the `Host NAME` entry in `~/.ssh/config` and the port from `phones.conf`. Replaced the single-phone `ai-tunnel.service` (migration in `docs/many-phones.md` Part A).
- Installed: autossh on the Pi, `ai-tunnel@node1` enabled; boot script in `~/.termux/boot/` on node1, and running it by hand works.
- First reboot test (13 Dec) failed: OnePlus blocked Termux:Boot from starting. Fixed on 18 Dec by allowing **Auto launch** (startup launch and launch in background) for Termux and Termux:Boot. Reboot tests of the phone and of the Pi then both passed.
- The chat page did not come back after the Pi reboot (it was only ever started by hand). Fix: `scripts/pi/webchat.service`, a systemd *user* service (no sudo; works at boot because linger is on for ironpi); steps in `webchat/README.md`.
- To check after a reboot: `tail -5 ~/ai-server-boot.log` on the phone (a new "boot script started" line means it ran), and `ai-status` on the Pi.
- Install steps: `docs/auto-start.md`. Concepts explained: `docs/learn/05-auto-start.md`. Needed "Switch SSH to keys only" (`docs/ssh-keys-only.md`), which is done.

## Plan and ETAs
| Task | Status | ETA | Done on |
|---|---|---|---|
| Install Claude Desktop on Pi | Done | 13 Dec 2026 | 13 Dec 2026 |
| Install Termux and OpenSSH on Nord 2 | Done | 14 Dec 2026 | 13 Dec 2026 |
| Connect to phone from Pi over SSH | Done | 14 Dec 2026 | 13 Dec 2026 |
| Install Ollama and run gemma3:1b | Done | 15 Dec 2026 | 13 Dec 2026 |
| Test API through SSH tunnel | Done | 16 Dec 2026 | 13 Dec 2026 |
| Compare 1B and 3B models | In progress (gemma3:4b pulled) | 19 Dec 2026 | |
| Switch SSH to keys only | Done | 20 Dec 2026 | 13 Dec 2026 |
| Build web chat page on Pi | Done | 24 Dec 2026 | 13 Dec 2026 |
| Auto-start server and tunnel | Done | 27 Dec 2026 | 18 Dec 2026 |
| Support several phones (cluster) | In progress (node1 migrated and UP; node2, node3 to add) | 31 Dec 2026 | |

Live tracker: https://claude.ai/artifact/SoR3fGmR62GjwDu1H53zWV

## Next steps
1. Compare `gemma3:4b` with `gemma3:1b` on node1 (speed, RAM, answer quality) and record the results in the tracker notes.
2. Add the two spare phones as `node2` and `node3` (`docs/many-phones.md` Part B).

## Future ideas (not started)
Also in the tracker, sheet "Future ideas". No work on these yet.
- **Image understanding** with `gemma3:4b` (vision): upload a photo and ask about it. Should fit in node1's free RAM.
- **Image generation** on a phone with stable-diffusion.cpp, as a separate service next to Ollama. Slow on CPU: minutes per small image, several GB of RAM, a hot phone.
- **GPU acceleration research:** llama.cpp with Vulkan on the phone's Mali GPU (Dimensity 1200).
- **Down-alerts** to my own phone via ntfy when a node goes down, using `ai-status`'s exit code.
- **The Pi rejoins as its own node**, running its own Ollama on a separate port (not 11434), listed in `phones.conf`.
- **Saved conversations** in a sidebar, like threads, with chat history stored on the Pi. *Done*: merged in Guru (PR 10), with a Memory list.
- **Parallel conversations across phones:** each chat runs on whichever phone is free, so 3 phones answer 3 chats at once. Builds on `phones.conf` and the status checks. Medium.
- **A coordinator** that splits a big ask into smaller tasks, sends them to the phones and combines the answers. Hard, but a good learning project.
- **Tool-using agents:** the model runs actions (search files, run commands), for example `llama3.2:3b` with tool calling.
- **Nightly backup** of saved chats and memory (`~/.local/share/private-ai-chat`) from the Pi to a USB stick or one of the phones, because they live only on the Pi's SD card.
- Honest limit for the last two: 1B to 3B models on a phone CPU are much weaker at planning and much slower than a large cloud model, so they suit simple tasks only.

## Later ideas
- Reach the chat page away from home through a private VPN (Tailscale or WireGuard), never by opening a router port.
- Network monitor that flags unknown devices, with the local model summarising alerts.
- Security lab: scan my own phone with `nmap`, watch traffic with `tcpdump`.
- AI log helper for the Pi's logs.
- Revisit flashing the phone only after the server works and I am comfortable with the command line.

## How to help me
- Give step-by-step commands and say which device each one runs on, with an explanation of each command.
- Wait for my output before assuming a step worked.
- Keep passwords and private keys out of chat.
- Keep the phone ventilated; unplug it if it gets hot or the battery swells.
