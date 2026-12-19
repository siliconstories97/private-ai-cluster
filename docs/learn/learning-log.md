# Learning log

One short "what you learned" note per piece of work in this project. Newest
first. Each note says the concept, how we built it, and one thing to try.

## 19 Dec 2026: a privacy check before going public

- **Concept:** a public repo shows *everything git ever stored*, not just
  today's files: every old version of every file, and the name and email
  on every commit. Deleting a line today hides it from the files but not
  from history. Rewriting history is possible but messy, and GitHub keeps
  old commits reachable through each pull request (`refs/pull/N`), so the
  cheapest fix is to keep personal details out from the start.
- **How we built it:** a read-only audit of all 91 commits, all 362 file
  versions, the 39 pull request texts and all 18 versions of the tracker
  (including its hidden sheet and file properties), with `gitleaks` and our
  own searches. No secrets. Findings: your Gmail address on the first
  commit (you chose to keep it), old Wi-Fi addresses in history (harmless
  outside your home), and one real-looking Tailscale address in
  `make-chat-cert.sh`, now the made-up `100.101.102.103`. The safety check
  now also flags Tailscale addresses (`100.64.x.x` to `100.127.x.x`), so a
  real one can't slip in again.
- **Try it yourself:** on the Pi, in the project folder, run
  `git log --all --format='%an <%ae>' | sort | uniq -c` to see every name
  and email that would go public. Then run
  `git log --all --oneline -S'192.168.0.'` to find the commits that added
  or removed a value, even if it is gone from today's files.

## 19 Dec 2026: a more professional look for Guru ("Warm & friendly")

- **Concept:** a page looks professional through *hierarchy* (the important
  thing is biggest), *consistency* (one accent colour, one button style),
  *grouping* (related settings in one card) and readable *contrast* (at
  least 4.5:1). *Design tokens* (CSS variables such as `--accent`) name each
  colour once, so a whole new look is mostly a change of values. A *web
  font* lets the page bring its own typeface. See chapter
  [12](12-design.md).
- **How we built it:** first a design review: screenshots of today's
  screens on a phone and an iPad against a fake phone, and mockups of three
  looks. You picked "Warm & friendly". `style.css` got new warm tokens for
  light and dark, flat clay buttons and a serif font (Source Serif 4,
  stored in `webchat/static/fonts/` and served by `server.py`, so it works
  offline). The login fields got visible labels, the welcome greets you by
  name in the middle of the screen, each answer starts with
  "Guru · model on phone", and Settings is grouped into Account, Answers,
  Appearance and Memory (full screen on a phone). A new check,
  `scripts/checks/check_fonts.py`, and new tests guard the fonts, the
  labels and the groups.
- **Try it yourself:** chapter [12](12-design.md), exercise 1: change
  `--accent` in the browser's developer tools and watch every accent
  change at once.

## 19 Dec 2026: Create an account and Forgot password

- **Concept:** *self-registration* lets people make their own login instead
  of the owner adding each one, so it comes with a switch and a limit (20
  people) to stop strangers filling the disk. For *account recovery* without
  internet (no email or SMS), we picked a *security question*: the answer is
  stored only as a hash, like a password, and wrong answers are slowed down
  like wrong passwords. Its weakness is that answers are easier to guess
  than passwords, so the owner reset on the Pi stays as the backup.
- **How we built it:** `users.py signup on|off` and `users.py question NAME`;
  `register()` and `reset_password()` in `users.py`; new routes
  `/api/register`, `/api/forgot/question` and `/api/forgot` in `server.py`;
  three panels on the login page (`login.js`), each password box with a
  **Show** button that only switches it between dots and plain text in the
  browser. Settings now shows who is logged in at the top, with **Log
  out**. The shortest allowed password is now 5 characters (it was 10),
  to make testing easier; the 5-tries-a-minute limit still slows guessing.
  Tests cover registering (off, on,
  taken names, the limit), wrong and right answers, and the old cookie
  stopping after a reset.
- **Try it yourself:** run `python3 webchat/users.py signup on` on the Pi,
  open the login page in a private window and create an account called
  `testme` with a question. Log out, press **Forgot password?**, type a
  wrong answer six times and read what the page says. Then wait a minute,
  answer right and set a new password. Finish with
  `python3 webchat/users.py remove testme` and `signup off`.

## 19 Dec 2026: a house logo for Guru

- **Concept:** an *icon* is a tiny drawing, and on the web it is often an
  SVG: a few lines of text that say "draw a line from here to there". Because
  it is made of lines, not pixels, it stays sharp at any size. A *favicon* is
  the icon in the browser tab, and an *apple-touch-icon* is the picture an
  iPad or iPhone uses when you "Add to Home Screen" (Apple wants a PNG for
  that, a picture made of pixels, 180 by 180).
