# 6. The web chat page

## The idea in plain words

**A web server** is a program that waits on a port for a browser to ask for
something, and answers. The conversation is **HTTP**:

```text
Browser:  GET /  HTTP/1.1            "please send me the main page"
Server:   HTTP/1.1 200 OK            "here it is" (then the HTML)

Browser:  POST /login                "here is a password"
Server:   HTTP/1.1 302 Found         "correct, go to the chat page"
          Set-Cookie: session=...    "and keep this ticket"
```

- **GET** asks for something. **POST** sends something (a form, a question).
- The **status code** says how it went: `200` OK, `302` go elsewhere,
  `401`/`403` not allowed, `404` not found, `500` the server broke.

**Logins and cookies.** HTTP forgets you between requests. So after you log
in, the server gives the browser a **cookie**: a small ticket the browser
sends back with every later request. To stop people forging tickets, the
server **signs** the cookie with a secret only it knows. If anyone changes
even one letter, the signature no longer matches and the server refuses it.

**Storing the password safely.** The server never saves your password as
plain text. It saves a **hash**: the result of a one-way scramble. At login it
scrambles what you typed the same way and compares. If someone steals the
file, they still don't have your password.

**Slowing down guessers.** After a few wrong passwords, the server stops
accepting logins for a short time. Guessing becomes very slow.

**Streaming.** Waiting 10 seconds for a whole answer feels broken. Instead,
the server passes along each word as Ollama writes it, and the page adds it
to the screen right away. You saw this raw in chapter 2's exercise.

## How this project uses it

The page lives in `webchat/` and runs on the Pi with the Python that is
already installed. Its setup steps are in `webchat/README.md`.

```text
Browser --(password, then cookie)--> Python server on Pi --> localhost:11434
                                                           (the SSH tunnel)
```

What it does, using the ideas above:

- Every page and API needs a valid, signed login cookie.
- The password is stored as a hash, set up with a small script that refuses
  passwords shorter than 5 characters (lowered from 10 for testing).
- After 5 wrong passwords, logins are locked for 1 minute.
- Answers stream from Ollama to your screen word by word, and there is a Stop
  button.
- What you type is shown as plain text, never run as code, so a message can't
  attack the page.
- The server log never records your chat text.
- While the phone works, a **Thinking** animation with a timer shows that
  something is happening. By default the whole answer then appears at once;
  Settings can switch to word by word.
- Answers are formatted from **Markdown** (see below) by `markdown.js`,
  which builds page elements one by one and never inserts raw HTML.

**Waiting feels shorter when you can see progress.** The phone writes about
7 words a second whatever the page does. A page can't make the model faster,
but it can make waiting feel better: show at once that the question arrived,
show a timer, then show the answer. "All at once" means you see nothing for
longer but then read a finished answer; "word by word" means you start
reading sooner. Same total time.

**Memory.** The model keeps nothing between questions. Each time, the page
sends the conversation so far. Saved chats are files on the Pi, so the iPad
and the phone see the same list. The Memory list is sent first, as a hidden
*system prompt*, in every chat. Only the newest messages that fit in the
model's *context window* are sent; the full chat stays saved.

**Markdown** is how models format text: `**bold**`, `` `code` ``, lines
starting with `-` or `1.` for lists, and three backticks around a code
block. The page turns those symbols into real bold text, lists and code
boxes.

## Try it yourself

**Goal:** watch HTTP, cookies and hashing happen.

1. **Pi:** make a tiny web server of your own and visit it.

   ```bash
   mkdir -p ~/web-practice && cd ~/web-practice
   echo '<h1>Hello from my Pi</h1>' > index.html
   python3 -m http.server 8000 --bind 127.0.0.1
   ```

   Open `http://localhost:8000` in the Pi's browser. **You should see** the
   heading, and in the terminal a line like `"GET / HTTP/1.1" 200`.
   Now try `http://localhost:8000/nothing`: the terminal shows `404`.
   Press Ctrl+C to stop it.

2. **Pi:** see the raw HTTP conversation with `curl -i` (`-i` shows the
   headers). With the chat page running:

   ```bash
   curl -i http://localhost:8080/
   ```

   The chat page uses port 8080 (or the `CHAT_PORT` you set). **You should
   see** `HTTP/1.0 303 See Other` and `Location: /login`: without a cookie
   you are sent to the login page. Try `curl -i http://localhost:8080/api/phones`
   too: the API answers `401` and `Please log in`.

3. **Pi:** see that a hash is one-way. Two nearly equal texts give totally
   different results.

   ```bash
   echo -n "password1" | sha256sum
   echo -n "password2" | sha256sum
   ```

   **You should see** two long codes with nothing in common. Real password
   storage uses a slower hash with a random "salt", so the same password
   gives a different code on every system.

4. **Your browser:** log in to the chat page, then open the browser's
   developer tools (F12) > Application (or Storage) > Cookies. **You should
   see** the session cookie. Change one character of its value, reload the
   page, and you are sent back to the login page: the signature caught it.

5. **Your browser:** in the chat page, open Settings (gear), choose **Word by
   word**, and ask "List 3 uses of a Raspberry Pi". Then switch back to **All
   at once** and ask again. Compare the time under each answer: about the
   same. Which one *felt* faster?

6. Clean up: `rm -r ~/web-practice`.
