# Switch the phone's SSH to keys only

**Goal:** the Pi logs in to the phone with an SSH key, and the phone stops accepting passwords.

**Why:** a password can be guessed by anything on your Wi-Fi that finds port 8022. A key is a long secret file that never leaves the Pi, so guessing is not practical. It also lets the tunnel start on its own later (the auto-start task), because nobody has to type a password.

**How a key works, in one line:** the Pi keeps a *private* key (never share it), the phone keeps the matching *public* key in `~/.ssh/authorized_keys`, and the phone lets in only whoever holds the private half.

**Learning notes:** the ideas behind this guide, and exercises, are in `docs/learning/ssh-keys-only.md`.

**Time:** about 15 minutes. **Undo:** step 7, done on the phone itself, so you can't get locked out for good.

Replace `USERNAME` and `PHONE_IP` below with your phone's values (Termux: `whoami`; Android Settings > Wi-Fi > your network).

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
cd ~/projects/private-ai-server
git pull
ls scripts/pi scripts/phone
```

**You should see:** `setup-ssh-key.sh` under `scripts/pi`, and `disable-password-login.sh` and `enable-password-login.sh` under `scripts/phone`.

## Step 3. Pi: make the key, send it to the phone, and test it

**Device:** Pi.

```bash
./scripts/pi/setup-ssh-key.sh USERNAME PHONE_IP
```

What happens, in order:

1. It makes a key at `~/.ssh/id_ed25519_phone` and asks for a **passphrase**. Press Enter twice for none. A passphrase is safer, but it would have to be typed every time, which blocks the tunnel from starting on its own later. The key file stays on the Pi only.
2. It runs `ssh-copy-id`, which asks for the **phone password one last time** and adds the public key to the phone. If it asks "Are you sure you want to continue connecting?", type `yes`. That question comes up only the first time the Pi meets the phone.
3. It adds a short name `phone` to `~/.ssh/config`, so from now on `ssh phone` is enough.
4. It tests a login with passwords forbidden, so only the key can pass.

**You should see, at the end:**

```
Key login works on aarch64
SUCCESS. You can now type 'ssh phone' with no password.
```

If you see `FAILED` instead, stop here and send me the output. Nothing on the phone has been locked down yet.

## Step 4. Pi: copy the phone scripts over, using the key

**Device:** Pi.

```bash
scp scripts/phone/*.sh phone:~/
```

`scp` copies files over SSH. Because of step 3 it uses the key and does not ask for a password.

**You should see:** two lines, one per file, each reaching 100%.

## Step 5. Phone: turn off password login

**Device:** phone, in the **Termux app itself**. Do it there, not over SSH: if anything goes wrong you are still at the phone's keyboard.

**Safety net first:** on the Pi, open a terminal and run `ssh phone`, then leave that window open. An open session keeps working while the server restarts, so you have a second way in.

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

```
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
ssh phone 'echo key login still works'
```

**You should see:** `key login still works`, with no password asked.

Password login should now be refused:

```bash
ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password phone
```

This forces SSH to try only a password.

**You should see:** `Permission denied (publickey).` and no password prompt. That means it worked.

Finally, the tunnel from `context.md` now works without a password too:

```bash
ssh -N -L 11434:localhost:11434 phone
```

`-N` means "just hold the tunnel, don't open a shell". Test it from a second Pi terminal with the usual `curl` command, then press Ctrl+C to close it.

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
| `Connection timed out` | Wrong IP, or the phone left the Wi-Fi. | Check the IP in Android Settings > Wi-Fi. If it changed, edit `HostName` under `Host phone` in `~/.ssh/config` on the Pi. |
| `FAILED` from step 3 | The key was not accepted. | On the phone run `cat ~/.ssh/authorized_keys`: it should show one line starting `ssh-ed25519` and ending `ironpi-to-phone`. Send me the output of `ssh -v phone true` from the Pi (it has no secrets in it). |
| `Could not restart the SSH server cleanly` from a phone script | An old copy of `sshd` is still running with the old settings. | In the Termux app (not over SSH): `pkill sshd; sshd`. |
| `UNPROTECTED PRIVATE KEY FILE` on the Pi | The key file's permissions are too open. | On the Pi: `chmod 600 ~/.ssh/id_ed25519_phone`. |

## Good to know

- **Never** copy `~/.ssh/id_ed25519_phone` (the file *without* `.pub`) anywhere, or paste it in chat. The `.pub` file is safe to share. This repo's `.gitignore` already blocks files named `id_*`.
- To let another device in later (say a laptop), add its **public** key as a new line in `~/.ssh/authorized_keys` on the phone. Do that while you still have a working key login.
- If you reset or reinstall Termux, the settings and keys go away and the phone is back to passwords. Run steps 3 to 6 again.
