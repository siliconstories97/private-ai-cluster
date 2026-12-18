# Reach the chat away from home with Tailscale

**Goal:** open the Guru chat from your phone or iPad when you're out (on
mobile data or another Wi-Fi), without opening any port on your router.

**At home you don't need this.** At home the chat works over the Wi-Fi with
HTTPS, even with no internet ([https-at-home.md](https-at-home.md)). Tailscale
is only the way in from outside. The chat keeps listening on the Wi-Fi too, so
home use never depends on Tailscale or on the internet.

**What Tailscale is, in one line:** a free app that gives each of your devices
a fixed private address (like `100.101.102.103`) and links them with encrypted
tunnels (WireGuard), wherever they are. Only devices signed in to your own
account can join your private network, your "tailnet".

**Does it cost anything?** The Personal plan is free for non-commercial use,
with up to 6 users and unlimited devices
([pricing](https://tailscale.com/pricing)).

**Why it needs the internet:** your devices find each other and swap keys
through Tailscale's servers, a kind of phone book. The chats themselves go
straight between your devices, encrypted, and Tailscale can't read them.
Without the internet you can't reach the Pi from outside anyway, so for use
away from home that dependency costs nothing.

**Time:** about 15 minutes. **Undo:** at the end.

---

## Step 1. Pi: install Tailscale and sign in

**Device:** Raspberry Pi. Done on 18 Dec 2026, so skip this step on our Pi.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

`tailscale up` prints a link. Open it, sign in, and approve the device
`raspberrypi`. Then `tailscale ip -4` shows the Pi's Tailscale address.

## Step 2. Put the Tailscale address in the chat's certificate

**Device:** Raspberry Pi. If you made the certificate in
[https-at-home.md](https-at-home.md) with the Tailscale address included, skip
this step. Otherwise run the script again with every address, then restart the
chat:

```bash
./scripts/pi/make-chat-cert.sh 192.168.1.50 100.101.102.103 raspberrypi.local
systemctl --user restart webchat
```

The home CA stays the same, so no device has to trust anything new.

## Step 3. Install Tailscale on your phone or iPad

**Device:** each phone or iPad. You do this part yourself.

- **iPad or iPhone:** App Store → **Tailscale** → sign in with the *same*
  account as the Pi.
- **Android:** Play Store → **Tailscale** → same account.

Switch Tailscale **on** in the app.

## Step 4. Try it from outside

**Device:** your phone, with **Wi-Fi off** (so it's on mobile data, like being
away from home) and Tailscale on.

Open `https://100.101.102.103:8080` (the Pi's Tailscale address). The Guru
login should appear with a normal padlock. Switch Tailscale off and reload:
the page should no longer open.

On the Pi, `tailscale status` lists every device on your tailnet.

## Step 5. Let a friend test it from their own phone

**Device:** your browser (Tailscale admin page), then your friend's phone.

This is the real "away from home" test: someone else's phone, on someone
else's internet. You *share* the Pi with them instead of adding them to your
tailnet, so their phone can reach the Pi and nothing else of yours
([Tailscale: sharing](https://tailscale.com/docs/features/sharing)).

1. **You:** open the Tailscale admin console → **Machines** → the `...` menu
   of `raspberrypi` → **Share**. Share by email, or copy an invite link and
   send it privately (the link works like a password). Unused invites expire
   after 30 days.
2. **Friend:** install the Tailscale app, sign in with *their own* account,
   and accept the share. The Pi then shows up in their app, with the same
   `100.x.y.z` address you see.
3. **Friend:** make their phone trust the home CA, as in
   [https-at-home.md](https-at-home.md). Without it they get a certificate
   warning. The CA file is public (it holds no secret), so you can send it.
4. **Friend:** with **Wi-Fi off** and Tailscale on, open
   `https://<Pi Tailscale IP>:8080` and log in.

**Before you hand out a login:** give your friend their own login on the
Pi, so they see only their own chats and Memory:
`python3 webchat/users.py add FRIENDNAME`. It asks for a password. Give
them a different one from yours: with the same password they could type your
name and see your chats. Tell it to them in person, not in a chat app. After
the test, `python3 webchat/users.py remove FRIENDNAME` stops their login.
See [People and logins](../../webchat/README.md#people-and-logins).

**Undo:** on the **Machines** page, open the Pi's **Share** dialog and remove
your friend. Their phone loses access at once.

---

## Undo

**Device:** Raspberry Pi.

```bash
sudo tailscale down          # leave the tailnet (sudo tailscale up joins again)
sudo apt remove tailscale    # remove it completely
```

Nothing else on the Pi depends on Tailscale. The chat keeps working at home.

## Where this fits

- HTTPS at home (do this first): [https-at-home.md](https-at-home.md)
- The ideas: [chapter 11](../learn/11-security-review.md)
