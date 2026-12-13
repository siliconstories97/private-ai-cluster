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

## How this project uses it

The step-by-step guide is [docs/ssh-keys-only.md](../ssh-keys-only.md). In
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
   ssh-keygen -F "[PHONE_IP]:8022"
   ```

   Replace `PHONE_IP` with the phone's IP. **You should see** a line saying
   it was found. If the phone ever changes this key, SSH will refuse to
   connect and warn you loudly.

5. **Pi:** clean up the practice key.

   ```bash
   rm -r ~/ssh-practice
   ```

Never `cat` or paste the private key (the file *without* `.pub`), not even
in chat.
