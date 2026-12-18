# Switch the phone's SSH to keys only

**Goal:** the Pi logs in to the phone with an SSH key, and the phone stops accepting passwords.

**Why:** a password can be guessed by anything on your Wi-Fi that finds port 8022. A key is a long secret file that never leaves the Pi, so guessing is not practical. It also lets the tunnel start on its own later (the auto-start task), because nobody has to type a password.

**How a key works, in one line:** the Pi keeps a *private* key (never share it), the phone keeps the matching *public* key in `~/.ssh/authorized_keys`, and the phone lets in only whoever holds the private half.

**Learning notes:** the ideas behind this guide, and exercises, are in [docs/learn/03-ssh-and-keys.md](../learn/03-ssh-and-keys.md).

**Time:** about 15 minutes. **Undo:** step 7, done on the phone itself, so you can't get locked out for good.

Replace `USERNAME` and `PHONE_IP` below with your phone's values (Termux: `whoami`; Android Settings > Wi-Fi > your network). Replace `NAME` with a label you pick for this phone, such as `node1`. The label does not have to be the phone's model, so two phones of the same model can be `node1` and `node2`. Do this guide once per phone, each with its own label.

---

## Step 1. Phone: make sure the SSH server is running

**Device:** phone, in the Termux app.

```bash
termux-wake-lock
sshd
```

- `termux-wake-lock` stops Android putting Termux to sleep.
- `sshd` starts the SSH server. If it is already running you may see an "Address already in use" message. That is fine.

**You should see:** nothing, or that harmless message.

## Step 2. Pi: get the latest scripts

**Device:** Pi, in a terminal.

```bash
cd ~/projects/private-ai-cluster
git pull
ls scripts/pi scripts/phone
```

**You should see:** `setup-ssh-key.sh` under `scripts/pi`, and `disable-password-login.sh` and `enable-password-login.sh` under `scripts/phone`.

## Step 3. Pi: make the key, send it to the phone, and test it

**Device:** Pi.

```bash
./scripts/pi/setup-ssh-key.sh NAME USERNAME PHONE_IP
```

What happens, in order:

1. It makes a key at `~/.ssh/id_ed25519_phone` (only the first time; every phone uses the same Pi key) and asks for a **passphrase**. Press Enter twice for none. A passphrase is safer, but it would have to be typed every time, which blocks the tunnel from starting on its own later. The key file stays on the Pi only.
2. It adds your label as a short name in `~/.ssh/config`, so from now on `ssh NAME` is enough. It refuses a label that is already used for a different IP. The entry includes `HostKeyAlias NAME`, so the Pi remembers the phone's identity under its label instead of its IP: a new IP from the router causes no false alarm.
3. It runs `ssh-copy-id`, which asks for the **phone password one last time** and adds the public key to the phone. If it asks "Are you sure you want to continue connecting?", type `yes`. That question comes up only the first time the Pi meets this phone.
4. It tests a login with passwords forbidden, so only the key can pass, and saves the label on the phone in `~/.node-name`. `ai-status` reads it later to prove which phone answered.
5. It adds the phone to the phone list `~/.config/private-ai/phones.conf` with its own Pi port (11434 for the first phone, 11435 for the next, and so on). The tunnel service and the web chat read this list.

**You should see, at the end:**

```text
Key login works on NAME
SUCCESS. You can now type 'ssh NAME' with no password.
[5/5] Adding 'NAME' to /home/ironpi/.config/private-ai/phones.conf with Pi port 11434
```

If you see `FAILED` instead, stop here and send me the output. Nothing on the phone has been locked down yet.

## Step 4. Pi: copy the phone scripts over, using the key

**Device:** Pi.

```bash
scp scripts/phone/*.sh NAME:~/
```

`scp` copies files over SSH. Because of step 3 it uses the key and does not ask for a password.

**You should see:** two lines, one per file, each reaching 100%.

## Step 5. Phone: turn off password login

**Device:** phone, in the **Termux app itself**. Do it there, not over SSH: if anything goes wrong you are still at the phone's keyboard.

**Safety net first:** on the Pi, open a terminal and run `ssh NAME`, then leave that window open. An open session keeps working while the server restarts, so you have a second way in.

