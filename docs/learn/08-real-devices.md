# 8. Living with real devices: errors, Android and the phone's resources

Everything in chapters 1 to 7 was first tested on stand-ins. This chapter
collects what we learned when it met the real phone and Pi.

## The idea in plain words

**Errors are clues.** A failed command almost always says *which part* went
wrong, if you know how to read it. Most of the time the system works, but
one layer (the phone, SSH, the tunnel, Ollama, the chat page) is down.

**Android is not a normal Linux computer.** Termux gives you a Linux
terminal, but Android still decides what an app may see and how long it may
run. It hides parts of the network from apps, and it stops apps that it
thinks waste battery.

**A phone has limited memory, and memory decides which model fits.** The
model must sit in RAM while it answers, so "how much RAM is free?" is the
question behind every "can I run a bigger model?".

## How this project meets it

### Finding the phone's address and username

- **Username:** run `whoami` in Termux. It looks like `u0_a269`.
- **IP address:** Android Settings > Wi-Fi > tap your network. (Settings >
  About phone > Status also shows it.)
- **On the Pi:** `hostname -I` prints the Pi's own address. The first number
  is the one to open the chat page from other devices, such as
  `http://192.168.0.219:8080`.

**Why `ifconfig` misbehaves in Termux.** Since Android 10, normal apps may
not read the full list of network interfaces, for privacy. So `ifconfig` and
`ip addr` in Termux print warnings, `Permission denied`, or leave out
`wlan0`. Nothing is broken; Android is hiding it. Use Settings instead.

**Keep the IP from changing.** In the router, reserve the phone's IP (often
called "DHCP reservation"). On the phone, turn off **random MAC** for your
home Wi-Fi (Settings > Wi-Fi > your network > Privacy), or the router may see
a "new" device and give it a new IP. If the IP does change, edit `HostName`
under `Host node1` in `~/.ssh/config` on the Pi.

### Reading connection errors

