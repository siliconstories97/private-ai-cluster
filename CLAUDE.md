# Private AI Cluster: instructions for Claude Code

Read `context.md` first. It holds the goal, setup, current status, decisions and the plan.

## About me

- I am a complete beginner and I am doing this project to learn.
- With every command, tell me: which device it runs on (Pi or phone), what it does, and what I should see.
- Give one step at a time and wait for my output before assuming it worked.
- **Pi commands: run them yourself.** For anything on the Pi, show me a short summary of the exact commands, wait for my approval, then run them yourself (for example through Remote Control) and report what happened. If a command asks for my sudo password, stop and tell me. Phone (Termux) steps that can't be reached from the Pi are still mine to type.
- Prefer small, reversible steps. Explain the "why" in plain words.

## Rules

- Never commit or print passwords, private keys, tokens or .env files.
- Do not set OLLAMA_HOST=0.0.0.0. Ollama has no password, so it is reached only through an SSH tunnel.
- Do not wipe or reflash the phone. We chose to keep Android + Termux for now.
- Keep security practice limited to my own devices.
- Ask before committing and pushing. Show me `git status` first.
- Before asking to commit, run `./scripts/check.sh` and report its summary. Fix any FAIL first. If you add a new kind of file (a new language, a new service), add a check for it in `scripts/check.sh`, and add tests in `tests/` for new or changed code in `webchat/`. GitHub Actions runs the same script on every pull request (see `docs/guides/automatic-checks.md`).
- Phone commands must be run in Termux or in an SSH session to it. Locking the phone screen can drop the connection, so long downloads are best run directly in Termux with `termux-wake-lock`.

## Learning

- I am learning, so for every piece of work: first explain the concepts in plain words, then how we implemented them.
- Add a short "what you learned" note to `docs/learn/learning-log.md` for each piece of work, with a hands-on "try it yourself" exercise where possible.
- The concept guide is in `docs/learn/`. Update its chapters when the setup changes. Put concept notes there, not in separate "learn" files elsewhere, so there is one place to learn.
- Step-by-step ("how to") guides go in `docs/guides/`.

## Tracker

- `private_ai_cluster_tracker.xlsx` in this folder is the task tracker (sheet "Plan").
- When a task is finished, set Status to Done and fill "Done on", then tell me what changed.
- The tracker is the only task list. `context.md` is a short snapshot with links: update its status and next steps when tasks change, and don't copy the task table or ideas into it.

## Environment

- This folder is on the Raspberry Pi (user ironpi), at ~/projects/private-ai-cluster.
- The AI model runs on the phone (OnePlus Nord 2) in Termux.
- The phone's username and IP are not stored in this repo. Ask me, or check Android Settings > Wi-Fi.
