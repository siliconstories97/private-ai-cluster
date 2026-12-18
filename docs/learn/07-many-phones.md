# 7. From one phone to several

## The idea in plain words

A group of computers that work as a team is often called a **cluster**, and
each computer in it is a **node**. Going from one phone to three needs four
small ideas.

**1. A label for each machine.** You need a way to say *which* phone you
mean. A label is a short name you choose, like `node1`. It is better than
the phone's model name, because two phones of the same model would get the
same name, and better than the IP address, because the router can change
it. Put a sticker with the label on each phone, so `node2 DOWN` points at a
device you can pick up. The rule: every label is used only once.

**2. One list as the "single source of truth".** If the same fact (node2
uses port 11435) is written in three places, sooner or later one copy is
wrong. So we keep one small list on the Pi, `phones.conf`, and every program
reads it:

```text
node1   11434
node2   11435
node3   11436
```

**3. One port per phone on the Pi.** A port is a numbered door, and only one
program can stand behind each door. Every phone's Ollama listens on 11434
*on the phone*, but on the Pi each tunnel needs its own entrance. So node1
comes in at 11434, node2 at 11435, and so on.

A real lesson from this project: the Pi had its own copy of Ollama, also
listening on 11434. The tunnel could not open its entrance, and the Pi's
Ollama answered every question instead, so node1 looked "up" even with the
phone switched off. That is why the tunnel and `ai-status` now check *who*
is behind the door (`ss -ltnp` shows it), not only that someone answers.

**4. A template service.** Instead of copying the tunnel service file once
per phone, systemd lets you write a **template**: a unit file with `@` in its
name, such as `ai-tunnel@.service`. You start copies of it by putting a word
after the `@`: `ai-tunnel@node1`, `ai-tunnel@node2`. Inside the file, `%i`
is replaced by that word (the *instance name*). One file, as many tunnels as
you like.

**And a health check.** With several machines, you need a quick way to see
which one is unwell. A **health check** asks each one a small question ("what
models do you have?") and reports who answered, and how fast.

## How this project uses it

| Idea | Where it is |
| --- | --- |
| Labels | `Host node1` blocks in `~/.ssh/config` on the Pi, written by `scripts/pi/setup-ssh-key.sh NAME USERNAME PHONE_IP`. It refuses a label already used for another IP. |
| Phone knows its label | The same script saves the label on the phone in `~/.node-name`, so a check can prove which phone answered. |
| Remember phones by label | Each `Host` block has `HostKeyAlias NAME`, so SSH remembers each phone's identity under its label. A new IP from the router is no false alarm. |
| The list | `~/.config/private-ai/phones.conf` (example: `scripts/pi/phones.conf.example`). The setup script adds each phone with the next free port. |
| One port per phone | `scripts/pi/ai-tunnel NAME` looks up the port, checks no name or port is used twice, then runs `autossh -L 127.0.0.1:PORT:localhost:11434 NAME`. |
| Template service | `scripts/pi/ai-tunnel@.service` has `ExecStart=/usr/local/bin/ai-tunnel %i`. |
| Health check | `ai-status` on the Pi checks every phone at the same time: is its tunnel service running, can the Pi log in, does Ollama answer? |
| Chat page | A phone menu with a green dot for phones that answer and a red dot for phones that are down. The browser sends only a label; the server looks up the port in the list. |

One key for all phones: the Pi has one private key, and each phone keeps a
copy of the matching public key. That is like having one house key that you
have had copied into several locks.

Step-by-step instructions are in `docs/guides/many-phones.md`.

## Try it yourself

**Goal:** see a template and a health check at work, using only the Pi. No
second phone needed.

1. **Pi:** read the template and spot `%i`.

   ```bash
   cat scripts/pi/ai-tunnel@.service
   ```

   **You should see** `ExecStart=/usr/local/bin/ai-tunnel %i`.

2. **Pi:** ask systemd what `%i` becomes for a made-up phone name.

   ```bash
   systemctl cat ai-tunnel@node1 | grep ExecStart
   systemctl show -p Description ai-tunnel@pretend
   ```

   **You should see** the template's `ExecStart` line, and
   `Description=SSH tunnel to Ollama on phone pretend`. systemd filled in
   the name for you, even for a phone that does not exist.

3. **Pi:** run the health check.

   ```bash
   ai-status
   ```

   **You should see** one line per phone, with `UP` and a time.

4. **Pi:** break it on purpose, then fix it. Stop one tunnel and check again.

   ```bash
   sudo systemctl stop ai-tunnel@node1
   ai-status
   sudo systemctl start ai-tunnel@node1
   ```

   **You should see** node1 `DOWN` with `tunnel service is inactive`. After
   the start command, wait a few seconds and run `ai-status` again: `UP`.

5. **Pi:** see who stands behind each door.

   ```bash
   sudo ss -ltnp | grep -E '1143[4-9]'
   ```

   **You should see** one line per phone, each ending in `users:(("ssh",...`.
   Any other name there is a program that would answer instead of a phone.

6. **Predict, then check:** what does `ai-status` say if you stop
   `ollama serve` on the phone, but leave the tunnel running? Try it, then
   start Ollama again (in Termux on the phone: `ollama serve`).
