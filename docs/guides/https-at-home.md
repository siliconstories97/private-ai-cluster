# Serve the chat over HTTPS at home

**Goal:** the Guru page opens as `https://` on your iPad and phone, so nobody
else on the home Wi-Fi can read your password, your login cookie or your
chats. It keeps working with no internet at all, as long as the router is on.

**Why:** with plain `http://`, everything you type crosses the Wi-Fi as
readable text. Anyone else on the Wi-Fi (a guest, a hacked smart plug) could
read it. This is finding **F1** in
[docs/learn/11-security-review.md](../learn/11-security-review.md). HTTPS
encrypts the traffic between the browser and the Pi.

**The idea in one line:** we make our own small *certificate authority* (a
"home CA") on the Pi, tell each of your devices to trust it once, and use it to
sign a certificate for the chat. The ideas are explained in
[chapter 11, part 4](../learn/11-security-review.md#part-4--how-the-f1-fix-works).

**Time:** about 20 minutes, plus 3 minutes per device.
**Undo:** at the end. One small file to delete, so this is fully reversible.

---

## Step 1. Pi: find the addresses you open the chat with

**Device:** Raspberry Pi.

```bash
hostname -I
tailscale ip -4
```

The first number from `hostname -I` (for example `192.168.1.50`) is the Pi's
Wi-Fi address. `tailscale ip -4` (for example `100.101.102.103`) is its
Tailscale address, for use away from home. Skip that one if you don't use
Tailscale. The certificate must list every address you type in the browser.

> Tip: give the Pi a fixed address in your router (often called "DHCP
> reservation"), so its Wi-Fi address never changes. If it does change, just
> run Step 2 again. The devices don't need to trust anything new.

## Step 2. Pi: make the home CA and the chat's certificate

**Device:** Raspberry Pi. Use your own addresses from Step 1.

```bash
cd ~/projects/private-ai-cluster
./scripts/pi/make-chat-cert.sh 192.168.1.50 100.101.102.103 raspberrypi.local
```

You should see `Done.` and a long **fingerprint** like `9A:38:A3:...`. Keep this
terminal open, because you'll compare the fingerprint on each device in Step 4.

The files are in `~/.config/private-ai-chat/tls/`. `ca.key` and `chat.key` are
secrets that only you can read. Never copy them anywhere or commit them.

## Step 3. Pi: switch the chat to HTTPS

**Device:** Raspberry Pi. This adds a small "override" file to the chat
service, so the service file itself stays untouched.

```bash
mkdir -p ~/.config/systemd/user/webchat.service.d
cat > ~/.config/systemd/user/webchat.service.d/https.conf <<'EOF'
[Service]
Environment=CHAT_CERT=%h/.config/private-ai-chat/tls/chat.crt
Environment=CHAT_KEY=%h/.config/private-ai-chat/tls/chat.key
Environment=CHAT_CA=%h/.config/private-ai-chat/tls/ca.crt
EOF
systemctl --user daemon-reload
systemctl --user restart webchat
systemctl --user status webchat --no-pager -n 5
```

You should see `active (running)`, a `Drop-In:` line naming `https.conf`, and
`Chat page running on port 8080 (https)`, with **no** `WARNING` line.

> Why not `journalctl --user`? On our Pi it says "No journal files were found",
> because the Pi doesn't keep a saved log for user services.
> `systemctl --user status` still shows the newest lines.

## Step 4. Each iPad, iPhone or Android phone: trust the home CA once

**Device:** each device you chat from. You do this part yourself.

**iPad or iPhone (use Safari):**

1. Open `https://192.168.1.50:8080/ca.crt` (your Pi's address). Safari warns
   that the connection isn't private, because the device doesn't trust the
   home CA yet. Tap **Show Details**, then **visit this website**.
2. If Safari asks, tap **Allow** to download the configuration profile.
   **On an iPad, often nothing seems to happen after step 1. The download
   usually worked anyway**, so go straight to Settings. (On our iPad the Pi's
   log showed the `/ca.crt` download even though the screen didn't change.)
   If there is still no profile, get `ca.crt` another way: copy it from
   `~/.config/private-ai-chat/tls/ca.crt` on the Pi (it's public, never send a
   `.key` file), save it in the iPad's **Files** app, and tap it there.
3. **Settings** → **Profile Downloaded** (near the top; if it's missing, look in
   **General** → **VPN & Device Management**) → **Install**. Under **More Details**
   check that the SHA-256 fingerprint matches the one from Step 2.
   **Only continue if it matches.**
4. **Settings** → **General** → **About** → **Certificate Trust Settings** →
   switch on **Guru home CA**.

**Android phone (Chrome):**

1. Open `https://192.168.1.50:8080/ca.crt`. Chrome warns first. Tap
   **Advanced**, then **Proceed**, and the file downloads.
2. **Settings** → **Security** (or **Security & privacy**) →
   **More security settings** → **Encryption & credentials** →
   **Install a certificate** → **CA certificate** → **Install anyway**, then
   pick the downloaded file. (Menu names differ a little between phones. You
   can also search Settings for "CA certificate".)

Then open `https://192.168.1.50:8080`. You should see the Guru login with a
normal padlock and **no warning**.

> **Serial number or fingerprint?** Safari's warning shows the chat
> certificate's *serial number*, which is only an ID number. Don't compare it with
> the fingerprint. The fingerprint belongs to the home CA, a different
> certificate, and you check it in step 3.

## Step 5. Check it

**Device:** Raspberry Pi.

```bash
IP=$(hostname -I | awk '{print $1}')
CA=~/.config/private-ai-chat/tls/ca.crt
curl -s -o /dev/null -w "https: %{http_code}\n" --cacert "$CA" "https://$IP:8080/login"
curl -s -o /dev/null -w "http: %{http_code}\n" --max-time 3 "http://$IP:8080/login" || echo "http: refused (good)"
```

You should see `https: 200` and `http: 000` followed by `http: refused (good)`.
Plain `http://` no longer works, so nothing travels unencrypted.

To prove it works offline: unplug the router's internet cable (or switch off
mobile data on a phone hotspot), reload the page and ask Guru something.

---

## Undo

**Device:** Raspberry Pi.

```bash
rm ~/.config/systemd/user/webchat.service.d/https.conf
systemctl --user daemon-reload && systemctl --user restart webchat
```

The chat goes back to `http://` (with its start-up warning). To stop trusting
the home CA on a device: iPad **Settings** → **General** → **VPN & Device
Management** → remove the profile. Android: **Encryption & credentials** →
**User credentials** → remove it.

## Where this fits

- The ideas, and the finding this fixes: [chapter 11](../learn/11-security-review.md)
- Reaching the chat away from home: [tailscale.md](tailscale.md)
- The script: [`scripts/pi/make-chat-cert.sh`](../../scripts/pi/make-chat-cert.sh)
