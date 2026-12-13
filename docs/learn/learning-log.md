# Learning log

One short "what you learned" note per piece of work in this project. Newest
first. Each note says the concept, how we built it, and one thing to try.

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

<!-- Next notes: SSH keys only, auto-start, web chat page. Add each when its
     work is merged. -->
