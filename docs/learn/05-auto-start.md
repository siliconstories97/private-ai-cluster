# 5. Starting things automatically

## The idea in plain words

So far, after every reboot you had to start `sshd` and `ollama serve` on the
phone, and open the tunnel on the Pi, by hand. Computers have ways to start
programs on their own:

- **Termux:Boot (phone).** A small add-on app for Termux. When Android has
  finished starting, it runs every script in `~/.termux/boot/`. Android only
  lets it run after you unlock the phone once.
- **systemd (Pi).** The "manager" program that starts almost everything on the
  Pi's Linux. Each thing it manages is a **service**, described by a short
  text file called a **unit file**. systemd can start a service at boot,
  restart it when it crashes, and keep its log.
- **autossh (Pi).** A wrapper around `ssh` that watches the connection and
  starts it again when it drops (for example when the phone reboots or leaves
  the Wi-Fi).

A program that runs in the background with nobody watching is often called a
**daemon**. That is the `d` at the end of `sshd` and `systemd`.

**Why keys came first:** a service has no keyboard. If SSH asked for a
password, it would wait forever. Key login (chapter 3) makes it possible.

## How this project uses it

The step-by-step guide is `docs/auto-start.md`. The two files:

**Phone: `scripts/phone/start-ai-server`**, copied to `~/.termux/boot/`.
In short, it:

1. writes a line to `~/ai-server-boot.log`, so you can see it ran;
2. runs `termux-wake-lock`, so Android does not pause Termux;
3. starts `sshd` if it is not already running (`pgrep` checks);
4. starts `ollama serve` in the background with `nohup ... &`, writing its
   messages to `~/ollama.log`.

**Pi: `scripts/pi/ai-tunnel@.service`**, copied to `/etc/systemd/system/`.
It is a *template*: one file that makes one tunnel per phone (chapter 7
explains templates). `%i` is replaced by the phone's label, so
`ai-tunnel@node1` runs `ai-tunnel node1`. The small script
`scripts/pi/ai-tunnel` looks up node1's Pi port in the phone list and starts
autossh. The important lines:

```ini
[Unit]
# Wait for the network first
After=network-online.target

[Service]
# Run as you, so it uses your SSH key
User=ironpi
# %i becomes the label: autossh -M 0 -N ... -L 127.0.0.1:PORT:localhost:11434 node1
ExecStart=/usr/local/bin/ai-tunnel %i
# If it ever stops, start it again, after 10 seconds
Restart=always
RestartSec=10

[Install]
# Start it at every normal boot
WantedBy=multi-user.target
```

(This is a shortened copy: the `...` stands for the options in the table
below, which live in `scripts/pi/ai-tunnel`. In systemd files, a comment
must be on its own line, starting with `#`.)

Some of the SSH options it uses:

| Option | Meaning |
| --- | --- |
| `BatchMode=yes` | Never ask a question; fail instead (there is no one to answer) |
| `ServerAliveInterval=30` | Send a "still there?" message every 30 seconds |
| `ServerAliveCountMax=3` | After 3 missed replies, treat the link as dead and reconnect |
| `ExitOnForwardFailure=yes` | Give up if port 11434 can't be opened, instead of running uselessly |

## Try it yourself

**Goal:** learn the four systemd commands you will use forever.

1. **Pi:** look at the service.

   ```bash
   systemctl status ai-tunnel@node1
   ```

   **You should see** `active (running)` and the last few log lines. Press `q`.

2. **Pi:** read its log.

   ```bash
   journalctl -u ai-tunnel@node1 -n 20
   ```

   **You should see** the last 20 lines it logged, with times.

3. **Pi:** test `Restart=always`. Find the autossh process and stop it
   rudely, as if it crashed.

   ```bash
   pgrep -a autossh
   sudo pkill autossh
   sleep 15
   systemctl status ai-tunnel@node1
   ```

   **You should see** the service `active (running)` again, with a new
   process number and a recent start time. systemd brought it back.

4. **Pi:** see which services start at boot.

   ```bash
   systemctl list-unit-files --state=enabled
   ```

   **You should see** `ai-tunnel@node1.service` (one line per phone) in the
   list, next to the Pi's own services such as `ssh.service`.

5. **Phone, in Termux:** read what the boot script did last time.

   ```bash
   cat ~/ai-server-boot.log
   ```

   **You should see** dated lines such as `boot script started`.
