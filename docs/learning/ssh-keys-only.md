# What you learned: SSH keys-only login

The task guide is `docs/ssh-keys-only.md`. This note explains the ideas behind it.

## 1. The concepts in plain words

**SSH** is a locked, encrypted pipe between two computers. Here the Pi is the *client* (the one that knocks) and the phone is the *server* (`sshd`, the one that answers, on port 8022).

**Two ways to prove who you are:**
- *Password:* something you type. Anyone on your Wi-Fi who finds port 8022 can keep guessing.
- *Key pair:* two files that belong together, made by `ssh-keygen`.
  - The **private key** (`~/.ssh/id_ed25519_phone` on the Pi) is like the only copy of a house key. It never leaves the Pi.
  - The **public key** (`id_ed25519_phone.pub`) is like a lock that only that key opens. It is safe to hand out, and the phone keeps a copy in `~/.ssh/authorized_keys`.
  - At login the phone sends the Pi a challenge. The Pi "signs" it with the private key, and the phone checks the signature with the public key. The private key itself is never sent, so there is nothing to steal on the wire and nothing to guess.

**Ed25519** is the type of key. It is modern, short and fast, which is why we chose it over the older RSA.

**Host key vs user key:** the first time you connect, SSH asks "Are you sure you want to continue connecting?". That is the *phone* proving who *it* is to the Pi (its host key), which stops another device pretending to be your phone. The Pi remembers it in `~/.ssh/known_hosts`.

**The server's settings file** (`sshd_config`) decides which ways in are allowed. Three lines matter here:
- `PubkeyAuthentication yes` lets keys in.
- `PasswordAuthentication no` shuts the password door.
- `KbdInteractiveAuthentication no` shuts a second, sneakier password-style door.

**Least privilege / attack surface:** every way in is something an attacker can try. Closing the doors you don't use is one of the most basic security habits.

## 2. How we built it here

| Idea | Where it is | What to notice |
|---|---|---|
| Make a key pair | `scripts/pi/setup-ssh-key.sh`, step 1 | `ssh-keygen -t ed25519 -f ... -C "ironpi-to-phone"`. The `-C` comment helps you recognise the key later. |
| Give the phone the public half | same script, step 3 | `ssh-copy-id` logs in with the password one last time and appends the `.pub` line to `authorized_keys`. |
| A short name instead of IP and port | same script, step 2 | A `Host node1` block in `~/.ssh/config` means `ssh node1` replaces `ssh -p 8022 USERNAME@PHONE_IP`. Other tools (`scp`, `autossh`) use it too. Each phone gets its own label, so several phones can live side by side. |
| Test before locking the door | same script, step 4 | `-o PasswordAuthentication=no -o BatchMode=yes` makes the test fail instead of falling back to a password. |
| Don't lock yourself out | `scripts/phone/disable-password-login.sh` | It stops if `authorized_keys` is empty, makes a backup, and runs `sshd -t` (a "check my settings" mode) before restarting. |
| "First value wins" | same script, step 3 | `sshd` keeps the *first* value it reads for each setting, so our lines go at the very top, above any `Include` of other files. |
| Restart without hanging up | same script, step 5 | It stops only the *listener* process (its number is in `sshd.pid`). Sessions already open are separate processes, so they stay connected. |
| An undo button | `scripts/phone/enable-password-login.sh` | It puts the backup back. Good changes come with a way back. |

**How we tested it:** a real OpenSSH server on another machine played the phone. We checked that key login works, that password login is refused even with the right password, that an open session survives, that the rollback works, and that the safety checks fire. That testing caught a real bug: the script could say "done" while an old server kept running with the old settings.

## 3. Try it yourself

Do these after the guide works. All are safe.

1. **See your public key (Pi):** `cat ~/.ssh/id_ed25519_phone.pub`. Then on the phone (Termux): `cat ~/.ssh/authorized_keys`. They should be the same line. That is the "lock" the phone holds.
2. **Watch the handshake (Pi):** `ssh -v phone true 2>&1 | grep -i -E "authentications that can continue|offering|accepted"`. You should see the phone offer only `publickey`, and your key being accepted.
3. **Check what the server really uses (phone, Termux):** `sshd -T | grep -i authentication`. This prints the settings *after* all files are combined, which is the true answer.
4. **Prove the door is shut (Pi):** `ssh -o PubkeyAuthentication=no node1` (use your phone's label). Explain to yourself why it says `Permission denied (publickey)` without even asking for a password.
5. **Fingerprints (Pi):** `ssh-keygen -lf ~/.ssh/id_ed25519_phone.pub`. A fingerprint is a short summary of a key, used to compare keys by eye.

## 4. Questions to check yourself

- Why is it safe to paste the `.pub` file anywhere, but never the file without `.pub`?
- If someone copied the phone's `authorized_keys`, could they log in? (No. It only holds locks, not keys.)
- Why do we run the lock-down script in the Termux app and not over SSH?
- What would happen if you turned off passwords *before* copying the key? (You would be locked out until you fixed it at the phone. That is why the script checks first.)
