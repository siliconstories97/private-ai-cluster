# 12. Making a page look professional

## The idea in plain words

A page looks "professional" when it feels **calm and deliberate**: you can
tell what matters at a glance, and nothing looks like it landed there by
accident. That feeling comes from a few habits, not from talent:

- **Hierarchy.** The most important thing on each screen is the biggest and
  boldest. Everything else steps down from there: a heading, then normal
  text, then small grey notes. If everything shouts, nothing is heard.
- **Consistency.** One accent colour, one button style, one corner
  roundness, the same gaps everywhere. Each new colour or shape is one more
  thing the eye has to sort out.
- **Grouping.** Things that belong together sit together, with space around
  the group. A phone's Settings app does this: small grey headings, then a
  white card of rows.
- **White space.** Empty space is not wasted. It is what makes the full
  parts readable.
- **Typography.** A *typeface* (font) has a personality. A *sans-serif*
  (letters without little "feet", like this guide on GitHub) feels clean and
  technical. A *serif* (letters with feet, like a printed book) feels warm
  and is pleasant for long reading.
- **Contrast.** Text must stand out from its background, or some people
  can't read it, for example in sunlight. It is measured as a *contrast
  ratio*: 1:1 is the same colour, 21:1 is black on white. The web's
  accessibility rules (WCAG) ask for at least **4.5:1** for normal text.

Two technical ideas make these habits easy to keep:

- **Design tokens.** Name each colour once (for example `--accent` for clay
  orange) and use the name everywhere. Changing the look means changing a
  few names, not hunting through hundreds of lines. In CSS these are
  *custom properties* (variables).
- **Web fonts.** A page can ship its own font file, so it looks the same on
  an iPad and an Android phone. The browser downloads it like a picture.
  Most pages download fonts from Google, but that needs the internet and
  tells Google who visited. We keep ours on the Pi instead.

## How this project uses it

On 19 Dec 2026 we reviewed Guru's screens, drew three possible looks
("Calm & clean", "Night studio", "Warm & friendly") and picked
**Warm & friendly**:

- **Tokens:** the top of `webchat/static/style.css` lists every colour:
  `--bg` (warm paper `#f7f3ec`), `--fg` (warm near-black), `--accent` (clay),
  `--btn`, `--muted` and so on. The dark theme only swaps those values for
  a brown-black version. Apart from a few greys inside the code boxes, the
  rest of the file uses only these names.
- **One accent:** the old look had a green-to-teal gradient on some buttons
  and flat green on others. Now every main button is the same flat clay.
- **Typography:** headings and Guru's answers use **Source Serif 4**, a free
  book-style font (SIL Open Font License, in `webchat/static/fonts/OFL.txt`).
  Menus, buttons and your own messages stay in the device's own sans-serif
  font. The font files are on the Pi and `server.py` serves them as
  `font/woff2`, so the page still looks right with the router's internet
  off. WOFF2 is a squeezed (compressed) font format made for the web. One
  *variable* file holds every weight from thin to black, about 50 KB.
- **Hierarchy:** each answer starts with a small line, "Guru · gemma3:1b on
  node1", so the answer text itself is the biggest thing on screen. The
  welcome greets you by name and sits in the middle of the screen.
- **Grouping:** Settings has four groups (Account, Answers, Appearance,
  Memory), each a card of rows. On a phone it fills the whole screen like
  the phone's own Settings app.
- **Labels:** the login fields have a visible label above them ("Name",
  "Password"), not only grey text inside the box that disappears when you
  type.
- **Contrast:** every text colour was measured. For example grey notes on
  the paper background are 5.2:1, and white on the clay button is 5.0:1.
- **Checks:** `scripts/checks/check_fonts.py` (run by `scripts/check.sh`)
  makes sure each font is a real WOFF2 file, under 200 KB, has its licence
  beside it and is served by `server.py`, and that `style.css` loads nothing
  from the internet. `tests/test_webchat.py` checks the login labels, the
  Settings groups and the font download.

## Try it yourself

**Goal:** see design tokens and contrast at work, without changing any file.

1. **Any computer or iPad with Safari or Chrome:** open Guru and log in.
   Open the browser's developer tools (on a computer: right-click the page,
   then **Inspect**). Click the `<html>` line, then in **Styles** find
   `:root` and change `--accent` from `#a94e29` to `#2f6fdb` (blue).
   **You should see** every link, the focus ring and the icons on the
   welcome screen turn blue at once. Change `--btn` too, and all the main
   buttons follow. Reload the page to undo it. That is why tokens exist.
2. **Same tools:** click a grey note in Settings. Chrome shows its contrast
   ratio next to the colour (a small "Aa 5.16" with a tick). Change `--muted`
   to `#b5ab9c` and watch the ratio fall below 4.5 and the tick become a
   warning. That text would now be hard to read in sunlight.
3. **Pi:** look at the first bytes of the font file.

   ```bash
   head -c 4 ~/projects/private-ai-cluster/webchat/static/fonts/source-serif-4.woff2; echo
   ```

   **You should see** `wOF2`. Many file types start with a fixed "magic
   number" like this, and the font check uses it to tell a real font from a
   wrong file.
