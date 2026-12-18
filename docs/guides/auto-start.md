# Auto-start the AI server and tunnel

Goal: after a reboot of the phone or the Pi, everything comes back on its own.

- **Phone:** the Termux:Boot app runs `scripts/phone/start-ai-server` at boot. It starts `sshd` and `ollama serve`.
- **Pi:** a systemd template service, `scripts/pi/ai-tunnel@.service`, keeps one SSH tunnel open per phone with `autossh`, and reconnects if it drops. `ai-tunnel@node1` is the tunnel to the phone labelled `node1`, `ai-tunnel@node2` to `node2`, and so on.

In the commands below, replace `NAME` with your phone's label (for example `node1`). With several phones, do Parts 1 and 2 on each phone, and steps 5 and 6 of Part 3 once per label.

Do the parts in order and check each step before the next.

## Before you start

- **Key login must work first.** The Pi service runs with no one at the keyboard, so it cannot type a password. Finish `docs/guides/ssh-keys-only.md` before Part 3. That guide makes the key, adds a `Host NAME` entry to `~/.ssh/config` on the Pi, and adds the phone to `~/.config/private-ai/phones.conf` with its Pi port. This service uses both, so your IP and username stay out of the repo. Check it from the Pi with `ssh NAME`: it should log in without asking for a password, and `cat ~/.config/private-ai/phones.conf` should show a line like `node1 11434`.
- **Give the phone a fixed IP.** In your router's settings, reserve the phone's current IP for it (often called "DHCP reservation" or "static lease"). If the IP changes, the tunnel cannot find the phone.
- Nothing here sets `OLLAMA_HOST=0.0.0.0`. Ollama still listens on the phone's localhost only, and is reached only through the tunnel.

## Part 1: phone, install Termux:Boot

1. **Phone:** install **Termux:Boot** from **F-Droid**. It must come from the same place as Termux (F-Droid), or Android will not let them work together.
2. **Phone:** open the Termux:Boot app once, then close it. This tells Android it may run at boot. You should see a short text screen; that is all it shows.
3. **Phone:** allow both Termux and Termux:Boot to start by themselves. On OnePlus (OxygenOS), open the **Auto launch** settings (search "auto launch" in Settings) and turn on **startup launch** and **launch in background** for both apps. On other phones, set both apps' battery use to **Unrestricted** in Android Settings > Apps > (app) > Battery. Without this, OnePlus quietly blocks the boot script; that is what happened on our first reboot test.

## Part 2: phone, add the boot script

Run these in Termux on the phone (or over SSH from the Pi).

1. **Phone:** make the folder Termux:Boot reads from.

   ```bash
   mkdir -p ~/.termux/boot
   ```

   You should see no output.
2. **Phone:** create the script. Open the editor with `nano ~/.termux/boot/start-ai-server`, paste the contents of `scripts/phone/start-ai-server` from this repo, then save with Ctrl+O, Enter, and exit with Ctrl+X.
   (Or, from the Pi in this folder: `scp scripts/phone/start-ai-server NAME:.termux/boot/`.)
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

Run these in a terminal on the Pi, in `~/projects/private-ai-cluster`.

1. **Pi:** install autossh, a helper that restarts SSH when the connection drops.

   ```bash
   sudo apt install autossh
   ```

   You should see it download and install, ending with no error.
2. **Pi:** test the phone's name once by hand. This also makes sure the phone's fingerprint is stored, which the service needs because it cannot answer the "Are you sure?" question.

   ```bash
   ssh NAME echo ok
   ```

   You should see `ok`, with no password prompt. If it asks for a password, key login is not set up yet: stop here.
3. **Pi:** close any tunnel you opened by hand (Ctrl+C in that terminal), because the service needs that port.
4. **Pi:** install the tunnel script, the status command and the template service, then tell systemd about them. This is done once, however many phones you have.

   ```bash
   sudo install -m 755 scripts/pi/ai-tunnel scripts/pi/ai-status /usr/local/bin/
   sudo cp scripts/pi/ai-tunnel@.service /etc/systemd/system/
   sudo systemctl daemon-reload
   ```

   You should see no output.
5. **Pi:** turn on this phone's tunnel now, and at every boot.

   ```bash
   sudo systemctl enable --now ai-tunnel@NAME
   systemctl status ai-tunnel@NAME
   ```

   You should see `active (running)` in green, and a log line like `Tunnel for node1: Pi 127.0.0.1:11434 -> node1 localhost:11434`. Press `q` to leave the status view.
