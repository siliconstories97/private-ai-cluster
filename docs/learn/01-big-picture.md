# 1. The big picture

## The idea in plain words

You have two small computers:

- **The phone** (OnePlus Nord 2) is the *brain*. It has 8 GB of memory and a
  fast processor, so it runs the AI model.
- **The Raspberry Pi** is the *front desk*. It is the computer you sit at, and
  later it will serve the chat page to your browser.

They talk over your home Wi-Fi. But the AI program on the phone has **no
password**, so we never let it listen on the Wi-Fi. Instead, the Pi reaches it
through an encrypted pipe called an **SSH tunnel**.

## How this project puts it together

```text
  Your browser                Raspberry Pi                    Phone (Termux)
 (Pi or laptop)
                       +-----------------------+         +----------------------+
  http://...:8080 ---> | web chat page (Python)|         |  Ollama  (port 11434)|
     password          |          |            |         |     ^   localhost    |
                       |          v            |         |     |   only         |
                       | localhost:11434 ======== SSH ====> sshd (port 8022)     |
                       |   (tunnel entrance)   | tunnel  |                      |
                       +-----------------------+         +----------------------+
```

Follow one question through the system:

1. You type a question in the chat page in your browser.
2. The chat page program on the Pi sends it to `localhost:11434` **on the Pi**.
3. That port is the entrance of the SSH tunnel. SSH carries the question,
   encrypted, over Wi-Fi to the phone's SSH server on port 8022.
4. On the phone, SSH hands it to Ollama on the phone's own `localhost:11434`.
5. Ollama runs the `gemma3:1b` model and sends the answer back the same way,
   word by word.

**More phones later.** Each extra phone gets a label (`node1`, `node2`, ...),
its own tunnel and its own entrance number on the Pi (11434, 11435, ...). The
picture above simply repeats once per phone. Chapter 7 explains how.

Each layer has one job, and each one has its own chapter:

| Layer | Job | Chapter |
| --- | --- | --- |
| Ollama + model | Think up the answer | [2](02-local-llms-ollama.md) |
| SSH with keys | Prove the Pi is allowed in | [3](03-ssh-and-keys.md) |
| SSH tunnel | Carry the request safely | [4](04-ssh-tunnels.md) |
| Termux:Boot, systemd, autossh | Start it all after a reboot | [5](05-auto-start.md) |
| Web chat page | Give you a friendly, password-protected page | [6](06-web-chat.md) |
| Labels, a phone list, templates | Grow from one phone to several | [7](07-many-phones.md) |

**Why not just open Ollama to the Wi-Fi?** Setting `OLLAMA_HOST=0.0.0.0`
would make it listen on the Wi-Fi, and anyone on the network (a guest, a
smart TV with a bug) could use your model with no password. Keeping it on
`localhost` and using SSH means only someone with your SSH key gets in.

## Try it yourself

**Goal:** see the "doors" (ports) for yourself, and which ones are locked.

1. **Phone, in Termux:** knock on Ollama's door from the phone itself.

   ```bash
   curl http://localhost:11434
   ```

   **You should see** `Ollama is running`.

   Now knock on the same door using the phone's Wi-Fi address (find it in
   Android Settings > Wi-Fi > your network), the way another device would:

   ```bash
   curl --max-time 5 http://PHONE_IP:11434
   ```

   **You should see** `Connection refused`. Same phone, same port, but Ollama
   only answers visitors who come from `localhost`. That difference is the
   whole security design.

2. **Pi:** list the doors open on the Pi while the tunnel is open.

   ```bash
   ss -tln
   ```

   **You should see** a line with `127.0.0.1:11434`. On the Pi, that is the
   tunnel entrance, not Ollama itself. You may also see `0.0.0.0:22`: that
   is the Pi's own SSH server.

**Question to think about:** why is it fine for port 8022 to be open to the
Wi-Fi, but not port 11434? (Answer in chapter 3.)
