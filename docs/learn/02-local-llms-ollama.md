# 2. Local AI models and Ollama

## The idea in plain words

**A language model** (LLM) is a very large file of numbers, learned from lots
of text. Given some words, it predicts the next word, again and again. That is
how it writes an answer.

- **Parameters** are those learned numbers. `gemma3:1b` has about 1 billion.
  More parameters usually means smarter answers, but also more memory and
  slower answers.
- **Tokens** are the pieces the model reads and writes: a short word, or part
  of a longer one. Speed is measured in *tokens per second*.
- **Local** means the model runs on your own device. Your questions never
  leave your home, and it works without internet.

**Ollama** is a program that downloads models, loads them into memory and
answers questions. It is a **server**: it starts, then waits on port 11434 for
requests. Programs talk to it through an **API**: they send a small JSON
message over HTTP (the same language web pages use) and get JSON back.

## How this project uses it

On the phone, in Termux:

```bash
ollama serve           # start the server, it waits on localhost:11434
ollama pull gemma3:1b  # download the model (about 800 MB)
ollama run gemma3:1b   # chat with it directly in the terminal
```

From the Pi, through the tunnel, a program asks a question like this:

```bash
curl http://localhost:11434/api/generate -d '{"model":"gemma3:1b","prompt":"Explain SSH in two lines","stream":false}'
```

Reading that command piece by piece:

| Piece | Meaning |
| --- | --- |
| `curl` | A tool that sends web requests from the terminal |
| `http://localhost:11434` | Where to send it: port 11434 on this device |
| `/api/generate` | Which Ollama feature: "generate an answer" |
| `-d '{...}'` | The data to send, in JSON |
| `"stream":false` | "Send the whole answer at once, not word by word" |

Our first test took about 8.8 seconds: 3.3 seconds to load the model into
memory, then about 7 tokens per second. The next task in the plan is to
compare this 1B model with a bigger one.

## Try it yourself

**Goal:** see the API, and see streaming with your own eyes.

1. **Pi, with the tunnel open:** list the models the phone has.

   ```bash
   curl http://localhost:11434/api/tags
   ```

   **You should see** JSON that contains `"name":"gemma3:1b"`.

2. **Pi:** ask a question with streaming on.

   ```bash
   curl http://localhost:11434/api/generate -d '{"model":"gemma3:1b","prompt":"Name three planets"}'
   ```

   **You should see** many short lines appear one by one, each with a
   `"response"` holding a token. The last line has `"done":true` and timing
   numbers. This is how the chat page shows words as they are written.

3. **Pi:** in that last line, find `eval_count` (tokens written) and
   `eval_duration` (time in nanoseconds; divide by 1,000,000,000 for
   seconds). Work out the tokens per second yourself.

4. **Phone, in Termux:** see how much memory the model uses while loaded.

   ```bash
   ollama ps
   ```

   **You should see** `gemma3:1b` with its size and how long it stays loaded.
   Chapter [8](08-real-devices.md) explains every column, and how much
   room is left for a bigger model.

**Why only the CPU?** The phone's Mali GPU isn't supported by Ollama in
Termux, so `ollama ps` says `100% CPU`. Chapter [8](08-real-devices.md)
explains why, and why a GPU would help less than you'd think.
