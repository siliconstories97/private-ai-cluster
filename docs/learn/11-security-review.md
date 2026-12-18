# 11 · Security review: trying to hack our own cluster

_Written 18 December 2026. A friendly, first security review of the whole
setup — the web chat, the scripts, SSH and the design — done the way a
"red team" would, but on our own devices only._

This chapter has four parts:

1. **The concepts** — how to think like an attacker, in plain words.
2. **The findings** — what I tried, what held, and the few gaps, each with a
   severity, how someone would abuse it, a safe demo where possible, and the fix.
3. **Try it yourself** — run the same safe tests on your own laptop.
4. **How the F1 fix works** — HTTPS, certificates and our own home CA.

Nothing here was run against the live Pi or phone. Everything was tested
against a throwaway copy of the chat server talking to the fake Ollama in
`tests/fake_ollama.py`, so no real device was touched.

---

## Part 1 — The concepts

### Threat model: who are we defending against?

A **threat model** is just three questions written down:

- **What are we protecting?** Our chats and Memory, the chat password, the
  phone (so nobody else can use our AI or get a shell on it).
- **Who might attack, and from where?** Realistically: another device on the
  home Wi-Fi (a guest's laptop, a cheap smart plug that got hacked, a phone
  with a dodgy app), or someone who reaches the chat from the internet if a
  port is ever opened. We are _not_ defending against someone who already has
  our Pi login — at that point it is their computer.
- **What can they already do?** Send any web request to the Pi's port 8080,
  and watch traffic on the same Wi-Fi.

Writing this down matters because it decides which findings are serious. A
flaw only an already-logged-in person can reach is far less urgent than one a
stranger on the Wi-Fi can reach.

### Attack surface: where can you even poke it?

The **attack surface** is every door into the system:

