# 3. SSH and key pairs

## The idea in plain words

**SSH** ("Secure Shell") lets you type commands on another computer, over the
network, with everything encrypted so nobody on the Wi-Fi can read it.

- The computer you connect **to** runs an **SSH server** (`sshd`). On the
  phone it listens on port 8022.
- The computer you connect **from** runs an **SSH client** (`ssh`). That is
  the Pi.

To let you in, the server needs proof of who you are. There are two ways:

**1. A password.** Easy, but anyone on the Wi-Fi who finds port 8022 can try
to guess it, over and over.

**2. A key pair.** Two files that belong together, made at the same time:

```text
   Pi (keeps it secret)                 Phone (knows the lock)
  +------------------------+          +----------------------------+
  | private key            |          | ~/.ssh/authorized_keys     |
  | ~/.ssh/id_ed25519_phone|          |   contains the PUBLIC key  |
  +------------------------+          +----------------------------+
             |   "prove it"  <---------------  phone sends a challenge
             |   signed answer ------------->  phone checks it with the
                                               public key: match, come in
```

- The **public key** (`.pub` file) is like a padlock. You can give copies to
  anyone. The phone keeps it in `authorized_keys`.
- The **private key** is the only key that opens that padlock. It never leaves
  the Pi, and is never sent over the network. The Pi only uses it to *sign*
  a challenge, which proves it has the key without showing it.

So the answer to chapter 1's question: port 8022 is safe to open because SSH
demands proof. Port 11434 (Ollama) demands nothing.

**The fingerprint question.** The first time you connect, SSH asks
"Are you sure you want to continue connecting?". It is showing you the
*phone's* own key, so later it can warn you if a different device pretends to
be your phone. After you say `yes`, it is saved in `~/.ssh/known_hosts`.
That is the *host key* (the phone proving who it is). Your key pair is the
*user key* (you proving who you are). SSH checks both directions.

**The server's settings file** (`sshd_config` on the phone) decides which
ways in are allowed. Three lines matter here:

- `PubkeyAuthentication yes` lets keys in.
- `PasswordAuthentication no` shuts the password door.
- `KbdInteractiveAuthentication no` shuts a second, sneakier password-style
  door.

**Attack surface.** Every way in is something an attacker can try. Closing
the doors you don't use is one of the most basic security habits. Security
people call this *least privilege*.

**Short names: SSH `Host` entries vs shell aliases.** Typing
`ssh -p 8022 u0_a123@192.168.0.118` every time is tiring. There are two ways
to shorten it, and they work at different levels:

- A **`Host` entry** in `~/.ssh/config` teaches *SSH itself* a name. Every
  tool that uses SSH (`ssh`, `scp`, `autossh`, the tunnel service) then
  understands `node1`.
- A **shell alias** in `~/.bashrc`, such as `alias termux='ssh node1'`,
  teaches only *your terminal* a shortcut word. `~/.bashrc` runs each time
  you open a terminal, so the alias is always ready, but other programs never
  see it.

So the `Host` entry does the real work, and an alias is an optional extra on
top. One `Host` line can hold several names: `Host node1 nord2` makes both
`ssh node1` and `ssh nord2` work.

## How this project uses it

The step-by-step guide is
[docs/guides/ssh-keys-only.md](../guides/ssh-keys-only.md). In
short:

1. **Pi:** make a key pair of type `ed25519` (modern, small and strong):
   `ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_phone`.
2. **Pi:** copy the public half to the phone with `ssh-copy-id`. This is the
   last time a password is typed.
3. **Pi:** add a short name (a label you pick, such as `node1`) in
   `~/.ssh/config`, so `ssh node1` replaces `ssh -p 8022 USERNAME@PHONE_IP`.
   Your IP and username stay out of the repo. Each phone gets its own label,
   and one Pi key opens all of them.
4. **Phone:** set `PasswordAuthentication no` in the SSH server's settings,
   so only keys work.

The `Host node1` entry the setup script writes looks like this (with your
real values):

