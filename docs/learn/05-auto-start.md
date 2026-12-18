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

**Processes and the background.** A *process* is a running program. When you
type `ollama serve`, it keeps the terminal busy until you press Ctrl+C.
Putting `&` at the end runs it in the *background*, so the terminal is free
again. `nohup` ("no hang-up") keeps it running after the terminal that
started it closes.

**Safe to run twice.** A good start-up script checks whether something is
already running before starting it. Then running the script twice doesn't
start two copies that fight over the same port. The fancy word for this is
*idempotent*.

**Two layers of safety on the Pi.** When the connection breaks, autossh
starts ssh again. When autossh itself stops (for example after a clean
disconnect), systemd's `Restart=always` starts autossh again.

**Android plays by its own rules.** Android stops apps it thinks are
wasting battery, and Termux is no exception. Three settings keep it alive:
Termux and Termux:Boot set to **Unrestricted** in Android Settings > Apps >
(app) > Battery, `termux-wake-lock`, and the phone on its charger. After a
reboot, Android runs nothing until the phone is unlocked once. Phone makers
add their own rules on top: on OnePlus, an app may not start by itself at
all until you allow it under **Auto launch** (startup launch and launch in
background). That one switch was why our first reboot test did nothing.

## How this project uses it

The step-by-step guide is `docs/guides/auto-start.md`. The two files:

**Phone: `scripts/phone/start-ai-server`**, copied to `~/.termux/boot/`.
In short, it:

1. writes a line to `~/ai-server-boot.log`, so you can see it ran;
2. runs `termux-wake-lock`, so Android does not pause Termux;
3. starts `sshd` if it is not already running (`pgrep` checks);
4. starts `ollama serve` in the background with `nohup ... &`, writing its
   messages to `~/ollama.log`.

The Ollama line, piece by piece:

```sh
nohup ollama serve >> "$HOME/ollama.log" 2>&1 &
```

`>>` adds the program's messages to the end of a log file, `2>&1` sends
error messages to the same file, and `&` puts it in the background.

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

**A real lesson from this project.** The tunnel once restarted more than 800
times. The log said `exec: autossh: not found` and `status=127`: exit code
127 means "command not found". autossh had never been installed on the Pi.
`Restart=always` kept trying forever, because systemd can't know a retry is
hopeless. The log (`journalctl`) showed the reason in one line. Now
`ai-tunnel` checks for autossh first and tells you to run
`sudo apt install -y autossh`.

## Try it yourself

**Goal:** learn the systemd commands you will use forever.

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

5. **Pi:** count how many times systemd has restarted the tunnel.

   ```bash
   systemctl show -p NRestarts ai-tunnel@node1
   ```

   **You should see** `NRestarts=` and a small number. A number that keeps
   climbing means the tunnel keeps failing: read `journalctl` to see why.

6. **Pi:** watch the tunnel reconnect live. In Termux on the phone, run
   `pkill sshd; sshd` to restart the phone's SSH server. On the Pi:

   ```bash
   journalctl -u ai-tunnel@node1 -f
   ```

   **You should see** the tunnel drop and come back. Press Ctrl+C to stop
   watching.

7. **Phone, in Termux:** see background processes and "safe to run twice".

   ```bash
   sleep 300 &
   pgrep -a sleep
   pkill sleep
   ```

   **You should see** a process number and `sleep 300`, and after `pkill`,
   `pgrep -a sleep` prints nothing. Then run the boot script twice by hand
   (`~/.termux/boot/start-ai-server`, twice, once auto-start is set up) and
   look at its log: the second run starts nothing new.

8. **Phone, in Termux:** read what the boot script did last time.

   ```bash
   cat ~/ai-server-boot.log
   ```

   **You should see** dated lines such as `boot script started`.