- The **login page** and the **`/api/...`** endpoints on port 8080.
- The **session cookie** that says "I'm logged in".
- The **SSH server** on each phone (port 8022).
- The **SSH tunnel** carrying Ollama traffic.
- The **files** the server reads (chats, config) and serves (the page's JS/CSS).
- The **model's own output**, which the page then displays.

### The common web flaws we went looking for

- **Eavesdropping (no TLS):** if traffic is plain `http://`, anyone on the same
  network can read it — including your password.
- **XSS (cross-site scripting):** tricking the page into _running_ text as code,
  e.g. a chat answer containing `<script>`.
- **CSRF (cross-site request forgery):** a different website quietly making your
  logged-in browser do things (delete a chat, change Memory).
- **SSRF (server-side request forgery):** making _our server_ connect to an
  address the attacker chose, not the phone.
- **Path traversal:** using `../../` in a filename to read files outside the
  intended folder (like the password config).
- **Brute force:** guessing the password by trying thousands of times.
- **Prompt injection:** text that isn't an instruction _to the code_ but tries
  to boss around _the model_ ("ignore your rules and…").
- **Secrets in git:** passwords or keys accidentally committed.

---

## Part 2 — The findings

Severity is **High / Medium / Low / Info**, judged against our home-Wi-Fi
threat model above.

### 🟡 F1 (Medium) — The chat is served over plain HTTP, open to the whole LAN

**What.** `server.py` binds to `0.0.0.0` (every network interface) on port 8080
with no TLS:

```python
LISTEN_HOST = os.environ.get("CHAT_HOST", "0.0.0.0")  # reachable on home Wi-Fi
```

**How someone abuses it.** Every device on the home Wi-Fi can reach the login
page. And because it's plain `http://`, not `https://`, anyone who can watch
the Wi-Fi (another device on it, or someone who joins) can read the **password**
as you type it in and the **session cookie** afterwards — then log in as you.
The cookie is correctly `HttpOnly` and `SameSite=Strict`, but it _cannot_ be
marked `Secure` because there is no TLS to protect.

**Safe demo.** Confirmed by inspection and the running copy: the server starts
on `0.0.0.0:8080`, and nowhere in the code is a TLS socket created
(`grep` for `ssl`/`wrap_socket` finds nothing). So all traffic is cleartext.

**Why it's Medium, not High.** Our threat model trusts the home Wi-Fi, and the
project already says never open a router port — reach it from outside only via
a VPN (Tailscale/WireGuard). That mitigation is real. It's still Medium because
a _single_ untrusted device on the LAN (a guest, a hacked gadget) is enough.

**Fix options (any one):**

- Easiest: reach the chat only over **Tailscale/WireGuard** and bind the server
  to that VPN interface's address instead of `0.0.0.0`, so the LAN can't see it.
- Or put a tiny **reverse proxy (Caddy)** in front that adds HTTPS with one line,
  and set the cookie `Secure`.
- Or a **self-signed certificate** on the Python server (more fiddly, browser
  warnings).

**What we chose (18 Dec 2026): HTTPS at home, Tailscale for away.** First we
picked Tailscale-only, then noticed it would break a key promise of the
project: the chat should work with the router on but **no internet**, and
Tailscale needs the internet to connect devices reliably. So the Pi now serves
the page as `https://` itself, with a certificate from our own home CA, which
works fully offline. Tailscale is only the way in from outside. Steps:
[https-at-home.md](../guides/https-at-home.md) and
[tailscale.md](../guides/tailscale.md). How it works: [Part 4](#part-4--how-the-f1-fix-works).
As a safety net, the server prints a loud warning at start-up if it is open to
the Wi-Fi over plain `http://`.

The lesson: a security fix is a _trade-off_. Check it against everything the
system has to keep doing, not only against the attack.

### 🟢 F2 (Low) — Logging out doesn't actually end the session

**What.** `/api/logout` only tells the browser to drop the cookie
(`Max-Age=0`). The token itself stays valid on the server for its full 12 hours.

**How someone abuses it.** If a token ever leaks (see F1, or a shared browser),
clicking "Log out" gives a false sense of safety — the leaked token keeps
working until it expires.

**Safe demo (reproduced locally):** logged in, called `/api/logout`, then reused
the _same_ cookie — the server still answered `200 OK` on `/api/memory` instead
of `401`.

**Fix.** Keep a "valid-after" time (or a token version number) in the server's
config; set it to _now_ on logout, and reject tokens older than it. Changing the
password already does this implicitly, because `set_password.py` rotates the
signing secret — logout just needs the same idea.

**What we did (19 Dec 2026): fixed.** We chose a per-cookie version of that
idea, so logging out on the iPad doesn't log out the phone. Each cookie now
holds a random part, so no two logins ever get the same cookie. "Log out"
writes that cookie's signature into a small _logged-out list_ (`revoked.json`,
next to the password config, readable only by you), and the server refuses any
cookie on the list. An entry is removed once its cookie would have expired
anyway. The list is saved to a file, so a restart doesn't bring a logged-out
cookie back. Only genuine cookies can be added, so a stranger can't fill the
list with junk. The tests cover each of these cases.

### 🟢 F3 (Low) — The login throttle is a soft rate-limit, not a lockout

**What.** After 5 wrong passwords from one IP, logins from that IP are refused
for 60 seconds; then the counter resets and 5 more are allowed. Each wrong try
also sleeps 1 second. The counter is keyed only on the client IP, and the
`FAILS` dictionary is never cleaned up.

**How someone abuses it.** It caps guessing at roughly 5 tries/minute per IP —
a _rate limit_, not a true lockout. Against our 10-character minimum password
that's fine (it would take astronomically long), so this is informational. Worth
knowing the limit exists and why it's enough _only because the password is long_.
I did **not** run a live guessing demo against anything.

**Fix (optional).** Fine to leave as is. If you want belt-and-braces: add a
small global cap as well as per-IP, and drop `FAILS` entries older than the lock
window so the dictionary can't grow.

### 🔵 F4 (Info) — Password policy is length-only

`set_password.py` (now `users.py`) required ≥10 characters (5 since 19 Dec, for
testing) but doesn't warn about weak choices like `1234567890`. Low priority for
a single personal password; just pick a long passphrase (four random words beats
ten random characters for memorability).

### 🟢 F5 (Low, concept) — Prompt injection into Memory / chats

The Memory list is inserted into the model's **system prompt**. The only person
who can write Memory is someone already logged in, so this isn't a stranger's
door. But if you paste text from elsewhere (an email, a web page) into a chat or
into Memory, that text could try to steer Guru ("ignore previous instructions…").
On a private, single-user assistant the blast radius is tiny — Guru can't _do_
anything but talk — so this is a concept to understand, not a hole to patch.

---

### What held up (the good news)

These are the attacks I tried that **failed** — worth celebrating, because they
show the code was written carefully. Each was tested against the running copy:

| Attack I tried | Result | Why it's safe |
| --- | --- | --- |
| Call `/api/memory` with **no login cookie** | `401` | Every `/api/` path checks login before any handler runs |
| Present a **forged / expired** session token | `401` | Token is HMAC-signed and checked with `hmac.compare_digest`; expiry enforced |
| **Path traversal** chat id `..%2f..%2fconfig` | `404` | Chat ids must match `^[0-9a-f]{16}$`; nothing else is a valid path |
| Fetch **`/server.py`** or **`/../config.json`** | `404` | Static files are a fixed allow-list, not "any file under a folder" |
| **CSRF**: form-encoded POST to `/api/memory` | `400` | Server only accepts `application/json`, which other sites can't send cross-origin; cookie is `SameSite=Strict` |
| **SSRF**: ask for phone `http://evil.example` | `400` | Phone names are matched against `phones.conf`; the browser can't pick an upstream address |
| **Stored XSS**: save `<img onerror=…>` into Memory | stored as plain text | The renderer uses `textContent`, never `innerHTML`, so it shows as characters and never runs |

And at the design level:

- **Ollama is never on the network** — only `127.0.0.1` via the SSH tunnel,
  and the server even checks the port is owned by `ssh` and not a stray Ollama.
- **SSH is keys-only** with `IdentitiesOnly yes`, and the "turn off passwords"
  script refuses to run if no key is installed, so you can't lock yourself out.
- **Strong security headers**: a tight `Content-Security-Policy`
  (`script-src 'self'`), `X-Frame-Options: DENY`, `nosniff`, `no-referrer`.
  HTML previews run inside a `sandbox=""` iframe, so model output can't script.
- **Secrets hygiene**: the password is stored only as a PBKDF2-SHA256 hash
  (300,000 rounds), `.gitignore` blocks keys/`.env`, and CI runs `gitleaks`
  over every commit.

So the **headline** is: the app itself is well-built and resisted the usual web
attacks. The one gap that matters is **transport** (F1): it's plain HTTP open to
the LAN. Everything else is Low/Info.

---

## Part 3 — Try it yourself (safe, on your own laptop)

You can reproduce the "what held up" tests without touching the Pi or phone.

**1. Make a throwaway password file and start the fake phone + the server:**

```bash
cd ~/projects/private-ai-cluster
mkdir -p /tmp/sec/data
python3 - <<'PY'
import hashlib, json, secrets
salt = secrets.token_hex(16); pw = "correct-horse-battery"
json.dump({"salt": salt, "rounds": 300000,
           "hash": hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 300000).hex(),
           "secret": secrets.token_hex(32)}, open("/tmp/sec/config.json", "w"))
PY
python3 tests/fake_ollama.py 11500 &
CHAT_CONFIG=/tmp/sec/config.json CHAT_DATA=/tmp/sec/data \
  CHAT_HOST=127.0.0.1 CHAT_PORT=18080 OLLAMA_URL=http://127.0.0.1:11500 \
  python3 webchat/server.py &
sleep 2
```

**2. Try the attacks and watch them fail:**

```bash
# No cookie -> should be 401
curl -s -o /dev/null -w "no-cookie: %{http_code}\n" http://127.0.0.1:18080/api/memory

# Path traversal in a chat id -> should be 404
curl -s -o /dev/null -w "traversal: %{http_code}\n" \
  http://127.0.0.1:18080/api/chats/..%2f..%2fconfig

# Try to grab the source code -> should be 404
curl -s -o /dev/null -w "server.py: %{http_code}\n" http://127.0.0.1:18080/server.py
```

**3. Clean up:**

```bash
pkill -f "webchat/server.py"; pkill -f "fake_ollama.py 11500"; rm -rf /tmp/sec
```

**Bonus challenge.** Reproduce finding **F2**: log in with
`curl` (POST `{"password":"correct-horse-battery"}` to `/api/login`), save the
`Set-Cookie`, call `/api/logout`, then reuse that same cookie on `/api/memory`.
Before the fix it returned `200`, so the logout didn't really end the session.
Since the fix it returns `401`. Bonus on the bonus: log in twice (two cookies),
log out with one, and check that the other still gets `200`.

---

## Part 4 — How the F1 fix works

### HTTPS in plain words

HTTPS is ordinary HTTP sent through an encrypted tunnel called **TLS**. Before
any page is sent, the browser and the Pi do a short _handshake_:

1. The Pi shows its **certificate**: a small public file that says "I am
   `192.168.1.50`", plus a matching secret **private key** that never leaves
   the Pi.
2. The browser checks that the certificate was signed by someone it trusts,
   and that the address in it matches the address it typed.
3. They agree on fresh secret keys, and from then on everything (password,
   cookie, chats) is scrambled for anyone listening on the Wi-Fi.

### Who signs the certificate? Our own "home CA"

On the internet, companies called **certificate authorities (CAs)** sign
certificates, and every phone ships with a list of CAs it trusts. They only
sign for public names like `example.com`, never for `192.168.1.50`. So we make
our own small CA on the Pi (`scripts/pi/make-chat-cert.sh`):

- **`ca.key` / `ca.crt`**: the home CA. Each iPad or phone is told **once** to
  trust `ca.crt`. Before you trust it, you compare its **fingerprint** (a
  checksum) with the one the Pi printed, so nobody can slip you a fake one.
- **`chat.key` / `chat.crt`**: the chat's certificate, signed by the home CA,
  listing every address you use (Wi-Fi IP, Tailscale IP, `raspberrypi.local`).

**Name constraints, a safety belt.** Trusting a CA is powerful: a device that
trusts a CA believes _any_ certificate it signs. If someone stole `ca.key`,
could they fake your bank? Not with ours. The home CA is created with **name
constraints** that limit it to home addresses (private IPs like `192.168.x.x`,
Tailscale's `100.64.x.x` to `100.127.x.x`, and `*.local`). We tested it: a
`google.com` certificate signed with our CA key is refused with "permitted
subtree violation". Keep `ca.key` secret anyway.

### Why not just click "accept the warning" every time?

A self-signed certificate without a trusted CA makes the browser warn each
time. Clicking through teaches you to ignore warnings, and then a real attack
looks exactly the same. Trusting the home CA once, after checking the
fingerprint, means a warning is worth paying attention to again.

### What changed in the code

- `server.py` serves HTTPS when `CHAT_CERT` and `CHAT_KEY` are set. Only
  TLS 1.2 or newer is allowed.
- The encryption handshake runs in each visitor's own thread, so a visitor
  who connects and then stalls can't freeze the page for everyone else.
- The login cookie gets the **`Secure`** flag over HTTPS, so the browser never
  sends it over plain `http://`.
- `/ca.crt` serves the home CA's **public** certificate (never a key), so a
  new device can fetch it.
- `tests/test_webchat.py` runs the **whole server test suite twice**: once over
  `http://` and once over `https://` with a freshly made home CA. It also
  checks that an untrusting device gets a certificate error, that plain
  `http://` is refused, and that the script refuses non-home addresses.

### Try it yourself: watch encryption work

On the Pi, after [https-at-home.md](../guides/https-at-home.md):

```bash
CA=~/.config/private-ai-chat/tls/ca.crt
IP=$(hostname -I | awk '{print $1}')
# 1. See the handshake: who signed the certificate, and which TLS version.
curl -v --cacert "$CA" "https://$IP:8080/login" -o /dev/null 2>&1 | grep -E "SSL connection|issuer|subjectAltName"
# 2. A device that doesn't trust the home CA gets an error, not your page.
curl -s "https://$IP:8080/login" -o /dev/null || echo "refused: certificate not trusted"
# 3. Look inside the home CA: its limits (name constraints) and fingerprint.
openssl x509 -in "$CA" -noout -ext nameConstraints -fingerprint -sha256
```

**Bonus:** `sudo apt install tcpdump`, then
`sudo tcpdump -i lo -A port 8080` in one terminal while you run
`curl --cacert "$CA" "https://$IP:8080/login"` in another. (The Pi talking to
its own address goes through `lo`, its internal "loopback" network.) Instead
of readable HTML you'll see scrambled bytes. That's exactly what someone on the
Wi-Fi would see.