| What you see | What it means | Which layer | First thing to try |
| --- | --- | --- | --- |
| `Connection refused` | The device answered, but nothing listens on that port | The program (sshd or Ollama) | On the phone, in Termux: `sshd` |
| `No route to host` | The device is not on the network at all | The phone or Wi-Fi | Is the phone on, and on the same Wi-Fi? |
| `Connection timed out` | Nobody answered in time | Wrong IP, or the phone is asleep | Check the IP in Settings |
| `Permission denied (publickey)` | Reached the phone, but the key was refused | SSH login | Chapter 3, exercise 6 |
| `Could not resolve hostname node1` | SSH doesn't know that label | `~/.ssh/config` on the Pi | `grep -A6 "Host node1" ~/.ssh/config` |
| `Address already in use` (`Errno 98`) | Another program already holds that port on *this* device | A second copy is running | `sudo ss -ltnp \| grep PORT` shows who |
| `502` lines in the chat page's log | The page works, but the phone behind it doesn't answer | Tunnel or phone | `ai-status` |
| `status=127` in `journalctl` | A command the service needs is not installed | The Pi | Install it (chapter 5's autossh lesson) |

Notice the difference between the first two. *Refused* means the phone is
there and said "no one here by that name". *No route to host* means the Pi
couldn't find the phone at all. We met both on 13 Dec 2026: the first when Android
had stopped Termux, the second when the phone was switched off.

And one trap that gives **no** error: if another program holds the tunnel's
port, something answers, but it's the wrong thing. That is how the Pi's own
Ollama made node1 look "up" with the phone switched off (chapter 7). A good
check asks "is it the *right* someone?".

### When Android stops Termux

Signs: `ssh node1` says `Connection refused`, `ai-status` says DOWN, and on
the phone Termux shows a fresh prompt or has closed. Android stopped it to
save battery.

What keeps it alive:

1. Android Settings > Apps > Termux > Battery > **Unrestricted** (and the same
   for Termux:Boot).
2. `termux-wake-lock`. Termux then shows a "wake lock held" notification.
3. The phone on its charger.
4. Auto-start (chapter 5), so that if it does stop, a reboot brings it back.

To restart by hand, in Termux on the phone:

```bash
termux-wake-lock
sshd
pgrep ollama || (nohup ollama serve > ~/ollama.log 2>&1 &)
```

The `||` means "only if the left side failed": start Ollama only if
`pgrep` found no Ollama running.

### Watching the phone's memory and CPU

From the Pi, over SSH, while the model is answering:

```bash
ssh node1 'ollama ps; free -h'
```

Real output from node1:

```text
NAME         ID              SIZE      PROCESSOR    CONTEXT    RUNNER      UNTIL
gemma3:1b    97558784bdc9    1.2 GB    100% CPU     4096       llamacpp    4 minutes from now
               total        used        free      shared  buff/cache   available
Mem:           7.3Gi       3.7Gi       134Mi        17Mi       3.6Gi       3.6Gi
Swap:          7.5Gi       762Mi       6.8Gi
```

Reading `ollama ps`:

- **SIZE 1.2 GB:** the model's room in RAM while loaded.
- **PROCESSOR 100% CPU:** it runs on the processor only (see the GPU section).
- **CONTEXT 4096:** how many tokens of the conversation it can keep in mind.
- **UNTIL 4 minutes from now:** Ollama unloads a model after 5 idle minutes.
  That is why the first answer after a break is slower: it must load again.

Reading `free -h`:

- **total 7.3Gi:** all the RAM (the "8 GB" phone, minus what the hardware
  keeps).
- **free 134Mi** looks scary but isn't. Linux uses spare RAM as a file cache
  (**buff/cache**) and hands it back when needed.
- **available 3.6Gi** is the number that matters: room for a bigger model.
- **Swap** on Android is compressed memory in RAM (zram). A little use is
  normal.

So a ~2 GB model (like a 3B model) fits comfortably, and ~3.3 GB
(`gemma3:4b`) fits, but tightly.

For a live view, `htop` (`pkg install htop` once). Press `F6` and choose
`PERCENT_CPU` to put the busiest program on top, and `q` to quit. Android
hides other apps from Termux, so you mostly see Termux's own programs, which
is fine, because Ollama is one of them.

### Why Ollama can't use the phone's GPU

The Nord 2 has a MediaTek chip with an Arm **Mali** GPU.

- Ollama's GPU support is built for desktop graphics: NVIDIA, AMD and Apple
  chips, with Vulkan support still marked experimental. The Termux build runs
  on the CPU.
- Termux is a normal Android app, with limited access to GPU drivers.
- llama.cpp (the engine inside Ollama) has Vulkan and OpenCL options for
  phones, but they are tuned mostly for Qualcomm Adreno GPUs. On Mali they
  are often unstable, or even slower than the CPU.
- **Writing** an answer is mostly limited by how fast memory moves data, and
  on a phone the CPU and GPU share the same memory. So even a working GPU
  would help less than you'd expect.

The phone's AI chip (NPU) needs MediaTek's own tools, which Ollama doesn't
use. Practical speed-ups instead: smaller or more compressed models, keeping
the model loaded, and spreading users across several phones.

## Try it yourself

1. **Pi:** make each error on purpose, and read it.

   - Phone on, but in Termux run `pkill sshd`. Then on the Pi:
     `ssh node1 true`. **You should see** `Connection refused`. Start it
     again with `sshd` in Termux.
   - Put the phone in airplane mode. On the Pi: `ssh node1 true`. **You
     should see** `No route to host` or a timeout. Turn airplane mode off.
   - On the Pi: `ssh nosuchphone true`. **You should see** `Could not resolve
     hostname nosuchphone`.

2. **Pi:** watch memory change. Run `ssh node1 free -h` with no model loaded
   (wait 5 minutes after the last chat, or check `ollama ps` shows nothing).
   Then ask a question in the chat page and run it again. **You should see**
   `available` drop by about 1.2 GB while gemma3:1b is loaded.

3. **Pi:** watch the CPU work. In one window:
   `ssh -t node1 htop` (the `-t` gives `htop` a proper screen). In the chat
   page, ask "Explain how the internet works in 300 words". **You should
   see** `ollama` jump to the top with high CPU on all cores, then drop when
   the answer ends.

4. **Predict, then check:** the first answer after a 10-minute break is
   slower than the second. Why? (Hint: `UNTIL` in `ollama ps`.)

5. **Pi:** add your own shortcut. Add an alias to `~/.bashrc`, reload it, and
   use it:

   ```bash
   echo "alias termux='ssh node1'" >> ~/.bashrc
   source ~/.bashrc
   termux
   ```

   **You should see** the Termux welcome text. Type `exit` to come back.
