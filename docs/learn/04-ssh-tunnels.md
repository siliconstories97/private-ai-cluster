# 4. SSH tunnels (port forwarding)

## The idea in plain words

Ollama on the phone only accepts visitors from the phone itself
(`localhost`). The Pi is a different device, so it is not allowed in.

An **SSH tunnel** fixes that. The Pi opens a door on *its own* localhost.
Anything that walks through that door is carried inside the encrypted SSH
connection to the phone, and comes out on the *phone's* localhost. To Ollama,
the visitor looks local, so it is let in.

```text
        Pi                                          Phone
  curl --> localhost:11434                          localhost:11434 --> Ollama
              |                                          ^
              +===== encrypted SSH, Wi-Fi, port 8022 ====+
```

This is called **local port forwarding**, and it is the `-L` option:

```text
ssh -L 11434:localhost:11434 node1
       |        |        |
       |        |        +-- port on the far side
       |        +----------- host, as seen from the phone ("the phone itself")
       +-------------------- port to open on the Pi
```

The tunnel only exists while that `ssh` command keeps running. (`node1` is
the short name for a phone in `~/.ssh/config`; use your phone's label.)

## How this project uses it

By hand, with key login set up:

```bash
ssh -N -L 11434:localhost:11434 node1
```

- `-N` means "no shell, just hold the tunnel open". The terminal looks frozen;
  that is normal. Ctrl+C closes the tunnel.
- If port 11434 is already used on the Pi, change only the **first** number,
  for example `-L 11435:localhost:11434`, and use `localhost:11435` in `curl`.
- **Several phones:** each one gets its own entrance number on the Pi, while
  the far side is always 11434. For example node1 on 11434, node2 on 11435,
  node3 on 11436. Two tunnels can't share one entrance. Chapter 7 shows how.

The auto-start service (chapter 5) runs the same tunnel for you, and writes
the first part as `127.0.0.1:11434`. That makes sure the entrance on the Pi
is also "this device only", so other devices on your Wi-Fi cannot use the Pi
as a back door to the model.

## Try it yourself

**Goal:** prove the tunnel is the only way in, and move its entrance.

1. **Pi:** with no tunnel running, try Ollama directly on the phone's IP.

   ```bash
   curl --max-time 5 http://PHONE_IP:11434/api/tags
   ```

   **You should see** `Connection refused` (or a timeout). Good: Ollama is not
   on the Wi-Fi.

2. **Pi:** open a tunnel with a different entrance number.

   ```bash
   ssh -N -L 12345:localhost:11434 node1
   ```

   Leave it running. In a **second** Pi terminal:

   ```bash
   curl http://localhost:12345/api/tags
   ```

   **You should see** the model list JSON. The number on the Pi side is your
   choice; the phone side stays 11434.

3. **Pi:** press Ctrl+C in the first terminal, then run the `curl` again.
   **You should see** `Connection refused`. The door disappears with the
   tunnel.

**Bonus:** if the auto-start service from chapter 5 is installed, stop it
first with `sudo systemctl stop ai-tunnel@node1`, and start it again
afterwards with `sudo systemctl start ai-tunnel@node1`.