```text
Host node1
    HostName 192.168.0.118
    Port 8022
    User u0_a123
    IdentityFile ~/.ssh/id_ed25519_phone
    HostKeyAlias node1
```

`HostKeyAlias node1` makes SSH remember the phone's host key under the label
instead of the IP. If the router gives the phone a new IP, you edit
`HostName` and SSH still recognises the phone.

Details worth noticing in `scripts/phone/disable-password-login.sh`:

- It refuses to run if `~/.ssh/authorized_keys` is empty, because that would
  lock you out.
- `sshd` keeps the **first** value it reads for each setting, so the script
  puts its lines at the very top of `sshd_config`.
- It restarts only the *listener* process, so sessions already open stay
  connected. That is why the "safety net" window keeps working.
- `scripts/phone/enable-password-login.sh` puts the backup back. Good changes
  come with a way back.

Safety habits used along the way: keep a second session open before changing
login settings, test the settings with `sshd -t`, and keep a backup plus an
"undo" script.

## Try it yourself

**Goal:** make a practice key pair and look inside, without touching your
real key.

1. **Pi:** make a throwaway key in a temporary folder. Press Enter for an
   empty passphrase.

   ```bash
   mkdir -p ~/ssh-practice
   ssh-keygen -t ed25519 -f ~/ssh-practice/demo -C "practice key"
   ls -l ~/ssh-practice
   ```

   **You should see** two files: `demo` (private) and `demo.pub` (public).
   Notice the permissions: `-rw-------` on the private one means only you can
   read it.

2. **Pi:** look at the public key. It is one line, safe to show.

   ```bash
   cat ~/ssh-practice/demo.pub
   ```

   **You should see** a line starting `ssh-ed25519`, then a long code, then
   `practice key`.

3. **Pi:** print the fingerprints, the short "ID card" of each key.

   ```bash
   ssh-keygen -lf ~/ssh-practice/demo.pub
   ssh-keygen -lf ~/.ssh/id_ed25519_phone.pub
   ```

   **You should see** a different `SHA256:...` code for each. That is how you
   tell keys apart.

4. **Pi:** see the phone's key that your Pi remembers.

   ```bash
   ssh-keygen -F node1
   ```

   Use your phone's label. Because of `HostKeyAlias`, the phone's key is
   stored under its label, not its IP. **You should see** a line like
   `# Host node1 found: line 3`. If the phone ever changes this key, SSH will
   refuse to connect and warn you loudly.

5. **Pi:** clean up the practice key.

   ```bash
   rm -r ~/ssh-practice
   ```

6. **Pi, then phone:** compare the "lock" on both sides.

   ```bash
   cat ~/.ssh/id_ed25519_phone.pub
   ssh node1 cat .ssh/authorized_keys
   ```

   **You should see** the same `ssh-ed25519 ... ironpi-to-phone` line twice.

7. **Pi:** watch the handshake.

   ```bash
   ssh -v node1 true 2>&1 | grep -iE "can continue|offering|accepts key|authenticated to"
   ```

   **You should see** the phone offer only `publickey`, then your key being
   offered, `Server accepts key`, and `Authenticated to`.

8. **Phone:** ask the server what it really uses, after all its settings
   files are combined.

   ```bash
   sshd -T | grep -i authentication
   ```

   **You should see** `passwordauthentication no` and
   `pubkeyauthentication yes`, among others.

9. **Pi:** print the settings SSH will use for a label.

   ```bash
   ssh -G node1 | grep -E '^(hostname|port|user|identityfile|hostkeyalias) '
   ```

   **You should see** your phone's IP, port 8022, your Termux username, the
   key file and the label.

Never `cat` or paste the private key (the file *without* `.pub`), not even
in chat.

## Check yourself

- Why is it safe to paste the `.pub` file anywhere, but never the file
  without `.pub`?
- If someone copied the phone's `authorized_keys`, could they log in? (No. It
  holds only locks, not keys.)
- What would happen if you turned off passwords *before* copying the key?
- Why does `alias termux='ssh node1'` not help the tunnel service, while a
  `Host node1` entry does?