- **How we built it:** the old logo was two sparkles, which looked like other
  AI apps. The new one is a little house (a roof, walls and a round door),
  because Guru is a private AI that lives at home. It is three short `<path>`
  lines in `chat.html` (defined once as `#i-logo` and reused everywhere with
  `<use>`) and in `login.html`. `webchat/static/icon.svg` is the same house on
  the green square, for the browser tab, and `apple-touch-icon.png` was drawn
  from it. Both are added to the server's short list of files it will hand
  out (`STATIC_FILES`), and a new test checks they load and that the old
  sparkle is gone.
- **Try it yourself:** open `webchat/static/icon.svg` in a text editor. Find
  `M3 11 12 3.5 21 11`: *M* means "move the pen to 3,11", then the pen draws to
  12,3.5 (the roof's tip) and on to 21,11. Change `3.5` to `1.5`, open the file
  in a browser and watch the roof get taller. Then undo it with
  `git checkout webchat/static/icon.svg`.

## 19 Dec 2026: one Guru login per person

- **Concept:** *authentication* answers "who are you?" (name and password);
  *authorization* answers "what may you see?" (only your own chats and
  Memory). The second only works if the server takes your identity from
  something it signed itself, the login cookie, and never from a name the
  browser could just type. Also: sharing one password between people means
  the password can't tell them apart, so it keeps strangers out but doesn't
  keep friends out of each other's chats.
- **How we built it:** `webchat/users.py` keeps a salted hash for each person
  in `~/.config/private-ai-chat/users.json`. The login cookie now carries the
  name, signed together with that person's salt, so a changed password or a
  removed person logs their browsers out. Every `store.py` function needs the
  name and only opens `users/NAME/`. `users.py migrate NAME` gave the old
  single password and the old shared chats (`users/default/`) to one person.
  The login page asks for a name; Settings shows who is logged in. Tests
  check that a second person sees none of the first person's chats or
  Memory, even by guessing a chat id.
- **Try it yourself:** on the Pi, run
  `python3 webchat/users.py add testfriend --same-password-as YOURNAME`, log
  in as `testfriend` in a private browser window, and see an empty chat list.
  Then type *your* name with that same password: you're in your chats. That
  is the shared-password weakness. Finish with
  `python3 webchat/users.py remove testfriend` and reload the private
  window: it's back at the login page.

## 19 Dec 2026: planning a friend's test over Tailscale

- **Concept:** *inviting* someone to your tailnet makes them a member who
  can reach all your devices. *Sharing* one machine lets them reach only that
  machine, from their own Tailscale account. For a guest, sharing is the
  smaller key. A second idea: one password is one account. Guru has a single
  password, so anyone who logs in sees every chat and the Memory list.
- **How we did it:** a new "To do" row in the tracker with the four steps
  (share the Pi, friend installs Tailscale, friend trusts the home CA, friend
  opens `https://<Pi Tailscale IP>:8080`), and Step 5 in
  `docs/guides/tailscale.md`. No real address or password went into the repo.
- **Try it yourself:** on the Pi run `tailscale status`. Each line is a
  device: its `100.x.y.z` address, its name and its owner. After your friend
  accepts, run it again and look for their phone. Then think about which
  line would disappear if you removed the share.

## 19 Dec 2026: a visual README anyone can follow

- **Concept:** GitHub shows a README as a *sanitised* page: it removes
  `<script>`, `<style>` and anything interactive, so a README can't be a
  live website. What it does keep are *pictures*. An *SVG* picture is a
  text file of shapes and words (`<circle>`, `<text>`) that the browser
  draws, sharp at any size, and it may carry its own CSS *animation*. So
  the "high-end website" look on GitHub is really animated SVG pictures,
  plus Mermaid diagrams (text that GitHub turns into a chart) and
  `<details>` sections that fold away. Also a writing lesson: explain with
  an *analogy* first (a restaurant: guest, waiter, kitchen, locked door),
  then the real names.
- **How we built it:** five hand-written SVGs in `docs/assets/readme/`
  (the house, the restaurant, a question's journey, home versus cloud,
  three locks). Each has a `<title>` and `<desc>` for screen readers, an
  `alt` text in the README, and stops moving for people who ask their
  device to reduce motion (`prefers-reduced-motion`). A new check,
  `scripts/checks/check_svg.py`, makes sure every SVG is valid, has a
  title, runs no code and loads nothing from the internet; `check_links.py`
  now also checks `<img src="...">` paths. Tests in
  `tests/test_doc_checks.py`.
- **Try it yourself:** open `docs/assets/readme/locks.svg` in a text editor
  on the Pi, change `LOCK 1` to `LOCK ONE`, and open the file in the
  browser to see your change. Then find `animation: click 4s` and make it
  `1s`: the locks now click four times faster. Run `./scripts/check.sh`
  to see the svg check pass, then `git checkout docs/assets/readme/locks.svg`
  to undo.

## 19 Dec 2026: fixing F2, "Log out" now really logs out

- **Concept:** a signed cookie is *stateless*: the server checks the signature
  and needs no list of sessions. That's simple, but the server can't "take back"
  a cookie, so logging out only asked the browser to forget it. *Revocation*
  adds a small amount of *state*: a list of cookies that must no longer work.
- **How we built it:** each cookie now carries a random part, so every login is
  different. `/api/logout` adds that cookie's signature to `revoked.json`
  (private file, entries removed when they'd have expired anyway), and
  `token_ok()` refuses anything on the list. One device logging out leaves the
  others logged in. Changing the password still logs out every device. Note:
  after this update every browser has to log in once more, because old cookies
  have the old format.
- **Try it yourself:** chapter [11](11-security-review.md), Part 3, the bonus
  challenge. Watch a copied cookie go from `200` to `401` after a logout.

## 18 Dec 2026: F1 for real, HTTPS at home and Tailscale for away

- **Concept:** *HTTPS* is HTTP inside an encrypted *TLS* tunnel. The server
  proves who it is with a *certificate* signed by a *certificate authority*
  (CA) that the device trusts. For a home address no public CA will sign, so we
  made our own *home CA* and trusted it once on each device, after comparing its
  *fingerprint*. *Name constraints* limit that CA to home addresses, so even a
  stolen CA key can't fake real websites. Also a design lesson: a fix is a
  *trade-off*. Tailscale-only would have broken "works with no internet", so we
  changed course.
- **How we built it:** `scripts/pi/make-chat-cert.sh` makes the home CA and the
  chat's certificate. `server.py` serves `https://` when `CHAT_CERT` and
  `CHAT_KEY` are set, marks the login cookie `Secure`, and offers the CA's
  public certificate at `/ca.crt`. The handshake runs in each visitor's own
  thread, so a stalled visitor can't freeze the page. The tests run the whole
  server suite over both `http://` and `https://`. Tailscale stays installed on
  the Pi only for reaching the chat away from home. Steps:
  [https-at-home.md](../guides/https-at-home.md) and
  [tailscale.md](../guides/tailscale.md).
- **Try it yourself:** chapter [11](11-security-review.md), Part 4. Use
  `curl -v` to watch the TLS handshake, and see an untrusting device get
  refused.

## 18 Dec 2026: fixing F1 — the chat goes Tailscale-only

- **Concept:** *encryption in transit* and *network exposure*. Plain `http://`
  on a shared Wi-Fi can be read by anyone on it; binding a server to `0.0.0.0`
  means "listen on every network". A *VPN* like Tailscale gives your own
  devices a small private, encrypted network, so a service bound to that
  network's address simply isn't visible to the Wi-Fi.
- **How we built it:** the chat service now binds to the Pi's Tailscale
  address (`CHAT_HOST`) instead of `0.0.0.0`, so only your own devices on the
  tailnet can reach it and the traffic is encrypted. As a safety net, the
  server prints a loud warning at start-up if it is ever left bound to
  `0.0.0.0`. Steps are in [docs/guides/tailscale.md](../guides/tailscale.md).
- **Try it yourself:** run `CHAT_HOST=0.0.0.0 python3 webchat/server.py` and
  watch the warning appear; run it again with `CHAT_HOST=127.0.0.1` and see it
  stay quiet. (Stop it with Ctrl+C.)

## 18 Dec 2026: trying to hack our own cluster (first security review)

- **Concept:** a *threat model* names what you protect and who from; the
  *attack surface* is every door in. We looked for the classic web flaws:
  *eavesdropping* (no HTTPS), *XSS* (text that runs as code), *CSRF* (another
  site using your logged-in browser), *SSRF* (making the server call an
  address the attacker picked), *path traversal* (`../` to escape a folder),
  *brute force* (guessing the password) and *prompt injection* (text that
  bosses the model around). Judging a flaw means asking *who can reach it* —
  a stranger on the Wi-Fi is far worse than someone already logged in.
- **How we built it:** we attacked a throwaway copy of the chat server talking
  to the fake Ollama (`tests/fake_ollama.py`) — never the real Pi or phone —
  with plain `curl`. Most attacks bounced: no-login requests, forged cookies,
  `../` chat ids, fetching the source, cross-site form posts and SSRF were all
  refused. Two real gaps: the chat runs on plain HTTP open to the whole LAN
  (F1, Medium — fix with a VPN or HTTPS), and "Log out" doesn't end the session
  on the server (F2, Low). Full write-up and fixes in chapter
  [11](11-security-review.md).
- **Try it yourself:** chapter [11](11-security-review.md), Part 3 — start the
  local copy and watch path traversal and no-cookie requests get a `404`/`401`,
  then reproduce the logout bug with your own `curl`.

## 18 Dec 2026: automatic checks before every pull request

- **Concept:** a *linter* reads code and points at likely mistakes; a
  *test* runs code and checks what it does; a *stand-in* (a fake phone)
  lets a test run without the real device. Running checks automatically on
  every change is *CI* (continuous integration). Running them on GitHub
  means they can't be forgotten; running them locally (a git *hook*) means
  you hear about a problem in seconds.
- **How we built it:** one script, `scripts/check.sh`, runs eleven checks:
  safety (no keys, tokens, passwords, home IPs or emails, and Ollama stays
  private), a gitleaks secrets scan of every commit, shellcheck, Python,
  21 tests of the chat server against `tests/fake_ollama.py` (plus 6 for
  the safety check), JavaScript, markdownlint,
  links, systemd units, the tracker and the workflow file. GitHub Actions
  runs it on every pull request (`.github/workflows/checks.yml`), and
  `.githooks/pre-commit` can run it before each commit. Getting the repo to
  pass meant fixing blank lines and code-block languages in 6 Markdown
  files, and turning off two style-only rules (line length, table spacing).
  The safety check also flagged a phone IP, a Pi IP and a Termux username
  in chapters 3 and 8, which were swapped for made-up examples.
  Chapter [10](10-automatic-checks.md) explains it all.
- **Try it yourself:** on the Pi, run `./scripts/check.sh`, then
  `echo $?`: `0` means all passed. Then run Guru with no phone at all:
  `python3 tests/fake_ollama.py 11500` in one terminal, and
  `OLLAMA_URL=http://localhost:11500 CHAT_PORT=8099 python3 webchat/server.py`
  in another, and open port 8099 in a browser.

## 18 Dec 2026: tidying the repo, one place for each fact

- **Concept:** git keeps every version of every file, so large binary files
  that change often make a repo heavy. Ours is tiny (about 250 KB of
  history), so size needed no work. The real risk was **duplication**: the
  same fact in two files, where one quietly goes stale. Claude reads
  `context.md` at the start of every session, so a stale fact there gets
  repeated back to you. The fix is a *single source of truth*: each fact
  lives in one place, and other files link to it.
- **How we built it:** `context.md` went from 125 lines to a short snapshot
  with links. The task table and ideas now live only in the tracker. The
  step-by-step guides moved to `docs/guides/` (the *how*), next to
  `docs/learn/` (the *why*). `webchat/LEARN.md` became
  `docs/learn/06b-web-chat-code.md`, so all concept notes sit in one folder.
  `git mv` moved the files, so git still knows their history.
- **Try it yourself:** on the Pi, in `~/projects/private-ai-cluster`, run
  `git log --follow --oneline docs/guides/auto-start.md`. You should see
  commits from before the move, because `--follow` tracks a file across
  renames. Then run `git count-objects -vH` and find `size-pack`: that is
  the whole history, compressed.

## 18 Dec 2026: moving the project folder on the Pi

- **Concept:** moving a folder is easy; the hard part is everything that
  remembers the old address. A systemd service stores the full path of the
  program it starts, so it must be stopped before the move, given the new
  path, reloaded (`systemctl --user daemon-reload`, which makes systemd
  re-read its files) and started again. Git doesn't care where its folder
  lives, because everything it needs is inside the hidden `.git` folder.
- **How we built it:** stop the chat page service, `mv` the folder to
  `~/projects/private-ai-cluster`, update the paths in the installed
  `webchat.service` and in the guides, reload systemd, start the service and
  check that the page answers on port 8080. The tracker was renamed with
  `git mv`, which tells git it is the same file, so its history follows it.
- **Try it yourself:** run `systemctl --user cat webchat` on the Pi. It
  prints the service file systemd is really using. Find the
  `WorkingDirectory=` line and check it names the new folder.

## 18 Dec 2026: renaming the project to private-ai-cluster

- **Concept:** a project's *name* and its *paths* are different things. The
  name is what people read (README title, GitHub repo name). A path is an
  address that programs use to find files, like the project folder named
  in the web chat service. Change a name freely; change a path only together
  with everything that points at it. GitHub keeps redirecting the old repo
  URL after a rename, and `git remote set-url` points your local copy at the
  new address so you don't rely on that redirect.
- **How we built it:** the README, `context.md`, `CLAUDE.md` and the learning
  guide now say private-ai-cluster. At first the old folder path,
  the boot script `start-ai-server`, the log `ai-server-boot.log` and the
  tracker file kept their names, because services and scripts use them. Then
  the repo was renamed in GitHub's Settings and the Pi's remote URL updated.
  Later the same day the folder and tracker were renamed too, and every
  trace of the old name was removed.
- **Try it yourself:** on the Pi, in the project folder, run `git remote -v`
  to see where `git push` sends your work. Then run
  `grep -rn "private-ai-cluster" . --exclude-dir=.git` and, for each line,
  decide: is this a name (safe to change) or a path (would break something)?

## 18 Dec 2026: a README that matches the project

- **Concept:** a repository's `README.md` is its front door. GitHub shows it
  on the repo's main page, so it is the first thing anyone (including future
  you) reads. It should say what the project is *now*, how the parts fit,
  and where to look next. Detail belongs in the linked pages, so the README
  stays short and does not go stale as fast.
- **How we built it:** rewrote `README.md` from `context.md` and the docs:
  the goal (several phones, not one), a text diagram of phone, Pi and
  browser, what works today, what is next, and a table of every folder with
  links. Checked it with `markdownlint` and checked that every link points
  to a file that exists.
- **Try it yourself:** on the Pi, run `ls docs scripts/pi` and compare the
  output with the "Where to find things" table. When you add a new guide
  later, add one row to that table in the same commit.

## 18 Dec 2026: how much RAM can the phone give a model?

- **Concept:** "8 GB" is the size of the chips. The hardware keeps a slice,
  Android keeps more, and only the **available** number is the model's. A
  model needs its file size (set by parameters and quantization), plus the
  KV cache (set by the context length), plus Ollama. Bigger models also write
  slower, because the phone reads the whole model for every token.
- **How we built it:** researched pure Linux (not realistic on this MediaTek
  phone), custom ROMs (none maintained), root (works, but wipes the phone
  and has brick risk) and model-side tricks (free and safe). The plan is in
  `docs/guides/max-ram.md`: no-root steps first, aiming at `llama3.1:8b` with a
  2048-token context, about 5.4 GB.
- **Try it yourself:** chapter [9](09-memory-and-bigger-models.md),
  exercise 3: work out on paper the largest context that fits.

## 18 Dec 2026: the phone was on the Wi-Fi, but the server was gone

- **Concept:** "can't reach the phone" has layers. `ping` answering means
  the phone is on the network. `Connection refused` on port 8022 means the
  phone is there but *no program listens* on that door: Android had closed
  Termux, and `sshd` and Ollama went with it. Unlocking the phone doesn't
  restart programs. Android closes apps to save battery, and also when
  memory runs short: Ollama was writing a long answer when it stopped.
  Two smaller lessons: autossh waits longer after each failure (up to 10
  minutes) unless told otherwise, and `pgrep -f "ollama serve"` also matched
  *a command that only mentioned those words*, so the script skipped starting
  Ollama.
- **How we fixed it:** phone settings that protect Termux (Unrestricted
  battery, standby saver off, Termux locked in Recents) and a watchdog:
  `termux-job-scheduler` asks Android to run the start script every 15
  minutes, even after Termux was closed. On the Pi, `AUTOSSH_POLL=30` caps
  the wait between retries at 30 seconds, and `ai-status` now tells
  "SSH not running" apart from "unreachable". The script's check is now
  anchored (`^([^ ]*/)?ollama serve`), so it only matches Ollama itself.
- **Try it yourself:** on the Pi, run `ping -c 3 PHONE_IP` and then
  `nc -zv PHONE_IP 8022`. With Termux running you get replies and
  "succeeded"; after `pkill sshd` in Termux, ping still answers but `nc`
  says "refused". Same phone, different layer. Start `sshd` again after.

## 18 Dec 2026: the chat page that didn't come back

- **Concept:** a program you start in a terminal lives only as long as that
  terminal. A reboot closes every terminal, so the chat page was gone, even
  though the phone and the tunnel came back by themselves. Anything that
  must survive a reboot needs something to start it: on the Pi, that is a
  systemd service.
- **How we fixed it:** `scripts/pi/webchat.service` is a systemd *user*
  service: it lives in `~/.config/systemd/user/` and runs as `ironpi`, so
  no `sudo` is needed. Normally user services stop when you log out, but
  *linger* is on for `ironpi`, so systemd starts them at boot even with
  nobody logged in. `Restart=on-failure` brings the page back after a
  crash, and `PYTHONUNBUFFERED=1` sends its messages straight to the log.
  Steps: `webchat/README.md`, "Start the page automatically".
- **Try it yourself:** run `systemctl --user list-units --type=service`
  on the Pi and find `webchat`. Then `systemctl --user stop webchat`, reload
  Safari (it fails), and `systemctl --user start webchat` to bring it back.
  Compare with `systemctl status ai-tunnel@node1`: that one is a *system*
  service, which is why it needed `sudo` to install.

## 18 Dec 2026: auto-start passes the reboot test

- **Concept:** an app that starts at boot has to get past several gates.
  Android needs it from the same store as Termux (F-Droid) and opened once.
  The phone maker (OnePlus) has its own **Auto launch** list, and apps that
  aren't on it may not start by themselves. A *log file with timestamps* is
  how you prove a hidden background job ran: the screen shows nothing, but
  the log line says what ran and when.
- **What we did:** checked Termux:Boot was from F-Droid, opened it once,
  turned on startup launch and launch in background for Termux and
  Termux:Boot under Auto launch, then rebooted. `~/ai-server-boot.log`
  showed `boot script started`, `sshd started` and `ollama serve started`
  at 14:09, and `ai-status` on the Pi said node1 UP. After `sudo reboot`
  on the Pi, `ai-status` said UP again. Nothing was started by hand.
- **Try it yourself:** on the Pi, run
  `journalctl -u ai-tunnel@node1 --since today | tail -20`. Find where the
  tunnel lost the phone during its reboot and where it came back. How many
  seconds was node1 away?

## 13 Dec 2026: the reboot test that didn't start anything

- **Concept:** on Android, an app can only run at boot if Android lets it.
  Termux:Boot needs to come from the same store as Termux (F-Droid), and it
  must be *opened once* by hand before Android allows it to start at boot.
  Phone makers like OnePlus add their own battery savers, such as
  auto-launch limits, that can quietly block it. Running a script *by hand*
  only proves the script works. It doesn't prove the thing that starts it
  works.
- **What happened:** the Pi side was fine (`ai-tunnel@node1` kept trying
  to connect). After a phone restart and unlock, nothing started on the
  phone, so `sshd` and `ollama serve` had to be run by hand. The script
  had worked when run manually, so the missing piece is Termux:Boot itself.
- **Try it yourself:** after the next reboot, run
  `tail ~/ai-server-boot.log` in Termux. A new "boot script started" line
  with the reboot's time means Termux:Boot ran it. No new line means it
  never ran, so look at the app and the battery settings, not the script.

## 13 Dec 2026: Guru remembers

- **Concept:** a model forgets everything between requests. "Memory" is
  really the *page* storing things and sending them again. Two kinds:
  **saved chats** (files on the Pi, so any device sees the same chats) and
  a short **Memory list** that is put at the top of every chat as a
  *system prompt*: hidden instructions the model reads first. A model can
  only read so much at once (its *context window*, about 4096 tokens for
  gemma3 on the phone), so only the newest messages that fit are sent.
- **How we built it:** `webchat/store.py` saves each chat as a JSON file in
  `~/.local/share/private-ai-chat/users/default/chats/`, and the Memory list
  in `memory.json` beside it (folders 700, files 600: only you can read
  them). It writes to a temporary file and renames it, so a power cut can't
  leave half a file. Chat ids may only be 16 hex characters, so a request
  for `../../config` is refused. `server.py` builds the prompt: who Guru
  is, the Memory list, then the newest messages within 8000 characters. The
  page got a chat sidebar (open, rename, delete), "Remember" under your
  messages, and a Memory section in Settings.
- **Try it yourself:** add "My favourite colour is green" in Settings >
  Memory, start a new chat and ask "What is my favourite colour?". Then on
  the Pi run
  `ls -l ~/.local/share/private-ai-chat/users/default/chats/` to see one
  file per chat, and `python3 -m json.tool` on one of them to read it.

## 13 Dec 2026: steering Guru while it answers

- **Concept:** a chat model has no memory of its own. Every time you send,
  the page sends the *whole conversation* so far (the "history"), and the
  model answers the last message with all of it in mind. So to "steer" an
  answer, the page stops the current one, keeps the part already written in
  the history, and sends your new message after it. Stopping also frees the
  phone at once: when the page hangs up, Ollama stops writing.
- **How we built it:** the message box never locks. While Guru answers, the
  round button is **Stop** when the box is empty and **Send** when you have
  typed. In `app.js`, Send then either *interrupts* (default: abort the
  request with an `AbortController`, mark the answer "interrupted", send the
  new message) or, in Settings, *waits in line* (the message shows greyed
  out and is sent when the answer finishes). A `waiting` list holds those
  messages in order.
- **Try it yourself:** ask "List 10 uses of a Raspberry Pi", and while it is
  thinking send "only 3, please". Guru stops and gives 3. Then open browser
  developer tools (on a computer, F12 > Network), send again and click the
  `chat` request: under Payload you can see the whole history being sent,
  including the interrupted answer.

## 13 Dec 2026: the page is now "Guru", with code previews

- **Concept:** a *sandbox* is a locked room for code you don't trust. An
  HTML preview shows a web page made by the model inside a sandboxed
  `iframe` (a page within the page). With an empty `sandbox` setting the
  preview can't run scripts, send forms or open pop-ups, and it counts as an
  unknown separate website, so it can't read the chat, your login cookie or
  anything else on Guru. The page's security rules (Content-Security-Policy)
  also stop it loading anything from the internet.
- **How we built it:** `markdown.js` gives Markdown and HTML code boxes a
  **Preview** button next to **Copy**. Markdown previews reuse the same safe
  formatter as the answers; HTML goes into
  `<iframe sandbox="" srcdoc="...">`. The name "Private AI" became "Guru" in
  `chat.html`, `login.html` and the start screen.
- **Try it yourself:** ask Guru "Write a small HTML page with a button that
  shows an alert". Press **Preview**: the page appears, but the button does
  nothing, because scripts are blocked in the sandbox. That is the sandbox
  doing its job.

## 13 Dec 2026: a modern chat page that feels faster

- **Concept:** *perceived speed*. The phone still writes about 7 words a
  second, but waiting feels shorter when the page shows at once that it is
  working (a "Thinking" animation and timer), then shows the answer. Models
  format answers in *Markdown*, which the page turns into lists, bold text
  and code boxes. *CSS variables* let one stylesheet switch between light
  and dark by swapping a few colour values.
- **How we built it:** `app.js` shows the thinking indicator until the
  answer is ready, counting words as they arrive, then fades the whole
  answer in (or shows it word by word, in Settings). `markdown.js` formats
  answers by building page elements one at a time, never with raw HTML, so
  `<script>` in an answer stays harmless text. `style.css` holds the new
  look; `theme.js` remembers light or dark in your browser
  (`localStorage`). The server only got three more allowed file names.
  No new programs to install.
- **Try it yourself:** ask "Write a bash one-liner to show free disk space",
  then press **Copy** on the code box and paste it into a Pi terminal. Then
  do exercise 5 in chapter [6](06-web-chat.md): compare "All at once" with
  "Word by word".

## 13 Dec 2026: a tunnel that restarted 800 times

- **Concept:** `Restart=always` makes systemd start a service again whenever
  it stops, even when it can never work. The log showed
  `exec: autossh: not found` again and again: a missing program, not a
  network problem. The log (`journalctl`) is the first place to look.
- **How we fixed it:** installed autossh (`sudo apt install -y autossh`).
  `ai-tunnel` now checks for autossh first and prints that command,
  `ai-status` names it as the reason, and `docs/guides/many-phones.md` Part A
  installs it.
- **Try it yourself:** run `systemctl show -p NRestarts ai-tunnel@node1` on
  the Pi. That counter is how many times systemd has restarted the tunnel.
  A healthy tunnel stays at a small number.

## 13 Dec 2026: lessons from the first night on the real phone

- **Concept:** error messages name the layer that failed. `Connection
  refused` means the phone is there but nothing listens (Android had stopped
  Termux); `No route to host` means the phone isn't on the network at all
  (it was off). Android hides network details from apps, so `ifconfig` in
  Termux gives odd output, and it stops apps to save battery unless they are
  set to Unrestricted. `ollama ps` and `free -h` show that gemma3:1b uses
  1.2 GB of RAM, runs on `100% CPU` (Ollama can't use the Mali GPU), and
  leaves about 3.6 GB available.
- **How we used it:** a `Host node1` entry in `~/.ssh/config` makes
  `ssh node1` work for every SSH tool; a shell alias in `~/.bashrc` only
  shortens what you type. The phone's IP comes from Android Settings, not
  `ifconfig`.
- **Try it yourself:** chapter [8](08-real-devices.md). Make each error on
  purpose (exercise 1) and say which layer it points at before reading the
  table.

## 13 Dec 2026: one place to learn

- **Concept:** one source of truth works for documents too, not only for
  `phones.conf`. Three separate "what you learned" files had grown up beside
  this guide, and two copies of an idea drift apart.
- **How we did it:** folded `docs/learning/ssh-keys-only.md` into chapter 3
  and `docs/learn-auto-start.md` into chapter 5, then deleted them and fixed
  every link. Updated chapters 3 to 6 for labels like `node1`, the chat
  page's real port (8080) and the autossh lesson, and added chapter 8.
- **Try it yourself:** run `git log --stat -1 -- docs/learn` on the Pi after
  pulling. It lists which files the last change to the guide touched, with a
  `+` and `-` count for each.

## 13 Dec 2026: node1 was "up" with the phone switched off

- **Concept:** a port is a door with room for one program. Ollama was also
  installed on the Pi and held 11434, so the tunnel could not open its
  entrance there, and the Pi's own Ollama answered every question. A health
  check that only asks "does someone answer?" was fooled. A good check also
  asks "is it the right someone?".
- **How we fixed it:** `ss -ltnp` lists who listens on each port. The tunnel
  (`ai-tunnel`) now refuses to start if its port is taken and says by whom.
  `ai-status` shows `WRONG` when the port is not held by `ssh`, or when the
  phone is unreachable but something still answers. The chat page shows a red
  dot and refuses to send chats there. `setup-ssh-key.sh` skips busy ports.
- **Try it yourself:** run `sudo ss -ltnp | grep 11434` on the Pi. Read the
  last part of the line: which program is behind that door? Then do exercise
  5 in chapter [7](07-many-phones.md).

## 13 Dec 2026: getting ready for several phones

- **Concept:** to grow from one machine to many, give each one a unique
  label (`node1`, not the model name), keep one list that every program
  reads (`phones.conf`), give each phone its own port on the Pi, and use a
  systemd *template* (`ai-tunnel@.service`, where `%i` becomes the label)
  instead of copying a service file per phone. A health check (`ai-status`)
  tells you which machine is down, and why.
- **How we built it:** `setup-ssh-key.sh NAME USERNAME PHONE_IP` writes the
  `Host NAME` entry (with `HostKeyAlias`), saves the label on the phone and
  adds the phone to the list with the next free port. `ai-tunnel NAME`
  reads the list and starts autossh. The chat page got a phone menu with
  green and red dots. Tested on stand-ins: two fake phones (a real SSH
  server and a fake Ollama) with real autossh tunnels.
- **Try it yourself:** chapter [7](07-many-phones.md). Run `ai-status`,
  stop one tunnel with `sudo systemctl stop ai-tunnel@node1`, run it again
  and read the reason it gives. Then start the tunnel again.

## 13 Dec 2026: a password-protected chat page

- **Concept:** a web server answers HTTP requests. After login it hands the
  browser a *signed cookie*, so it can recognise you without asking again.
  The password is stored only as a *hash*. Answers *stream* from Ollama to
  the page word by word.
- **How we built it:** `webchat/server.py` uses only Python's standard
  library, on port 8080. `webchat/set_password.py` saves the hash outside the
  repo. 5 wrong passwords lock logins for a minute.
- **Try it yourself:** chapter [6](06-web-chat.md), exercise 2: use
  `curl -i` to see the server send you to `/login` when you have no cookie.

## 13 Dec 2026: auto-start for the phone and the tunnel

- **Concept:** computers can start programs by themselves. Termux:Boot runs
  scripts when the phone boots; systemd starts and restarts services on the
  Pi; autossh brings a dropped SSH tunnel back.
- **How we built it:** `scripts/phone/start-ai-server` starts `sshd` and
  `ollama serve` only if they aren't running yet. A systemd service on the
  Pi runs autossh with keepalives, so a dead link is noticed in about 90
  seconds.
- **Try it yourself:** chapter [5](05-auto-start.md), exercise 3: kill
  autossh on purpose and watch systemd bring it back.

## 13 Dec 2026: SSH with keys only

- **Concept:** a key pair proves who you are without a password. The phone
  keeps the public half (a lock); the private half (the key) never leaves
  the Pi. Then the password door can be shut.
- **How we built it:** `scripts/pi/setup-ssh-key.sh` makes the key, copies
  the public half with `ssh-copy-id` and writes a `Host` entry.
  `scripts/phone/disable-password-login.sh` turns passwords off safely, with
  a backup, a settings check (`sshd -t`) and an undo script.
- **Try it yourself:** chapter [3](03-ssh-and-keys.md), exercise 7: watch
  the handshake with `ssh -v`.

## 13 Dec 2026: the learning guide itself

- **Concept:** documentation is part of the project. A *how* guide (steps)
  is easier to follow when there is a *why* guide (concepts) beside it.
- **How we built it:** one Markdown file per concept in `docs/learn/`, each
  with the same three parts: the idea, how this project uses it, try it
  yourself. Markdown is plain text with a few symbols: `#` for headings,
  `-` for lists, backticks for `code`. GitHub turns it into a neat page.
- **Try it yourself:** open `docs/learn/README.md` on GitHub, then open it on
  the Pi with `less docs/learn/README.md` (press `q` to quit). Same file, two
  views. Then add a line of your own to this log, and run `git diff` to see
  exactly what you changed.

## 13 Dec 2026: first answer through the tunnel

- **Concept:** a model server (Ollama) on one device, reached from another
  device through an SSH tunnel, because the server has no password.
- **How we built it:** `sshd` and `ollama serve` in Termux on the phone,
  `ssh -p 8022 -L 11434:localhost:11434 ...` on the Pi, then `curl` to the
  API. About 7 tokens per second with `gemma3:1b`.
- **Try it yourself:** chapters [2](02-local-llms-ollama.md) and
  [4](04-ssh-tunnels.md).
