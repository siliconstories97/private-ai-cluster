# Learning guide: how the private AI cluster works

This folder explains the ideas behind this project, one idea per chapter.
Each chapter has three parts:

1. **The idea in plain words.** What it is and why it exists.
2. **How this project uses it.** The real commands and files in this repo.
3. **Try it yourself.** A small, safe exercise you run on your own devices.

You do not need to read it all at once. Read a chapter, do its exercise,
then come back for the next one.

## Chapters

| # | Chapter | You will learn |
| --- | --- | --- |
| 1 | [The big picture](01-big-picture.md) | How the phone, the Pi and your browser fit together |
| 2 | [Local AI models and Ollama](02-local-llms-ollama.md) | What a model is, what Ollama does, what an API is |
| 3 | [SSH and key pairs](03-ssh-and-keys.md) | Logging in to another computer safely, without a password |
| 4 | [SSH tunnels](04-ssh-tunnels.md) | Reaching a service that is locked to "this device only" |
| 5 | [Starting things automatically](05-auto-start.md) | Termux:Boot, systemd services and autossh |
| 6 | [The web chat page](06-web-chat.md) | Web servers, logins, cookies and streaming answers |
| 6b | [The chat page's code, idea by idea](06b-web-chat-code.md) | Where each web idea lives in `webchat/`, with small exercises |
| 7 | [From one phone to several](07-many-phones.md) | Labels, one list of phones, ports per phone, systemd templates, health checks |
| 8 | [Living with real devices](08-real-devices.md) | Reading errors, finding the phone's IP, Android stopping Termux, RAM and CPU, why no GPU |
| 9 | [Memory, and fitting a bigger model](09-memory-and-bigger-models.md) | Why 8 GB isn't 8 GB, quantization, the KV cache, root vs ADB, why pure Linux is hard |
| 10 | [Automatic checks](10-automatic-checks.md) | Linters, tests, stand-ins for real devices, git hooks, GitHub Actions (CI) |
| 11 | [Security review](11-security-review.md) | Threat model, attack surface, XSS/CSRF/SSRF/traversal/brute force/prompt injection, what held and what didn't, HTTPS and a home CA |
| 12 | [Making a page look professional](12-design.md) | Hierarchy, consistency, grouping, design tokens (CSS variables), web fonts, contrast ratio |

The [learning log](learning-log.md) has a short "what you learned" note for
each piece of work done in this project.

**Where the step-by-step guides are:** the *how* guides sit next door, in
`docs/guides/`: [ssh-keys-only.md](../guides/ssh-keys-only.md),
[auto-start.md](../guides/auto-start.md),
[many-phones.md](../guides/many-phones.md),
[max-ram.md](../guides/max-ram.md),
[automatic-checks.md](../guides/automatic-checks.md),
[https-at-home.md](../guides/https-at-home.md) and
[tailscale.md](../guides/tailscale.md), plus
[webchat/README.md](../../webchat/README.md) for the chat page. This folder
is the only place for the *why*.

## How to learn while Claude does the work

- **Read the concept first, then the steps.** Each guide in `docs/guides/` (for
  example `docs/guides/ssh-keys-only.md`) is the *how*. This folder is the *why*.
- **Type the commands yourself** on the phone and the Pi, even when a script
  could do it. Your fingers remember what your eyes skim.
- **Predict before you run.** Before each command, say out loud what you
  expect to see. When the output is different, that is where the learning is.
- **Break things on purpose, safely.** Each "try it yourself" exercise shows
  what an error looks like, so it will not scare you when it happens for real.
- **Ask "why?"** Whenever Claude gives you a command you don't understand,
  ask what each part does. That is always a good question.

## Words you will meet

| Word | Plain meaning |
| --- | --- |
| Terminal / shell | The text window where you type commands |
| Termux | An app that gives the Android phone a Linux terminal |
| Server | A program that waits for requests and answers them |
| Port | A numbered "door" on a device. One program listens behind each door |
| localhost / 127.0.0.1 | "This same device". Only programs on the device itself can reach it |
| IP address | The device's address on your Wi-Fi, such as `192.168.1.23` |
| API | A way for programs to talk to a program, by sending it requests |
| JSON | A text format for data, with `{"name": "value"}` pairs |
| Cluster / node | A team of computers working together / one computer in it |
| CI | Continuous integration: checks that run by themselves on every change |
