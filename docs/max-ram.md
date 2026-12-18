# Getting the most RAM out of node1 (OnePlus Nord 2) for bigger models

_Research and plan, 18 December 2026. Nothing in here has been done to the
phone yet. Every step that changes the phone needs your OK first._

The concepts behind this page (RAM, "available" memory, quantization, the
context window, root and the bootloader) are explained in plain words in
[docs/learn/09-memory-and-bigger-models.md](learn/09-memory-and-bigger-models.md).
Read that first if any word here is new.

## The short answer

- **7 GB free is not possible on any operating system.** The phone has 8 GB
  of RAM chips, but the hardware keeps some for the modem, the GPU and
  security parts before Linux even starts. Linux on node1 sees **7.3 GiB in
  total** (`free -h`, chapter 8). The kernel itself needs a few hundred MB on
  top of that.
- **What you can realistically get:**

  | Setup | RAM available for the model | Wipes the phone? | Undo |
  | --- | --- | --- | --- |
  | Today (stock Android, nothing changed) | about 4.5 to 5 GB | no | nothing to undo |
  | Stock Android + Ollama settings + debloat through ADB (no root) | about 5 to 5.5 GB (estimate, to be measured) | **no** | one command per app |
  | Unlocked bootloader + root + deeper debloat | about 5.5 to 6 GB (estimate) | **yes** (unlocking erases everything) | flash the stock boot image, relock (tricky) |
  | Pure Linux (postmarketOS) | about 6.5 GB in theory | yes | reflash stock with MediaTek tools |

- **An 8B model needs about 5 to 5.5 GB** at Q4 with a short context, so the
  no-root route is just enough if you measure carefully, and root gives a
  little safety margin.
- **The bigger wall is speed, not RAM.** Writing an answer is limited by how
  fast the phone can read the whole model from memory for every word.
  `gemma3:1b` (about 0.8 GB) gave about 7 tokens per second, so an 8B model
  (about 5 GB) will likely give **about 1 to 1.5 tokens per second**: a
  200-word answer takes around 3 minutes. Worth trying, but expect it to feel
  slow.

**Recommendation:** do Path A below first (no wipe, fully reversible), then
measure. Only think about Path B if Path A leaves you just short, and then
preferably on one of the spare phones, not on node1 which already works.

## The options compared

### Option 1: pure Linux (postmarketOS, Ubuntu Touch): not realistic

