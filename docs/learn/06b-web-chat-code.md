# 6b. The chat page's code, idea by idea

This chapter follows [chapter 6](06-web-chat.md): it walks through the code in
`webchat/`, one idea at a time.

Each section has three parts: **the idea** in plain words, **where it is in our
code**, and **try it yourself**, a small exercise you can do on the Pi. Do them
in order; each takes 5 to 10 minutes. The exercises only look at your own
devices.

Before you start: the tunnel and `python3 webchat/server.py` are running (see
`webchat/README.md`), and you are in `~/projects/private-ai-cluster`.

---

## 1. Client and server

**Idea.** A *server* is a program that waits for requests and answers them. A
*client* asks. Your browser is a client; `server.py` is a server. They speak
**HTTP**: the client sends a method (`GET` = "give me", `POST` = "here is some
data") and a path like `/login`; the server replies with a status code (`200`
OK, `401` not logged in, `404` not found) and a body.

**In our code.** `server.py`, class `Handler`: `do_GET` and `do_POST` look at
the path and decide what to answer. That table of "path → action" is called
*routing*.

**Try it.** Pi, new terminal:

```bash
curl -i http://localhost:8080/login | head -5
curl -i http://localhost:8080/nothing-here
```

`-i` shows the headers. You should see `200 OK` first, then `404 Not Found`.

---

## 2. Ports, and who may connect

