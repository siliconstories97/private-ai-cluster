# Auto-start the AI server and tunnel

Goal: after a reboot of the phone or the Pi, everything comes back on its own.

- **Phone:** the Termux:Boot app runs `scripts/phone/start-ai-server` at boot. It starts `sshd` and `ollama serve`.
- **Pi:** a systemd service, `scripts/pi/ai-tunnel.service`, uses `autossh` to keep the SSH tunnel to the phone open, and reconnects if it drops.

Do the parts in order and check each step before the next.

## Before you start

- **Key login must work first.** The Pi service runs with no one at the keyboard, so it cannot type a password. Finish `docs/ssh-keys-only.md` before Part 3. That guide makes the key and adds a `Host phone` entry to `~/.ssh/config` on the Pi, which this service uses, so your IP and username stay out of the repo. Check it from the Pi with `ssh phone`: it should log in without asking for a password.
- **Give the phone a fixed IP.** In your router's settings, reserve the phone's current IP for it (often called "DHCP reservation" or "static lease"). If the IP changes, the tunnel cannot find the phone.
- Nothing here sets `OLLAMA_HOST=0.0.0.0`. Ollama still listens on the phone's localhost only, and is reached only through the tunnel.

## Part 1: phone, install Termux:Boot

1. **Phone:** install **Termux:Boot** from **F-Droid**. It must come from the same place as Termux (F-Droid), or Android will not let them work together.
2. **Phone:** open the Termux:Boot app once, then close it. This tells Android it may run at boot. You should see a short text screen; that is all it shows.
3. **Phone:** in Android Settings > Apps > Termux:Boot > Battery, choose **Unrestricted** (Termux itself is already set this way).

## Part 2: phone, add the boot script

Run these in Termux on the phone (or over SSH from the Pi).

1. **Phone:** make the folder Termux:Boot reads from.
   ```bash
   mkdir -p ~/.termux/boot
   ```
   You should see no output.
2. **Phone:** create the script. Open the editor with `nano ~/.termux/boot/start-ai-server`, paste the contents of `scripts/phone/start-ai-server` from this repo, then save with Ctrl+O, Enter, and exit with Ctrl+X.
   (Or, from the Pi in this folder: `scp scripts/phone/start-ai-server phone:.termux/boot/`.)
3. **Phone:** let it run as a program.
   ```bash
   chmod +x ~/.termux/boot/start-ai-server
   ```
   You should see no output.
4. **Phone:** test it without rebooting. If `ollama serve` is already running in another session, stop it first with Ctrl+C there.
   ```bash
   ~/.termux/boot/start-ai-server
   cat ~/ai-server-boot.log
   pgrep -a ollama
   ```
   You should see lines like `boot script started` and `ollama serve started`, and `pgrep` should print a line containing `ollama serve`. Ollama's own messages go to `~/ollama.log`.

## Part 3: Pi, install the tunnel service

Run these in a terminal on the Pi, in `~/projects/private-ai-server`.

1. **Pi:** install autossh, a helper that restarts SSH when the connection drops.
   ```bash
   sudo apt install autossh
   ```
   You should see it download and install, ending with no error.
2. **Pi:** test the `phone` name once by hand. This also makes sure the phone's fingerprint is stored, which the service needs because it cannot answer the "Are you sure?" question.
   ```bash
   ssh phone echo ok
   ```
   You should see `ok`, with no password prompt. If it asks for a password, key login is not set up yet: stop here.
3. **Pi:** close any tunnel you opened by hand (Ctrl+C in that terminal), because the service needs port 11434.
4. **Pi:** copy the service file into place, then tell systemd about it.
   ```bash
   sudo cp scripts/pi/ai-tunnel.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```
   You should see no output.
5. **Pi:** turn it on now, and at every boot.
   ```bash
   sudo systemctl enable --now ai-tunnel
   systemctl status ai-tunnel
   ```
   You should see `active (running)` in green. Press `q` to leave the status view.
6. **Pi:** check the model answers through the tunnel.
   ```bash
   curl http://localhost:11434/api/tags
   ```
   You should see some JSON listing `gemma3:1b`.

If port 11434 is busy on the Pi, change `127.0.0.1:11434` to `127.0.0.1:11435` in `/etc/systemd/system/ai-tunnel.service`, run `sudo systemctl daemon-reload` and `sudo systemctl restart ai-tunnel`, and use 11435 in `curl`.

## Part 4: the real test, reboot

1. **Phone:** restart the phone. Unlock it once after it starts (Android does not run apps before the first unlock). Wait about two minutes.
2. **Pi:** run `curl http://localhost:11434/api/tags` again. You should see the same JSON, without having started anything by hand.
3. **Pi:** restart the Pi with `sudo reboot`, wait for it to come back, and run the same `curl`.

## If something goes wrong

- **Pi:** see what the tunnel is doing: `journalctl -u ai-tunnel -n 30`. `Permission denied` means key login is not working; `Connection refused` or `timed out` means sshd is not running on the phone, or the IP changed.
- **Phone:** read `~/ai-server-boot.log` and `~/ollama.log`.
- **Phone:** if the boot script never ran, open Termux:Boot once more and check its battery setting.

## How to undo

- **Pi:** `sudo systemctl disable --now ai-tunnel`, then `sudo rm /etc/systemd/system/ai-tunnel.service` and `sudo systemctl daemon-reload`.
- **Phone:** `rm ~/.termux/boot/start-ai-server`. You can then uninstall Termux:Boot.
