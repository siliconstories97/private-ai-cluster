# What you learned: auto-starting the server and tunnel

This note explains the ideas behind `docs/auto-start.md`. For each idea you get the concept in plain words, then where it shows up in our files, then something to try yourself.

## 1. Processes, and running them in the background

**Concept.** A *process* is a running program. When you type `ollama serve` in Termux, that program keeps the terminal busy until you press Ctrl+C. Putting `&` at the end runs it in the *background*, so the terminal is free again. `nohup` ("no hang-up") keeps it running even after the terminal that started it closes.

**Here.** `scripts/phone/start-ai-server` runs:
```sh
nohup ollama serve >> "$HOME/ollama.log" 2>&1 &
```
`>>` adds the program's messages to the end of a log file. `2>&1` sends error messages to the same file, so nothing is lost.

**Try it (phone, Termux).** Run `sleep 300 &`, then `pgrep -a sleep`. You'll see the process number and its command. Stop it with `pkill sleep`, then run `pgrep -a sleep` again, which should show nothing.

## 2. Checking before starting ("safe to run twice")

**Concept.** A good start-up script checks whether something is already running before it starts it. That way, running the script twice doesn't start two copies, which would fight over the same port. The fancy word for this is *idempotent*.

**Here.** `pgrep -x sshd` asks "is a process called exactly `sshd` running?" The `if ! ...; then` line means "if not, start it". We tested this by running the script twice: the second run started nothing new.

**Try it (phone).** Run the boot script twice by hand, then `cat ~/ai-server-boot.log`. The second run logs only "boot script started".

## 3. Starting things when the device boots

**Concept.** Android doesn't run Termux commands at boot by itself. The **Termux:Boot** add-on runs every script in `~/.termux/boot/` when the phone starts. `termux-wake-lock` asks Android not to put Termux to sleep, which is the same lesson you learned when locking the screen stopped a download.

On Linux (the Pi), the program that starts everything at boot is **systemd**. You describe a background program (a *service*) in a small text file called a *unit file*, and systemd starts it, watches it, and restarts it if it stops.

**Here.** `scripts/pi/ai-tunnel@.service` (a template: one tunnel per phone, `%i` is the phone's label):
- `[Unit]` with `After=network-online.target` means "wait until the network is up".
- `[Service]` with `ExecStart=...` is the command to run, `User=ironpi` says which user runs it, and `Restart=always` plus `RestartSec=10` mean "if it stops, start it again after 10 seconds".
- `[Install]` with `WantedBy=multi-user.target` means "start it at normal boot". `systemctl enable` turns that on.

**Try it (Pi), after installing.** `systemctl status ai-tunnel@node1` shows whether node1's tunnel is running. `journalctl -u ai-tunnel@node1 -n 20` shows its last 20 log lines. `sudo systemctl stop ai-tunnel@node1` stops it, then `sudo systemctl start ai-tunnel@node1` starts it again. Check with `ai-status` in between.

## 4. SSH tunnels (port forwarding)

**Concept.** Ollama listens only *inside* the phone, on port 11434. Nothing on the Wi-Fi can reach it, which is the safe choice because it has no password. An SSH tunnel is a private pipe. With `-L 11434:localhost:11434`, anything sent to port 11434 on the Pi goes through the encrypted SSH connection and comes out at `localhost:11434` on the phone.

**Here.** `-L 127.0.0.1:11434:localhost:11434`. The extra `127.0.0.1` at the front means only the Pi itself can use the tunnel, not other devices on your Wi-Fi. `-N` means "don't open a shell, just keep the tunnel".

**Try it (Pi).** While the tunnel is running, `ss -tlnp | grep 11434` shows the Pi listening on `127.0.0.1:11434`. That listener is the tunnel's entrance.

## 5. Keeping the tunnel alive: autossh and keepalives

**Concept.** Wi-Fi blips and phone reboots kill SSH connections. **autossh** runs `ssh` for you and starts it again when it fails. Keepalives help notice a dead connection quickly: `ServerAliveInterval=30` sends a small "are you there?" message every 30 seconds, and `ServerAliveCountMax=3` gives up after 3 missed answers (about 90 seconds). Then autossh reconnects.

**Here.**
- `-M 0` turns off autossh's old monitoring method and relies on the keepalives instead.
- `AUTOSSH_GATETIME=0` means "keep retrying even if the very first try fails", which happens when the Pi boots before the phone is ready.
- `ExitOnForwardFailure=yes` makes ssh quit, and therefore retry, if the tunnel itself can't be set up.

**What our test showed.** When the connection was cut, autossh reconnected within seconds. When the connection closed *cleanly*, autossh stopped. In that case systemd's `Restart=always` starts it again. That's two layers of safety.

**Try it (Pi), after installing.** Restart the phone's sshd (in Termux: `pkill sshd; sshd`), then watch the Pi reconnect with `journalctl -u ai-tunnel@node1 -f`. Press Ctrl+C to stop watching.

## 6. Key login and the SSH config file

**Concept.** A service runs with nobody at the keyboard, so it can't type a password. Key login works without one: the Pi proves who it is with a private key, and the phone checks it against the public key it stores. `BatchMode=yes` tells ssh "never ask a question". If something needs a password, it fails straight away instead of waiting forever.

`~/.ssh/config` lets you give a host a short name. `Host node1` holds the IP, port, username and key file, so the service just says `node1`. Your IP and username stay out of the repo, and each phone has its own label.

**Try it (Pi).** `ssh -G node1 | grep -E '^(hostname|port|user|identityfile|hostkeyalias) '` prints the settings ssh will actually use for `node1`.

## How we tested before touching your devices

- **shellcheck** reads a shell script and points out common mistakes.
- **systemd-analyze verify** checks that a unit file is valid.
- **Fake stand-ins.** I built a pretend "phone" on a cloud machine. It had an SSH server that accepts only keys, and a tiny web server answering like Ollama. Then I ran the exact command from the service file, cut the connection, and turned the "phone" off and on, to see the tunnel recover.

Testing with fakes is a normal habit. It catches mistakes cheaply. It can't prove everything, though, so the reboot test on your real devices is still the final check.
