# Learning log

One short "what you learned" note per piece of work in this project. Newest
first. Each note says the concept, how we built it, and one thing to try.

## 13 Dec 2026: a tunnel that restarted 800 times

- **Concept:** `Restart=always` makes systemd start a service again whenever
  it stops, even when it can never work. The log showed
  `exec: autossh: not found` again and again: a missing program, not a
  network problem. The log (`journalctl`) is the first place to look.
- **How we fixed it:** installed autossh (`sudo apt install -y autossh`).
  `ai-tunnel` now checks for autossh first and prints that command,
  `ai-status` names it as the reason, and `docs/many-phones.md` Part A
  installs it.
- **Try it yourself:** run `systemctl show -p NRestarts ai-tunnel@node1` on
  the Pi. That counter is how many times systemd has restarted the tunnel.
  A healthy tunnel stays at a small number.

## 13 Dec 2026: lessons from the first night on the real phone

- **Concept:** error messages name the layer that failed. `Connection
  refused` means the phone is there but nothing listens (Android had stopped
  Termux); `No route to host` means the phone isn't on the network at all
  (it was off). Android hides network details from apps, so `ifconfig` in
  Termux gives odd output, and it stops apps to save battery unless they are
  set to Unrestricted. `ollama ps` and `free -h` show that gemma3:1b uses
  1.2 GB of RAM, runs on `100% CPU` (Ollama can't use the Mali GPU), and
  leaves about 3.6 GB available.
- **How we used it:** a `Host node1` entry in `~/.ssh/config` makes
  `ssh node1` work for every SSH tool; a shell alias in `~/.bashrc` only
  shortens what you type. The phone's IP comes from Android Settings, not
  `ifconfig`.
- **Try it yourself:** chapter [8](08-real-devices.md). Make each error on
  purpose (exercise 1) and say which layer it points at before reading the
  table.

## 13 Dec 2026: one place to learn

- **Concept:** one source of truth works for documents too, not only for
  `phones.conf`. Three separate "what you learned" files had grown up beside
  this guide, and two copies of an idea drift apart.
- **How we did it:** folded `docs/learning/ssh-keys-only.md` into chapter 3
  and `docs/learn-auto-start.md` into chapter 5, then deleted them and fixed
  every link. Updated chapters 3 to 6 for labels like `node1`, the chat
  page's real port (8080) and the autossh lesson, and added chapter 8.
- **Try it yourself:** run `git log --stat -1 -- docs/learn` on the Pi after
  pulling. It lists which files the last change to the guide touched, with a
  `+` and `-` count for each.

## 13 Dec 2026: node1 was "up" with the phone switched off

- **Concept:** a port is a door with room for one program. Ollama was also
  installed on the Pi and held 11434, so the tunnel could not open its
  entrance there, and the Pi's own Ollama answered every question. A health
  check that only asks "does someone answer?" was fooled. A good check also
  asks "is it the right someone?".
- **How we fixed it:** `ss -ltnp` lists who listens on each port. The tunnel
  (`ai-tunnel`) now refuses to start if its port is taken and says by whom.
  `ai-status` shows `WRONG` when the port is not held by `ssh`, or when the
  phone is unreachable but something still answers. The chat page shows a red
  dot and refuses to send chats there. `setup-ssh-key.sh` skips busy ports.
- **Try it yourself:** run `sudo ss -ltnp | grep 11434` on the Pi. Read the
  last part of the line: which program is behind that door? Then do exercise
  5 in chapter [7](07-many-phones.md).

## 13 Dec 2026: getting ready for several phones

- **Concept:** to grow from one machine to many, give each one a unique
  label (`node1`, not the model name), keep one list that every program
  reads (`phones.conf`), give each phone its own port on the Pi, and use a
  systemd *template* (`ai-tunnel@.service`, where `%i` becomes the label)
  instead of copying a service file per phone. A health check (`ai-status`)
  tells you which machine is down, and why.
- **How we built it:** `setup-ssh-key.sh NAME USERNAME PHONE_IP` writes the
  `Host NAME` entry (with `HostKeyAlias`), saves the label on the phone and
  adds the phone to the list with the next free port. `ai-tunnel NAME`
  reads the list and starts autossh. The chat page got a phone menu with
  green and red dots. Tested on stand-ins: two fake phones (a real SSH
  server and a fake Ollama) with real autossh tunnels.
- **Try it yourself:** chapter [7](07-many-phones.md). Run `ai-status`,
  stop one tunnel with `sudo systemctl stop ai-tunnel@node1`, run it again
  and read the reason it gives. Then start the tunnel again.

## 13 Dec 2026: a password-protected chat page

- **Concept:** a web server answers HTTP requests. After login it hands the
  browser a *signed cookie*, so it can recognise you without asking again.
  The password is stored only as a *hash*. Answers *stream* from Ollama to
  the page word by word.
- **How we built it:** `webchat/server.py` uses only Python's standard
  library, on port 8080. `webchat/set_password.py` saves the hash outside the
  repo. 5 wrong passwords lock logins for a minute.
- **Try it yourself:** chapter [6](06-web-chat.md), exercise 2: use
  `curl -i` to see the server send you to `/login` when you have no cookie.

## 13 Dec 2026: auto-start for the phone and the tunnel

- **Concept:** computers can start programs by themselves. Termux:Boot runs
  scripts when the phone boots; systemd starts and restarts services on the
  Pi; autossh brings a dropped SSH tunnel back.
- **How we built it:** `scripts/phone/start-ai-server` starts `sshd` and
  `ollama serve` only if they aren't running yet. A systemd service on the
  Pi runs autossh with keepalives, so a dead link is noticed in about 90
  seconds.
- **Try it yourself:** chapter [5](05-auto-start.md), exercise 3: kill
  autossh on purpose and watch systemd bring it back.

## 13 Dec 2026: SSH with keys only

- **Concept:** a key pair proves who you are without a password. The phone
  keeps the public half (a lock); the private half (the key) never leaves
  the Pi. Then the password door can be shut.
- **How we built it:** `scripts/pi/setup-ssh-key.sh` makes the key, copies
  the public half with `ssh-copy-id` and writes a `Host` entry.
  `scripts/phone/disable-password-login.sh` turns passwords off safely, with
  a backup, a settings check (`sshd -t`) and an undo script.
- **Try it yourself:** chapter [3](03-ssh-and-keys.md), exercise 7: watch
  the handshake with `ssh -v`.

## 13 Dec 2026: the learning guide itself

- **Concept:** documentation is part of the project. A *how* guide (steps)
  is easier to follow when there is a *why* guide (concepts) beside it.
- **How we built it:** one Markdown file per concept in `docs/learn/`, each
  with the same three parts: the idea, how this project uses it, try it
  yourself. Markdown is plain text with a few symbols: `#` for headings,
  `-` for lists, backticks for `code`. GitHub turns it into a neat page.
- **Try it yourself:** open `docs/learn/README.md` on GitHub, then open it on
  the Pi with `less docs/learn/README.md` (press `q` to quit). Same file, two
  views. Then add a line of your own to this log, and run `git diff` to see
  exactly what you changed.

## 13 Dec 2026: first answer through the tunnel

- **Concept:** a model server (Ollama) on one device, reached from another
  device through an SSH tunnel, because the server has no password.
- **How we built it:** `sshd` and `ollama serve` in Termux on the phone,
  `ssh -p 8022 -L 11434:localhost:11434 ...` on the Pi, then `curl` to the
  API. About 7 tokens per second with `gemma3:1b`.
- **Try it yourself:** chapters [2](02-local-llms-ollama.md) and
  [4](04-ssh-tunnels.md).