- **postmarketOS** has a wiki page for the Nord 2 (`oneplus-denniz`), but it
  is a community port on the phone's old vendor kernel: only the basics
  work, and Wi-Fi, which a server needs, is not reliable.
  [postmarketOS wiki: Nord 2](https://wiki.postmarketos.org/wiki/OnePlus_Nord_2_5G_(oneplus-denniz))
- **Ubuntu Touch** had a Nord 2 port, but only on the old 16.04 "xenial"
  release, which the project marks obsolete, with the last device build from
  2023. It also runs Android's drivers underneath (through "Halium"), so it
  would not free much RAM anyway.
  [Ubuntu Touch devices: denniz](https://devices.ubuntu-touch.io/device/denniz/release/xenial)
- Why it's so hard: OnePlus published kernel source for the Nord 2 that
  developers report as broken and incomplete, and MediaTek chips have little
  support in the normal Linux kernel.
  [PiunikaWeb report](https://piunikaweb.com/blog/oneplus-nord-2-5g-broken-kernel-source-code-frustrating-rom-community)

### Option 2: a lighter custom Android ROM: none maintained

- LineageOS has **no official build** for the Nord 2 (`denniz`).
- The unofficial ROMs (Project Elixir, AospExtended, Pixel Experience) are
  Android 12/13 builds from 2022 to 2023 and are no longer updated.
- Generic system images (GSIs) boot on the Nord 2, but users report broken
  parts such as the fingerprint reader and some cameras.
  [XDA GSI status thread](https://forum.xda-developers.com/t/gsis-status-boot-dump.4316479/post-85444785)
- So you'd wipe the phone for an old, unmaintained, partly broken system that
  saves little more RAM than rooting the stock one. Not worth it.

### Option 3: unlock the bootloader and root (Magisk): possible, with real risks

- **How it goes:** turn on OEM unlocking, `fastboot flashing unlock` (this
  **erases the phone**), patch the stock boot image with the Magisk app, flash
  it with `fastboot flash boot`.
  [Nord 2 unlock and root notes (Giovix92)](https://gist.github.com/Giovix92/c7e69123dbc51adf3f3a26f9c3c0208e)
- **What root adds over Path A:** removing system services that ADB can't
  touch, a custom low-memory-killer setting so Android kills other things
  before Termux, and turning off OnePlus's battery killers for good.
  Estimate: about 0.5 GB more than Path A.
- **Risks:**
  - **Data wipe** when unlocking. Termux, the models, the SSH keys and the
    boot script are all gone and must be set up again.
  - **Brick risk.** On newer OxygenOS builds, users report needing to
    **downgrade to Android 11 first** before unlocking works. Downgrading
    MediaTek phones is the step where bricks happen. A full backup with
    MTKClient is the safety net, and the guide warns never to flash the
    `nvram`, `nvdata`, `persist` and similar partitions (they hold the IMEI
    and Wi-Fi MAC address).
  - **Banking and payment apps** may refuse to run on a rooted phone (Play
    Integrity checks). On a spare server phone that doesn't matter.
  - **Warranty:** unlocking voids OnePlus's warranty. The Nord 2 (2021) is
    almost certainly out of warranty already.
  - **No more updates:** the Nord 2 stopped at OxygenOS 13 anyway.
- **Undo:** flash the backed-up stock `boot.img` to unroot. Relocking
  (`fastboot flashing lock`) is described as tricky: it can show "boot image
  destroyed" until the stock dtbo, recovery, vbmeta and boot images are all
  flashed back.

### Option 4: model-side tricks: free, safe, and the biggest win

These change only how Ollama loads the model, so they are fully reversible.

| Trick | What it saves | Cost |
| --- | --- | --- |
| Shorter context (`num_ctx` 2048 instead of 4096) | about 0.25 GB for an 8B model | the model remembers less of a long chat |
| KV cache in 8-bit (`OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`) | halves the context memory | tiny quality loss |
| One model and one chat at a time (`OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1`) | stops two models or two context copies sitting in RAM | a second chat waits |
| Smaller quantization (Q3_K_M instead of Q4_K_M) | about 0.8 GB for an 8B model | answers get a bit worse |

(The memory numbers are worked out in the learning chapter.)

## Which 7 to 8B model fits

Download sizes from the Ollama library (Q4_K_M):

| Model | Download | Needs in RAM with 2048 context | Verdict |
| --- | --- | --- | --- |
| `llama3.1:8b` | 4.9 GB | about 5.4 GB | **Best first try.** Smallest good 8B, well tested. |
| `qwen3:8b` | 5.2 GB | about 5.7 GB | Smarter at reasoning, but needs root-level free RAM. Turn its "thinking" off, or it writes a long hidden plan first, which is very slow on a phone. |
| `qwen2.5:7b` | 4.7 GB | about 5.2 GB | Good fallback if 8B is just too big. |
| `qwen3.5:9b` | 6.6 GB | over 7 GB | Does not fit on any setup. |

"Needs in RAM" = the file + the context memory + about 0.3 GB for Ollama
itself. These are estimates; the load test in Path A gives the real number.

If `llama3.1:8b` is just too big after Path A, a Q3_K_M version of an 8B model
(about 4 GB) is the next step down, pulled from Hugging Face with
`ollama pull hf.co/...:Q3_K_M`.

## Path A: the recommended plan (no root, no wipe)

Each step is small and has an undo. Nothing here is done yet.

1. **Measure today** (Pi, read-only): `free -h`, `/proc/meminfo`, `ollama ps`,
   Android version and free storage. Then load `gemma3:4b` once and measure
   again, to learn how much RAM a 3.3 GB model really takes.
2. **Ollama settings** (phone, in the boot script `start-ai-server`): add
   `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`,
   `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1`,
   `OLLAMA_CONTEXT_LENGTH=2048` before `ollama serve`.
   Undo: delete those lines and restart Ollama.
3. **Stop Android killing Termux** (ADB, once): Android 12L and 13 have a
   "phantom process killer" that kills programs started by an app, which is
   exactly what `ollama serve` is.
   `adb shell "settings put global settings_enable_monitor_phantom_procs false"`.
   Undo: `adb shell settings delete global settings_enable_monitor_phantom_procs`.
   [Android docs by Termux's developer](https://github.com/agnostic-apollo/Android-Docs/blob/master/en/docs/apps/processes/phantom-cached-and-empty-processes.md)
4. **Debloat through ADB, without root:** remove apps the server doesn't need
   (OnePlus extras, games, social apps, Google apps you don't use) for the
   main user only, with `adb shell pm uninstall -k --user 0 PACKAGE`. The app
   stays in the system partition, so it can always come back with
   `adb shell cmd package install-existing PACKAGE`. We'd go through the list
   of installed packages together first and keep anything to do with Wi-Fi,
   the launcher, settings, the keyboard and Termux.
5. **Measure again**, then pull `llama3.1:8b` (in Termux with
   `termux-wake-lock`, phone on charger) and run the same test question.
   Record RAM, load time and tokens per second in the tracker.

**Where ADB runs:** the phone's own Termux can run `adb` against itself with
"Wireless debugging" (`pkg install android-tools`, no sudo needed). Or the Pi
can, after `sudo apt install adb`, which needs your sudo password, so that one
would be yours to type.

## Path B: only if Path A leaves you just short

Root a **spare** phone (or node1 after a full MTKClient backup), with the
Ollama setup redone afterwards from this repo's guides. We would write that
as its own step-by-step guide, check the exact OxygenOS build first, and you'd
approve each step. Expected gain over Path A: about 0.5 GB.

## Sources

- [postmarketOS wiki: OnePlus Nord 2 5G (oneplus-denniz)](https://wiki.postmarketos.org/wiki/OnePlus_Nord_2_5G_(oneplus-denniz))
- [Ubuntu Touch devices: denniz](https://devices.ubuntu-touch.io/device/denniz/release/xenial)
- [PiunikaWeb: Nord 2 kernel source broken](https://piunikaweb.com/blog/oneplus-nord-2-5g-broken-kernel-source-code-frustrating-rom-community)
- [XDA: GSI status](https://forum.xda-developers.com/t/gsis-status-boot-dump.4316479/post-85444785)
- [Giovix92: Nord 2 unlock, root, backup notes](https://gist.github.com/Giovix92/c7e69123dbc51adf3f3a26f9c3c0208e)
- [Phantom process killer (agnostic-apollo, Termux)](https://github.com/agnostic-apollo/Android-Docs/blob/master/en/docs/apps/processes/phantom-cached-and-empty-processes.md)
- [Best Ollama models, Nov 2026 (sizes)](https://www.morphllm.com/best-ollama-models)
