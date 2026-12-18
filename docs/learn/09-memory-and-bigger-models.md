# 9. Memory, and fitting a bigger model on the phone

## The idea in plain words

**RAM is the model's desk.** While a model answers, the whole model must lie
open on the desk (RAM), because it reads all of it for every single word it
writes. If the desk is too small, the model can't work, or Android starts
throwing other things off the desk, sometimes Termux itself.

**"8 GB" is the size of the chips, not of the desk you get.** Before Linux
starts, the phone's hardware keeps a slice for the modem, the graphics chip
and security parts. node1 shows 7.3 GiB in total. Then Android itself takes
its share: the screen, the launcher, Google and OnePlus services. What's left
is the **available** number in `free -h`.

**Three things decide how much RAM a model needs:**

1. **Parameters × bits per parameter.** An 8B model has 8 billion numbers.
   Stored at full precision (16 bits each) that's 16 GB. **Quantization**
   rounds each number to fewer bits. Q4 means about 4.5 bits per number on
   average, so about 4.9 GB. Q3 is smaller and a little less clever. It's like
   saving a photo as a smaller JPEG: it looks nearly the same until you
   squeeze too hard.
2. **The context window.** The model keeps notes about every token of the
   conversation so far, the **KV cache**. For `llama3.1:8b` that's about
   128 KB per token: 2048 tokens is about 0.25 GB, 4096 tokens about 0.5 GB.
   Storing those notes in 8 bits instead of 16 halves it.
3. **Ollama itself**, about 0.3 GB.

**Why bigger models are slower.** To write one token, the phone reads the
whole model from RAM once. RAM speed is fixed, so a model 6 times bigger
writes about 6 times slower. That's why RAM is only half the story: an 8B
model that fits may still only write 1 or 2 tokens a second.

**What "rooting" means.** Android keeps apps, including Termux, in a locked
room: they can't change the system. **Root** is the master key: full control,
including deleting system services and changing how Android chooses what to
kill when memory runs out. To get root, you first **unlock the bootloader**,
the small program that starts the phone and checks that the system is
genuine. Unlocking erases the phone, on purpose, so a thief can't use it to
read your data.

**ADB, the middle way.** ADB (Android Debug Bridge) is a developer tool that
gets more power than an app but less than root. It can remove apps for your
user (they stay on the system, so they can come back) and change some hidden
settings. No unlock, no wipe.

**Why not just install Linux?** Linux needs drivers for each part of the
phone: Wi-Fi, screen, charging. For MediaTek phones like the Nord 2, most of
those drivers exist only inside Android's own old kernel, so a pure Linux
system gets only the basics working, and a server without Wi-Fi is no server.

## How this project uses it

The research and the plan are in
[docs/guides/max-ram.md](../guides/max-ram.md). In short:

- Real limit on node1 (measured): 7.3 GiB total, 4.2 GiB available with no
  model loaded. Android and its apps hold about 3 GiB.
- Free and safe first (Path A): a shorter context, an 8-bit KV cache, one
  model at a time, ADB debloat, and turning off Android's "phantom process
  killer" so it stops killing `ollama serve`. Expected: about 5 GB
  available. An 8B model at Q3 (about 4.5 GB) fits first; `llama3.1:8b` at
  Q4 (about 5.4 GB) needs about 1 GB freed.
- Root is a later option, preferably on a spare phone: about 0.5 GB more, at
  the cost of a wipe and some brick risk.

The sum for `llama3.1:8b` with a 2048-token context:

| Part | Size |
| --- | --- |
| Model file at Q4_K_M | 4.9 GB |
| KV cache, 2048 tokens, 16-bit | 0.25 GB (0.13 GB in 8-bit) |
| Ollama | about 0.3 GB |
| **Total** | **about 5.4 GB** |

## Try it yourself

1. **Pi: find the real size of the desk.**
   `ssh node1 'head -3 /proc/meminfo'`.
   **You should see** `MemTotal` around 7,600,000 kB (that's 7.3 GiB) and
   `MemAvailable`. Divide by 1,048,576 to get GiB. Why isn't it 8?

2. **Pi: watch a model take its seat.** With nothing loaded
   (`ssh node1 ollama ps` shows no model), run `ssh node1 free -h` and write
   down `available`. Ask `gemma3:4b` a question in the chat page, then run
   `ssh node1 'ollama ps; free -h'` again. **You should see** `available`
   drop by about the SIZE that `ollama ps` shows. Predict first: will it drop
   by more or less than the 3.3 GB download size? (Hint: the KV cache.)

3. **Pen and paper: will it fit?** Work out the KV cache of `llama3.1:8b`
   at 8192 tokens (128 KB per token). Then add the model file and Ollama.
   Would that fit in 5.5 GB? What context length is the largest that fits?

4. **Pi: see the context size change.** Ask a question with a smaller
   context through the tunnel:
   `curl http://localhost:11434/api/generate -d '{"model":"gemma3:4b","prompt":"Hi","stream":false,"options":{"num_ctx":2048}}'`
   then `ssh node1 ollama ps`. **You should see** `CONTEXT 2048` and a
   slightly smaller SIZE than with 4096.
