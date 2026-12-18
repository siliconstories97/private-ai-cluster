# Guru: the web chat page (on the Pi)

A small chat page that the Pi serves on your home Wi-Fi. You open it in a
browser (on your phone, laptop or the Pi itself), log in with your own name
and password, and chat with the model on one of your phones. Answers appear word by word as
they are made. With several phones, a menu at the top picks the phone, with a
green dot for phones that answer and a red dot for phones that are down.

```text
browser ──(home Wi-Fi, port 8080, password)──▶ Pi: webchat/server.py
                                                │
                                 ┌──────────────┼──────────────┐
                                 ▼ :11434       ▼ :11435       ▼ :11436
                          tunnel to node1  tunnel to node2  tunnel to node3
                                 ▼              ▼              ▼
                           node1: Ollama   node2: Ollama   node3: Ollama
```

The list of phones and their Pi ports is `~/.config/private-ai/phones.conf`
(made by `scripts/pi/setup-ssh-key.sh`). The browser only ever sends a phone's
label, and the server looks up its port in that list, so nobody can make the
server connect anywhere else.

Why it is built this way:

- **Ollama stays hidden.** Only the Pi talks to Ollama, through the SSH tunnel
  you already use. We still never set `OLLAMA_HOST=0.0.0.0`.
- **Nothing to install.** It uses only Python, which the Pi already has.
- **One login per person.** Each person logs in with their own name and sees
  only their own chats and Memory. Nobody can sign up: you add people on the
  Pi with `users.py` (see [People and logins](#people-and-logins)).
- **Passwords are never stored.** Only a salted hash of each one is kept, in
  `~/.config/private-ai-chat/users.json`, outside this repo.
- **Chats stay in your browser tab.** The server does not save or log them.
  "New chat" or closing the tab forgets the conversation.

## Files

| File | What it does |
|---|---|
| `server.py` | The web server. Checks who is logging in and passes chats to Ollama. |
| `store.py` | Saves each person's chats and Memory list as files on the Pi. |
| `users.py` | Adds and removes people, and sets their passwords. |
| `static/` | The login and chat pages: `chat.html`, `app.js` (chat logic), `markdown.js` (formats answers), `style.css` (look, light and dark), `theme.js` (remembers your theme), `icon.svg` and `apple-touch-icon.png` (the house logo for the browser tab and the iPad home screen), `fonts/` (the Source Serif 4 font for headings and answers, kept on the Pi so it works offline, with its licence `OFL.txt`). |

## First-time setup

Do these one at a time, and check you see what is described.

**1. Pi: get the new files.**

```bash
cd ~/projects/private-ai-cluster
git pull
ls webchat
```

You should see `README.md  server.py  static  store.py  users.py`.

**2. Pi: add yourself.**

```bash
python3 webchat/users.py add YOURNAME
```

Pick a short login name (letters, digits, `-` or `_`). It asks for a
password twice; typing is hidden. Use at least 5 characters (longer is
safer), different from your phone or SSH password. You should see `Added 'yourname'. ...`.

**3. Make sure the tunnels are open.** Phone(s): `sshd` and `ollama serve`
running in Termux. Pi: if you installed the tunnel service from
`docs/guides/auto-start.md`, run `ai-status` and check each phone says `UP`.
Otherwise open one by hand in terminal 1 and leave that window open:

```bash
ssh -N -L 11434:localhost:11434 NAME
```

**4. Pi, terminal 2: start the chat page.**

```bash
cd ~/projects/private-ai-cluster
python3 webchat/server.py
```

You should see `Chat page running on port 8080.` and one line per phone, such
as `Phone node1: Ollama at http://127.0.0.1:11434`.
Leave it running. Each visit prints one short line here.

If the page was already running before you pulled new files, stop it with
`Ctrl+C` and start it again, then reload the page in the browser.

**5. Find the Pi's address.** Pi, terminal 3:

```bash
hostname -I
```

The first number, for example `192.168.1.50`, is the Pi's Wi-Fi address.

**6. Open the page.** On any device on the same Wi-Fi, open
`http://192.168.1.50:8080` (use your number). On the Pi itself,
`http://localhost:8080` also works. Log in with your name and password, and
ask something short.
Once HTTPS is on ([guide](../docs/guides/https-at-home.md)), use `https://`
instead.

While the phone works you see a **Thinking** animation with a timer, then
the whole answer appears at once, formatted (lists, bold, code blocks with a
Copy button). Markdown and HTML code boxes also have a **Preview**
button; HTML previews run in a locked box with scripts turned off. In **Settings** (the gear) you can switch to **Word by word**,
which shows each word as it is written, and pick a light or dark theme.
You can keep typing while Guru answers. Sending then **interrupts**: Guru
stops, keeps what it wrote, and answers your new message with both in mind.
In Settings you can choose **Wait in line** instead, so your message is sent
when the current answer is finished. With an empty box the button is Stop.
These choices are saved in that browser only.

**Saved chats and Memory.** Every chat is saved on the Pi, so after a
refresh or on another device you find it in the chat list (the ☰ button on
a phone or iPad, always visible on a wide screen). You can rename or delete
chats there. In Settings > Memory you can list things Guru should always
know; "Remember" under one of your messages adds it there. Each person has
their own chats and Memory, in `~/.local/share/private-ai-chat/users/NAME/`,
outside the repo, readable only by your Pi user. Settings shows who is logged
in, above **Log out**. To back everything up, copy that folder.

## People and logins

Each person who uses Guru has their own login name and password. Either you
add them on the Pi, or, while you have registering turned on, they create
their own account on the login page. All of these run on the **Pi**, in
`~/projects/private-ai-cluster`, and need no restart of Guru:

| Command | What it does |
|---|---|
| `python3 webchat/users.py list` | Shows everyone who can log in. |
| `python3 webchat/users.py add NAME` | Adds a person; asks for their password. |
| `python3 webchat/users.py add NAME --same-password-as OTHER` | Adds a person with the same password as OTHER, without typing it. |
| `python3 webchat/users.py password NAME` | Changes a password. That person's open browsers are logged out. |
| `python3 webchat/users.py remove NAME` | Stops NAME logging in and logs them out. Their chats stay on the Pi. |
| `python3 webchat/users.py question NAME` | Sets NAME's security question and answer, for "Forgot password?". |
| `python3 webchat/users.py signup on` | Shows **Create an account** on the login page (up to 20 people). |
| `python3 webchat/users.py signup off` | Hides it again. People who already registered keep their logins. |

Names are not case-sensitive: `SiliMan` and `siliman` are the same login.
Settings (the gear) shows who is logged in at the top, with **Log out**.

**Create an account.** With `signup on`, anyone who can open the page (your
home Wi-Fi, or your tailnet) can register: they pick a name, a password (at
least 5 characters), and a security question with its answer. Turn it off
when your testers are in. The Pi's log shows `New person registered: NAME`.

**Forgot password?** On the login page, a person types their name, sees
their security question, and with the right answer (capitals and spaces
don't matter) picks a new password. That logs them out everywhere else.
Wrong answers count like wrong passwords: 5 lock that device out for a
minute. Someone without a question (for example people you added with
`users.py add`) can't reset on the page; set one with `users.py question
NAME`, or change their password yourself with `users.py password NAME`.

**How safe is a security question?** Less safe than a password. A friend may
know or guess "name of my first teacher". Pick a question whose answer isn't
easy to find, and remember the owner can always reset a password on the Pi.

**Sharing one password.** `--same-password-as` is handy to start, but then the
password alone doesn't prove *who* someone is: anyone who knows it can type
another person's name and see their chats. Give each person their own
password (`users.py password NAME`) before you rely on chats being private.

**Coming from the single-password version.** Before per-person logins there
was one password and one shared set of chats (in `users/default/`). Guru
won't start until you run this once, which makes the old password yours and
moves the old chats and Memory into your own folder:

```bash
python3 webchat/users.py migrate YOURNAME
```

You should see `'yourname' now logs in with the old password. The old chats and
Memory now belong to 'yourname' ...`. Then restart Guru. Every browser has to
log in once more, now with a name.

To stop the page, press `Ctrl+C` in terminal 2.

## Start the page automatically

Started by hand, the page stops when you close the terminal or reboot the
Pi. A systemd *user* service (`scripts/pi/webchat.service`) starts it at
every boot and restarts it if it crashes, the same idea as `ai-tunnel@NAME`
for the tunnels. It runs as your own user, so it needs no `sudo`. It starts
at boot without anyone logging in because *linger* is on for `ironpi`
(check with `loginctl show-user ironpi -p Linger`, which should say
`Linger=yes`). It assumes the repo is at `~/projects/private-ai-cluster` and
that you already set a password.

1. **Pi:** stop the page if it is running by hand (`Ctrl+C` in its terminal).
2. **Pi:** copy the service file into your user's systemd folder.

   ```bash
   mkdir -p ~/.config/systemd/user
   cp scripts/pi/webchat.service ~/.config/systemd/user/
   systemctl --user daemon-reload
   ```

   You should see no output.
3. **Pi:** turn it on now and at every boot, then check it.

   ```bash
   systemctl --user enable --now webchat
   systemctl --user status webchat
   ```

   You should see `active (running)` in green. Press `q` to leave.
4. **iPad or phone:** open `http://PI_IP:8080` again (`https://` once HTTPS is
   on). The login page should appear.

Its newest messages show with `systemctl --user status webchat --no-pager -n 30`
(on our Pi, `journalctl --user` finds no saved log for user services). After a
`git pull` that changes the page, run `systemctl --user restart webchat`.
To undo: `systemctl --user disable --now webchat`, then
`rm ~/.config/systemd/user/webchat.service`.

## Settings (optional)

Set these in front of the command, for example
`CHAT_PORT=8081 python3 webchat/server.py`.

| Setting | Default | Use it when |
|---|---|---|
| `CHAT_PORT` | `8080` | Port 8080 is already used on the Pi. |
| `PHONES_CONF` | `~/.config/private-ai/phones.conf` | Your phone list is somewhere else. Without the file, one phone on port 11434 is used. |
| `OLLAMA_URL` | (not set) | You want to skip the phone list and use one address, for example `OLLAMA_URL=http://127.0.0.1:11435`. |
| `CHAT_MODEL` | `gemma3:1b` | You want another model selected first. The menu lists every model the chosen phone has. |
| `CHAT_HOST` | `0.0.0.0` | Set `127.0.0.1` to allow only the Pi itself. |
| `CHAT_CERT`, `CHAT_KEY` | (not set) | Serve `https://`. Both made by `scripts/pi/make-chat-cert.sh`; see [https-at-home.md](../docs/guides/https-at-home.md). |
| `CHAT_CA` | (not set) | Offer the home CA's public certificate at `/ca.crt`, so a new device can trust it. |

## If something goes wrong

- **"Cannot reach Ollama on node2. Is its SSH tunnel open?"** or a red dot.
  That phone's tunnel is closed, or `ollama serve` stopped on it. Run
  `ai-status` on the Pi to see which, start it again and reload. The dots
  refresh every 30 seconds.
- **The server stops with a message about `phones.conf`.** A line there is not
  `NAME PORT`, or a name or port is used twice. Fix that line and start again.
- **The page does not open from another device.** Check you used the Pi's
  address from `hostname -I` and `:8080`. If the Pi has a firewall (`ufw`),
  allow the port from your home network only, for example
  `sudo ufw allow from 192.168.1.0/24 to any port 8080 proto tcp`.
- **"Wrong name or password."** Check the name with `python3 webchat/users.py
  list`. The page says the same for both on purpose, so a stranger can't find
  out which names exist.
- **"Too many tries. Wait a minute."** 5 wrong passwords lock logins from that
  device for 60 seconds.
- **Forgot a password.** Run `python3 webchat/users.py password NAME`. This
  also logs that person out of every browser.
- **The server stops with "users.py migrate" or "users.py add".** Nobody can
  log in yet. See [People and logins](#people-and-logins).

## Limits to know

- Until you follow [https-at-home.md](../docs/guides/https-at-home.md), the
  page uses plain `http`, which anyone on the Wi-Fi can read (the server warns
  at start-up). Never open port 8080 on your router to the internet.
- **Away from home**, reach it over Tailscale: [tailscale.md](../docs/guides/tailscale.md).
  The page stays off the public internet and only your own devices can reach it.
- Starting the page automatically when the Pi boots belongs with the
  "Auto-start server and tunnel" task.