6. **Pi:** check every phone answers through its tunnel.

   ```bash
   ai-status
   ```

   You should see one line per phone with `active` and `UP`, for example `node1  11434  active  UP  0.21s  (1 models)`.

The Pi port for each phone comes from `~/.config/private-ai/phones.conf`. To change one, edit the number there, then run `sudo systemctl restart ai-tunnel@NAME`.

### Moving from the old single-phone service

If you installed the earlier `ai-tunnel.service` (no `@`), switch it off before step 5, so the two don't fight over port 11434. On the Pi:

```bash
sudo systemctl disable --now ai-tunnel
sudo rm /etc/systemd/system/ai-tunnel.service
sudo systemctl daemon-reload
```

You should see a `Removed ...` line and nothing else. Your first phone keeps port 11434, so the web chat and your `curl` commands work as before.

## Part 4: the real test, reboot

1. **Phone:** restart the phone. Unlock it once after it starts (Android does not run apps before the first unlock). Wait about two minutes.
2. **Pi:** run `ai-status` again. You should see the phone `UP`, without having started anything by hand.
3. **Pi:** restart the Pi with `sudo reboot`, wait for it to come back, and run `ai-status` again.

## Part 5: keep Termux running (phone)

Android closes background apps to save battery and memory, and OnePlus is
strict about it. When it closes Termux, `sshd` and Ollama stop with it, even
though the phone stays on the Wi-Fi. `ai-status` then says
`phone is on the Wi-Fi, but SSH is not running on it`. Unlocking the phone
does not bring them back. These settings make it rare, and the watchdog
brings the server back if it happens anyway.

1. **Phone:** Settings > Apps > Termux (and Termux:Boot) > Battery: **Unrestricted** (or "Don't optimize").
2. **Phone:** Settings > Battery > Advanced: turn off **Sleep standby optimization** and any "adaptive" or "deep" optimization your OxygenOS version has.
3. **Phone:** open the recent-apps screen, tap Termux's menu (or long-press its card) and choose **Lock**. A locked app is the last one OnePlus closes.
4. **Phone:** pull down the notifications. Termux's notification should say the wake lock is held. If not, run `termux-wake-lock` in Termux.
5. **Phone:** keep it on the charger. Android is gentler with apps while charging.
6. **Phone, watchdog:** install the **Termux:API** app from F-Droid, then in Termux:

   ```bash
   pkg install termux-api
   termux-job-scheduler --job-id 1 --period-ms 900000 --persisted true \
     --script ~/.termux/boot/start-ai-server
   termux-job-scheduler --pending
   ```

   This asks Android itself to run the start script every 15 minutes (the shortest period Android allows), even after Termux was closed, and to keep the schedule after a reboot. The script only starts what is not running, so running it often is safe. The last command should list job 1.

Big answers use a lot of memory, which also makes Android close apps. If it keeps happening during long chats, use `gemma3:1b` rather than `gemma3:4b`.

## If something goes wrong

- **Pi:** `ai-status` shows which phone is `DOWN`. See what its tunnel is doing: `journalctl -u ai-tunnel@NAME -n 30`. `is not in .../phones.conf` means the label is missing from the phone list; `Permission denied` means key login is not working; `Connection refused` means the phone is there but sshd is not running (Android closed Termux: see Part 5); `timed out` or `No route to host` means the phone is off, asleep or the IP changed. The tunnel retries every 30 seconds, so it reconnects within about half a minute of the phone coming back.
- **Phone:** read `~/ai-server-boot.log` and `~/ollama.log`.
- **Phone:** if the boot script never ran (no new `boot script started` line in `~/ai-server-boot.log` after a reboot), check the OnePlus **Auto launch** setting for Termux and Termux:Boot first, then open Termux:Boot once more and check its battery setting.

## How to undo

- **Pi, one phone:** `sudo systemctl disable --now ai-tunnel@NAME`, and delete its line from `~/.config/private-ai/phones.conf`.
- **Pi, everything:** do the above for each phone, then `sudo rm /etc/systemd/system/ai-tunnel@.service /usr/local/bin/ai-tunnel /usr/local/bin/ai-status` and `sudo systemctl daemon-reload`.
- **Phone:** `rm ~/.termux/boot/start-ai-server`. You can then uninstall Termux:Boot.