Now in Termux on the phone:

```bash
chmod +x ~/disable-password-login.sh ~/enable-password-login.sh
~/disable-password-login.sh
```

What the script does:

1. Refuses to go on if `~/.ssh/authorized_keys` is empty (that would lock you out).
2. Saves the original settings as `$PREFIX/etc/ssh/sshd_config.before-keys-only`.
3. Sets `PasswordAuthentication no`, `KbdInteractiveAuthentication no` and `PubkeyAuthentication yes` at the top of the settings file.
4. Runs `sshd -t` to check for mistakes, and puts the backup back if there are any.
5. Restarts only the SSH listener, so open sessions are not dropped.

**You should see, at the end:**

```text
passwordauthentication no
pubkeyauthentication yes
kbdinteractiveauthentication no
[5/5] SSH server restarted. Password login is OFF, key login is ON.
```

(The three settings lines can come in a different order.)

## Step 6. Pi: check both ways

**Device:** Pi, in a **new** terminal (keep the safety-net window open).

Key login should still work:

```bash
ssh NAME 'echo key login still works'
```

**You should see:** `key login still works`, with no password asked.

Password login should now be refused:

```bash
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password NAME
```

This forces SSH to try only a password.

**You should see:** `Permission denied (publickey).` and no password prompt. That means it worked.

Finally, the tunnel from `context.md` now works without a password too:

```bash
ssh -N -L 11434:localhost:11434 NAME
```

`-N` means "just hold the tunnel, don't open a shell". For your second and later phones, use that phone's Pi port from step 3 as the first number (for example `-L 11435:localhost:11434`), because the first phone's tunnel already uses 11434. Test it from a second Pi terminal with the usual `curl` command, then press Ctrl+C to close it.

You can now close the safety-net window. Tell me your results and I will mark the task Done in the tracker.

## Step 7. Rollback: turn passwords back on

Use this if anything misbehaves. **Device:** phone, in the Termux app.

```bash
~/enable-password-login.sh
```

It puts the original settings file back and restarts the listener.

**You should see:** `[3/3] SSH server restarted. Password login is ON again.`

Then the old command `ssh -p 8022 USERNAME@PHONE_IP` from the Pi asks for the password again. Your key also keeps working.

---

## If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `Connection refused` | The SSH server on the phone is not running (Termux was closed or restarted). | Run `sshd` in Termux on the phone. |
| `Connection timed out` | Wrong IP, or the phone left the Wi-Fi. | Check the IP in Android Settings > Wi-Fi. If it changed, edit `HostName` under `Host NAME` in `~/.ssh/config` on the Pi. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | The phone at that address is not the one the Pi remembers under this label. Either you reset or replaced this phone, or two phones swapped IPs. | Check the IP in Android Settings > Wi-Fi on each phone first. Only if you really reset this phone, make the Pi forget the old identity with `ssh-keygen -R NAME`, then connect again and answer `yes`. |
| `FAILED` from step 3 | The key was not accepted. | On the phone run `cat ~/.ssh/authorized_keys`: it should show one line starting `ssh-ed25519` and ending `ironpi-to-phone`. Send me the output of `ssh -v NAME true` from the Pi (it has no secrets in it). |
| `Could not restart the SSH server cleanly` from a phone script | An old copy of `sshd` is still running with the old settings. | In the Termux app (not over SSH): `pkill sshd; sshd`. |
| `UNPROTECTED PRIVATE KEY FILE` on the Pi | The key file's permissions are too open. | On the Pi: `chmod 600 ~/.ssh/id_ed25519_phone`. |

## Good to know

- **Never** copy `~/.ssh/id_ed25519_phone` (the file *without* `.pub`) anywhere, or paste it in chat. The `.pub` file is safe to share. This repo's `.gitignore` already blocks files named `id_*`.
- To let another device in later (say a laptop), add its **public** key as a new line in `~/.ssh/authorized_keys` on the phone. Do that while you still have a working key login.
- If you reset or reinstall Termux, the settings and keys go away and the phone is back to passwords. Run steps 3 to 6 again.
