# Run several phones as AI servers

**Goal:** the Pi talks to more than one phone. Each phone has a label you
choose (`node1`, `node2`, `node3`, ...), its own SSH tunnel and its own port
on the Pi. One command shows which phones are up, and the chat page has a
phone menu with green and red dots.

**Learning notes:** the ideas behind this guide are in
`docs/learn/07-many-phones.md`.

**Pick your labels first.** A label is a short name for one phone: letters,
digits and `-` only, and each one used once. It does not have to be the
phone's model, so two Nord 2s can be `node1` and `node2` (or `nord2-a` and
`nord2-b`). Stick a label on each physical phone too. Below, replace `NAME`
with the label of the phone you are working on.

**Is Ollama installed on the Pi too?** Then it already listens on port 11434
on the Pi, and it would answer instead of your phone, even when the phone is
switched off. Check on the Pi with `sudo ss -ltnp | grep 11434`: you should
see `ssh` there, or nothing before the tunnel starts. If you see `ollama`,
stop it from starting with the Pi:

```bash
sudo systemctl disable --now ollama
```

You should see a `Removed ...` line. (Later the Pi could join the cluster as
its own node on a different port. That is a separate step.) The tunnel and
`ai-status` now refuse to treat another program on the port as the phone.

---

## Part A. Move your first phone to the new setup

Do this once. Your first phone keeps port 11434, so the chat page and your
`curl` commands keep working.

### Step A1. Pi: get the latest scripts

**Device:** Pi.

```bash
cd ~/projects/private-ai-cluster
git pull
ls scripts/pi
```

**You should see:** `ai-status`, `ai-tunnel`, `ai-tunnel@.service`,
`phones.conf.example` and `setup-ssh-key.sh`.

### Step A2. Pi: register the phone under its label

**Device:** Pi. The phone must be on, with `sshd` running in Termux.

```bash
./scripts/pi/setup-ssh-key.sh NAME USERNAME PHONE_IP
```

This is the same script you used before, now with a label first. It keeps
your existing key, adds a `Host NAME` entry to `~/.ssh/config` (if it isn't
there yet), checks key login, saves the label on the phone in
`~/.node-name`, and adds the phone to `~/.config/private-ai/phones.conf`.
Because your key is already on the phone, it won't need the phone password.
If it asks "Are you sure you want to continue connecting?", type `yes`: the
Pi now remembers the phone by its label instead of its IP.

**You should see, at the end:**

```text
Key login works on NAME
SUCCESS. You can now type 'ssh NAME' with no password.
[5/5] Adding 'NAME' to /home/ironpi/.config/private-ai/phones.conf with Pi port 11434
```

Then check the list:

```bash
cat ~/.config/private-ai/phones.conf
```

**You should see:** one line, your label and `11434`.

### Step A3. Pi: swap the old tunnel service for the new one

**Device:** Pi. If you never installed `ai-tunnel.service`, skip the first
three commands.

```bash
sudo systemctl disable --now ai-tunnel
sudo rm /etc/systemd/system/ai-tunnel.service
sudo apt install -y autossh
sudo install -m 755 scripts/pi/ai-tunnel scripts/pi/ai-status /usr/local/bin/
sudo cp scripts/pi/ai-tunnel@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now ai-tunnel@NAME
```

The old service is stopped first, because only one program can hold port
11434. `autossh` is the helper that keeps each tunnel open and reconnects it
(if it is already installed, apt just says so). `install -m 755` copies the two scripts and makes them runnable.

**You should see:** a `Removed ...` line from the first command and a
`Created symlink ...` line from the last. No errors.

### Step A4. Pi: check it

```bash
ai-status
```

**You should see** something like:

```text
PHONE      PORT   STATUS  DETAILS
node1      11434  UP      0.21s, 1 models
```

If it says `DOWN`, the rest of the line says why. Send me the output.

---

## Part B. Add another phone

Repeat for each new phone.

1. **New phone:** install Termux and Ollama, and pull a model, the same way
   as the first phone (`context.md`). Start `sshd`, and set a password with
   `passwd`. Find its username (`whoami`) and IP (Android Settings > Wi-Fi).
   In your router, reserve that IP for the phone.
2. **Pi:** register it with a new label.

   ```bash
   ./scripts/pi/setup-ssh-key.sh node2 USERNAME PHONE_IP
   ```

   This time it asks for the new phone's password once. **You should see**
   `SUCCESS` and `Adding 'node2' ... with Pi port 11435`. If you
   accidentally reuse a label, it stops with `The name 'node1' is already
   used for ...` and changes nothing.
3. **New phone:** turn off password login and add the boot script: steps 4
   to 6 of `docs/guides/ssh-keys-only.md` and Parts 1 and 2 of
   `docs/guides/auto-start.md`, using the new label.
4. **Pi:** start its tunnel and check.

   ```bash
   sudo systemctl enable --now ai-tunnel@node2
   ai-status
   ```

   **You should see** both phones `UP`, node1 on 11434 and node2 on 11435.
5. **Browser:** reload the chat page. The phone menu now lists both, each
   with a green dot.

---

## Which phone is down?

- **Pi:** `ai-status`. Each line says `UP`, or `DOWN` with the reason:
  - `autossh is not installed`: run `sudo apt install -y autossh`. The
    tunnels start by themselves within 10 seconds.
  - `tunnel service is inactive`: start it with
    `sudo systemctl start ai-tunnel@NAME`.
  - `phone unreachable`: the phone is off, asleep, or off the Wi-Fi.
  - `phone reachable, but Ollama is not answering`: start `ollama serve`
    on that phone.
  - `WRONG port 11434 on the Pi is used by 'ollama'`: a program on the Pi
    itself holds that phone's port, usually an Ollama installed on the Pi.
    See "Is Ollama installed on the Pi too?" at the top.
  - `WRONG ... says it is 'node3'`: two phones have swapped IPs. Check each
    phone's IP in Android Settings > Wi-Fi and fix the router reservations.
- **Chat page:** a red dot next to a phone. The dots refresh every 30
  seconds.
- **Details:** `journalctl -u ai-tunnel@NAME -n 30` shows what that tunnel
  has been doing.

## How to undo

- **Remove one phone:** `sudo systemctl disable --now ai-tunnel@NAME`, then
  delete its line from `~/.config/private-ai/phones.conf` and its `Host`
  block from `~/.ssh/config`.
- **Go back to the old single-phone service:** see "How to undo" in
  `docs/guides/auto-start.md`, then `git checkout` the earlier version of the repo
  and follow its `docs/guides/auto-start.md` Part 3.
