# private-ai-cluster

A private AI cluster built from spare phones and a Raspberry Pi. Each
phone runs a local AI model (Ollama in Termux). The Pi reaches the phones
through SSH tunnels and serves **Guru**, a password-protected chat page you
open from a phone, iPad or laptop on your home Wi-Fi. Nothing leaves the
house, and nothing runs in the cloud.

This is also a learning project: every piece comes with a plain-words
explanation and a "try it yourself" exercise in [`docs/learn/`](docs/learn/).

<p align="center">
  <img src="docs/assets/readme/hero.svg" width="100%" alt="A house. Inside it: your phone, iPad or laptop on the left, a Raspberry Pi in the middle, and spare phones on the right that run the AI. A question travels from you to the Pi, through a locked tunnel to a phone, and the answer comes back. A crossed-out cloud outside: nothing goes to the cloud.">
</p>

## The idea in one minute

Most AI chat apps send what you type to a big company's computers. This
project does the opposite: it turns **old phones you already own** into a
small AI that lives **inside your home**. You chat with it from your own
phone, iPad or laptop, like any chat app, but your words never leave the
house.

<p align="center">
  <img src="docs/assets/readme/idea.svg" width="100%" alt="Think of it like a restaurant in your own house. You are the guest who orders on your phone or iPad. The Raspberry Pi is the waiter: it checks your password and takes the order to the kitchen. The phones are the kitchen: the AI model cooks the answer and sends it back. The kitchen door is locked and only the waiter has the key.">
</p>

| In the picture | In real life | Its job |
| --- | --- | --- |
| 🧑 The guest | You, on a phone, iPad or laptop | Ask a question in **Guru**, the chat page |
| 🛎️ The waiter | A Raspberry Pi, a credit-card-sized computer | Checks your password and carries questions and answers |
| 🧑‍🍳 The kitchen | Spare phones in a drawer, each running an AI model | Think up the answer |
| 🔒 The locked door | An SSH tunnel, opened only with a secret key | Keeps everyone else out of the kitchen |

## Follow one question from start to finish

<p align="center">
  <img src="docs/assets/readme/journey.svg" width="80%" alt="Five steps. 1, you ask in Guru. 2, the Raspberry Pi checks your password. 3, the question travels through a locked, scrambled tunnel. 4, a phone's AI model writes the answer. 5, the answer appears word by word and never left your home.">
</p>

1. **You ask.** You type a question in Guru on your phone, iPad or laptop.
2. **The Pi checks it's you.** Guru only opens with your password.
3. **It travels through a locked tunnel.** The question is scrambled
   (encrypted) on its way to the phone, so nobody on the Wi-Fi can read it.
4. **A phone thinks.** The AI model on the phone writes the answer.
5. **The answer appears, word by word**, back the same way.

## Why it is private

<p align="center">
  <img src="docs/assets/readme/privacy.svg" width="100%" alt="Left, most AI apps: your words leave home and go to a company's computers far away. Right, this project: your words go round inside your home and never leave it, and it works even with the internet switched off.">
</p>

## How it stays safe

<p align="center">
  <img src="docs/assets/readme/locks.svg" width="100%" alt="Lock 1: a password on Guru. Lock 2: a secret key instead of a password, held only by the Pi. Lock 3: the AI never listens on the Wi-Fi; only the tunnel reaches it.">
</p>

<details>
<summary><b>For the technically curious: how the pieces connect</b></summary>

```mermaid
flowchart LR
    you["📱 phone / iPad / laptop"] -- "home Wi-Fi, port 8080, password" --> guru
    subgraph pi["Raspberry Pi"]
        guru["Guru chat page<br/>webchat/server.py"]
        status["ai-status"]
    end
    guru == "SSH tunnel, keys only<br/>Pi port 11434" ==> n1["node1<br/>OnePlus Nord 2<br/>Termux + Ollama"]
    guru -. "Pi port 11435 (planned)" .-> n2["node2<br/>spare phone"]
    guru -. "Pi port 11436 (planned)" .-> n3["node3<br/>spare phone"]
```

- **Ollama has no password**, so it only listens inside each phone. The Pi
  reaches it through an SSH tunnel, never through an open network port.
- **SSH uses keys only**: password login to the phones is turned off.
- **Everything starts by itself**: Termux:Boot starts `sshd` and Ollama when
  a phone boots, a watchdog restarts them if Android closes Termux, and
  systemd services on the Pi bring back the tunnels (`ai-tunnel@NAME`) and
  the chat page after a reboot.

The full story, one idea per chapter, is in
[the big picture](docs/learn/01-big-picture.md).

</details>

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
