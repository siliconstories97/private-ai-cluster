# Project context: Private AI Server

_Snapshot: 13 December 2026_

## Goal
Turn a spare OnePlus Nord 2 into a private, local AI server, used from a Raspberry Pi. Later, explore cybersecurity practice on my own devices.

## Hardware and software
- **Raspberry Pi:** user `ironpi`, host `raspberrypi`, arm64, Debian 13-based OS.
- **Claude Desktop on the Pi:** version 19.9903.1, installed and confirmed working (Linux beta).
- **Phone:** spare OnePlus Nord 2, 8 GB RAM, factory reset, not rooted.

## Planned architecture
- Termux (from F-Droid) on the phone, running OpenSSH (port 8022) and Ollama (port 11434).
- The Pi reaches Ollama only through an SSH tunnel.
- Ollama has no password, so do **not** set `OLLAMA_HOST=0.0.0.0`.
- Claude Code (Code tab on the Pi) can run commands on the phone over SSH.

## Current status
Only the Claude Desktop install is done. No phone setup has been confirmed yet.

## Next steps
Phone (Termux):
```bash
pkg update && pkg upgrade
pkg install openssh ollama
passwd
whoami
ifconfig            # note the wlan0 IP
termux-wake-lock
sshd
ollama serve        # leave running
```
Also set Termux battery usage to unrestricted in Android settings.

Pi, terminal 1:
```bash
ssh -p 8022 -L 11434:localhost:11434 USERNAME@PHONE_IP
ollama run gemma3:1b    # this runs on the phone; /bye to exit
```
Pi, terminal 2:
```bash
curl http://localhost:11434/api/generate -d '{"model":"gemma3:1b","prompt":"Explain SSH in two lines","stream":false}'
```
If port 11434 is busy on the Pi, use 11435 as the first number in the tunnel and in `curl`.

## Plan and ETAs
| Task | Status | ETA |
|---|---|---|
| Install Claude Desktop on Pi | Done | 13 Dec 2026 |
| Install Termux and OpenSSH on Nord 2 | To do | 14 Dec 2026 |
| Connect to phone from Pi over SSH | To do | 14 Dec 2026 |
| Install Ollama and run gemma3:1b | To do | 15 Dec 2026 |
| Test API through SSH tunnel | To do | 16 Dec 2026 |
| Compare 1B and 3B models | To do | 19 Dec 2026 |
| Switch SSH to keys only | To do | 20 Dec 2026 |
| Build web chat page on Pi | To do | 24 Dec 2026 |
| Auto-start server and tunnel | To do | 27 Dec 2026 |

Live tracker: https://claude.ai/artifact/SoR3fGmR62GjwDu1H53zWV

## Later ideas
- Network monitor that flags unknown devices, with the local model summarising alerts.
- Security lab: scan my own phone with `nmap`, watch traffic with `tcpdump`.
- AI log helper for the Pi's logs.

## How to help me
- Give step-by-step commands and say which device each one runs on.
- Wait for my output before assuming a step worked.
- Keep passwords and private keys out of chat.
- Keep the phone ventilated; unplug it if it gets hot or the battery swells.