**Idea.** One computer runs many servers; a *port* number tells them apart
(SSH 22, the phone's SSH 8022, Ollama 11434, our page 8080). A server also
chooses *which network* it listens on: `127.0.0.1` ("localhost") means "only
this machine", `0.0.0.0` means "any network this machine is on".

**In our code.** `LISTEN_HOST = "0.0.0.0"` in `server.py`, so phones on your
Wi-Fi can reach the page. Ollama on the phone stays on `127.0.0.1`, which is
why we never set `OLLAMA_HOST=0.0.0.0`: it has no password.

**Try it.** Pi:

```bash
ss -tlnp | grep -E '8080|11434'
```

You should see `0.0.0.0:8080` (open to Wi-Fi, but password-protected) and
`127.0.0.1:11434` (the tunnel, only the Pi itself).

---

## 3. A server in the middle (proxy)

**Idea.** The browser never talks to Ollama. It talks to our server, which
checks the password and then forwards the question to Ollama. A program that
forwards requests like this is a *proxy*. It lets us add a lock (the password)
in front of something that has none.

**In our code.** `Handler.chat()` in `server.py` looks up the chosen phone's
address in the phone list (`phone_url()`), sends your messages to its
`/api/chat` and passes the answer back. It accepts only labels from
`phones.conf`, never an address from the browser. It also drops any
message whose role isn't `system`, `user` or `assistant`, so only clean data
reaches Ollama.

**Try it.** Close the SSH tunnel (Ctrl+C in terminal 1) and ask something on
the page. You get "Cannot reach Ollama on node1. Is its SSH tunnel open?". The page
still works; only the part behind it is gone. Open the tunnel again.

---

## 4. Storing a password safely (hashing and salt)

**Idea.** Never store the password itself. Store a *hash*: a one-way
fingerprint. The same password always gives the same hash, but you cannot turn
the hash back into the password. A *salt* (random text mixed in) makes two
equal passwords give different hashes, and running the hash many times
(*rounds*) makes guessing slow.

**In our code.** `users.py` uses PBKDF2 with a random salt and 300,000
rounds and saves only `salt`, `rounds` and `hash` for each person, in
`~/.config/private-ai-chat/users.json`. At login, `server.py` hashes what you
typed the same way and compares.

**Try it.** Pi:

```bash
ls -l ~/.config/private-ai-chat/users.json
python3 -c "import hashlib; print(hashlib.sha256(b'hello').hexdigest()); print(hashlib.sha256(b'hellp').hexdigest())"
```

The file shows `-rw-------`: only you can read it. The two hashes look
completely different although the words differ by one letter. (Don't print
`config.json` here: it holds the cookie key from section 5.)

---

## 5. Staying logged in (cookies and signatures)

**Idea.** HTTP forgets you after each request. After a correct password the
server gives the browser a *cookie*, a small note the browser sends back every
time. Ours says *who* you are, "valid until `<time>`", a random number that
makes each login different, and a *signature* (HMAC) made with a secret key
only the server knows. If anyone edits the note (say, to change the name), the
signature no longer matches.

**In our code.** `make_token()` and `token_user()` in `server.py`. The cookie is
`HttpOnly` (page scripts can't read it) and `SameSite=Strict` (other websites
can't make your browser use it), plus `Secure` once HTTPS is on. It lasts 12
hours. "Log out" puts the cookie on a logged-out list (`revoke()`), so even a
copy of it stops working.

**Try it.** Pi:

```bash
curl -i -X POST http://localhost:8080/api/chat -H 'Content-Type: application/json' -d '{"messages":[]}'
curl -i http://localhost:8080/api/models -H 'Cookie: chat_session=yourname.9999999999.ab.fake'
```

Both answer `401`: no cookie, then a forged one. In a computer's browser
(not the phone), open the page, press F12, Application (Chrome) or Storage
(Firefox) > Cookies, and look at `chat_session`.

---

## 6. Streaming: words as they are made

**Idea.** The model writes one piece at a time (~7 per second on the phone).
Instead of waiting for the whole answer, Ollama sends each piece as soon as it
exists, one JSON object per line (*NDJSON*). We pass each line straight on,
and the page adds it to the screen.

**In our code.** `server.py`, end of `chat()`: the loop
`for line in upstream: self.wfile.write(line)`. `static/app.js`, `ask()`:
`reader.read()` gets each chunk and adds `part.message.content` to the bubble.

**Try it.** With the tunnel open, Pi:

```bash
curl -N http://localhost:11434/api/chat -d '{"model":"gemma3:1b","messages":[{"role":"user","content":"Count to five"}]}'
```

`-N` turns off buffering. Watch lines appear one by one; the last one has
`"done":true` and the timing numbers the page shows as tokens/s.

---

## 7. Not trusting input

**Idea.** Anything typed into a page, including what the model writes, could
contain code. If a page inserts it as HTML, the browser might run it (this is
called *XSS*). Servers also get junk, huge or fake requests.

**In our code.**

- `app.js` puts your messages on screen with `textContent`, and `markdown.js`
  builds formatted answers element by element, never with `innerHTML`, so
  text stays text. (`innerHTML` is used only for two fixed icons.)
- The `Content-Security-Policy` header in `send()` tells the browser to run
  only our own script files.
- `read_json()` refuses anything that isn't JSON or is over 200 kB.
- `login()` locks a device out for 60 s after 5 wrong passwords and waits 1 s
  after each wrong one, so guessing is slow.

**Try it.** Type `<b>hello</b>` into the chat. It appears with the angle
brackets, not in bold. Then enter a wrong password 6 times on the login page:
the 6th says "Too many tries. Wait a minute."

---

## 8. One login per person (authentication and authorization)

**Idea.** Two different questions. *Authentication* asks "who are you?": the
name and password at the login page. *Authorization* asks "what may you
see?": here, only your own chats and Memory. A login is only useful if every
later request is checked against it, so the server must decide whose files to
open from the signed cookie, never from anything the browser could just type.

**In our code.** `users.py` keeps one hash per person in `users.json`. At
login, `check_password()` returns the person's name, and `make_token(name)`
signs that name into the cookie. On every request, `Handler.user()` reads the
name back out of the checked cookie, and every `store.py` function needs that
name to find the person's own folder, `users/NAME/`. A chat id from another
person's folder simply isn't found (404). Names may only use `a-z 0-9 - _`,
so a name can never be a path like `../siliman`. A wrong name and a wrong
password get the same answer, so strangers can't learn which names exist.

**Try it.** Pi: add a test person, log in as them on another browser, and
check that the chat list and Settings > Memory are empty. Then remove them:

```bash
python3 webchat/users.py add testfriend --same-password-as YOURNAME
python3 webchat/users.py remove testfriend
```

After `remove`, reload their page: it goes back to the login page.

**Registering and forgot password.** With `users.py signup on`, the login
page offers **Create an account**. `register()` in `users.py` checks the
name, the password length and the security question, then saves the
password's hash *and the answer's hash*, so the answer is protected like a
password. **Forgot password?** is two steps: `/api/forgot/question` shows the
question, and `/api/forgot` checks the answer with the same slow hash and
sets a new password with a new salt, which logs old cookies out. Wrong answers
use the same 5-tries-a-minute limit as wrong passwords. The weak spot: an
answer is usually easier to guess than a password, which is why the owner's
`users.py password NAME` on the Pi stays as the safe way back in.

---

## What this doesn't protect yet

- The page uses `http`, so on the Wi-Fi the traffic isn't encrypted. That is
  fine at home to start; `https`, or a VPN like Tailscale for use away from
  home, is a later step.
- "Log out" ends that device's session on the server too. To log one person
  out of *every* device, change their password with `users.py password NAME`:
  their cookies were signed with the old salt, so they all stop working.
- People who share one password can type each other's names. Separate
  passwords are what make chats truly private.

## A good habit

When something new is added, open the file and find the function named in
this note before running it. Reading code you're about to run is the most
useful security habit there is.
