# Reach the chat safely with Tailscale (and keep the LAN out)

**Goal:** make the Guru chat reachable only over your private Tailscale
network, from any of your devices, at home or away — and stop any other
device on your home Wi-Fi from reaching it or sniffing it.

**Why:** today the chat is served over plain `http://` and listens on every
network interface (`0.0.0.0`), so any device on your Wi-Fi can open the login
page and even read your password and login cookie off the air. This is finding
**F1** in [docs/learn/11-security-review.md](../learn/11-security-review.md).
Tailscale builds a small private network (a "tailnet") between your own
devices and encrypts all traffic between them (it uses WireGuard). If the chat
only listens on the Pi's Tailscale address, the Wi-Fi can't see it at all.

**What Tailscale is, in one line:** a free app that gives each of your devices
a stable private address (like `100.101.102.103`) and connects them with an
encrypted tunnel, wherever they are, with no router settings to change.

**Learning notes:** the ideas (threat model, why HTTP on the LAN is risky) are
in [docs/learn/11-security-review.md](../learn/11-security-review.md).

**Time:** about 20 minutes. **Undo:** at the end — one commented line to remove
and a service restart, so this is fully reversible.

> Tailscale encrypts the *transport*, so the login cookie stays safe even
> though the address is still `http://`. That's why we don't set the cookie's
> `Secure` flag (that needs `https://`). If you later want `https://` as well,
> that's the "HTTPS with a local certificate" option from the review.

---

## Step 1. Pi: install Tailscale and sign in

**Device:** Raspberry Pi. **I will run these for you** (after you approve), per
our project rule. Signing in opens a browser link you click to authorise.

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

`tailscale up` prints a URL. Open it, log in (Google/GitHub/email), and the Pi
joins your tailnet. You should see "Success."

## Step 2. Pi: find the Pi's Tailscale address

**Device:** Raspberry Pi.

```bash
tailscale ip -4
```

You'll get something like `100.101.102.103`. Write it down — this is the
address every device will use to reach Guru. It stays the same over time.

## Step 3. Install Tailscale on the devices you chat from

**Device:** your phone and iPad (and any laptop). This part is yours to do,
because it's on your personal devices:

- **iPad / iPhone:** App Store → "Tailscale" → sign in with the *same* account.
- **Android phone:** Play Store (or F-Droid) → "Tailscale" → same account.

Once signed in, each device is on your tailnet and can reach `100.101.102.103`.

## Step 4. Pi: bind the chat to the Tailscale address only

**Device:** Raspberry Pi. We tell the chat service to listen on the Tailscale
address instead of `0.0.0.0`. Edit the installed service and uncomment the
`CHAT_HOST` line, putting in the address from Step 2:

```bash
systemctl --user edit --full webchat
# change   #Environment=CHAT_HOST=100.x.y.z
# to       Environment=CHAT_HOST=100.101.102.103   (your real address)
systemctl --user daemon-reload
systemctl --user restart webchat
```

Check the log shows it bound without the warning:

```bash
journalctl --user -u webchat -n 5 --no-pager
```

You should **no longer** see the "WARNING: the chat is bound to every network
interface" line.

## Step 5. Check it: Tailscale yes, Wi-Fi no

**Device:** the Pi, to prove both halves.

```bash
# Works: the Tailscale address answers (303 redirect to the login page).
curl -s -o /dev/null -w "tailscale: %{http_code}\n" http://100.101.102.103:8080/

# Blocked: the old LAN address no longer answers (connection refused).
curl -s -o /dev/null -w "lan: %{http_code}\n" --max-time 3 http://$(hostname -I | awk '{print $1}'):8080/ || echo "lan: refused (good)"
```

Then, on your iPad or phone (on Tailscale), open
`http://100.101.102.103:8080` — the login page should appear. On a device
*not* on Tailscale, it should not.

---

## Undo

**Device:** Raspberry Pi.

```bash
systemctl --user edit --full webchat   # comment the CHAT_HOST line again
systemctl --user daemon-reload && systemctl --user restart webchat
# optional: leave the tailnet entirely
sudo tailscale down
```

The chat goes back to listening on `0.0.0.0` (with its start-up warning).

## Where this fits

- Concept and the finding this fixes: [11-security-review.md](../learn/11-security-review.md)
- The chat service file: [`scripts/pi/webchat.service`](../../scripts/pi/webchat.service)
- Running the page: [`webchat/README.md`](../../webchat/README.md)
