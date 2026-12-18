#!/data/data/com.termux/files/usr/bin/bash
# Runs on: the PHONE, in the Termux app itself (not over SSH).
# What it does:
#   1. Refuses to continue if no key has been added yet (so you can't lock yourself out).
#   2. Backs up the SSH server settings file.
#   3. Turns password login off and keeps key login on.
#   4. Checks the new settings for mistakes, and puts the backup back if there are any.
#   5. Restarts only the SSH listener. Sessions that are already open stay open.
#
# Undo with: ./enable-password-login.sh

set -euo pipefail

CONF="$PREFIX/etc/ssh/sshd_config"
KEYS="$HOME/.ssh/authorized_keys"
BACKUP="$CONF.before-keys-only"

# Step 1: safety check
if [ ! -s "$KEYS" ]; then
  echo "STOP: $KEYS is missing or empty."
  echo "Run scripts/pi/setup-ssh-key.sh NAME USERNAME PHONE_IP on the Pi first, and check it says SUCCESS."
  exit 1
fi
echo "[1/5] Found $(grep -c . "$KEYS") key(s) in $KEYS"

# Step 2: backup (only the first time, so the backup is always the original)
if [ -f "$BACKUP" ]; then
  echo "[2/5] Backup already exists at $BACKUP, keeping it."
else
  cp "$CONF" "$BACKUP"
  echo "[2/5] Backed up settings to $BACKUP"
fi

# Step 3: comment out old password lines, then put our lines at the very top.
# sshd uses the FIRST value it reads for each setting, so the top always wins.
TMP="$(mktemp)"
{
  echo "# --- keys-only (added by disable-password-login.sh) ---"
  echo "PubkeyAuthentication yes"
  echo "PasswordAuthentication no"
  echo "KbdInteractiveAuthentication no"
  echo "# --- end keys-only ---"
  sed -E \
    -e '/^# --- keys-only/,/^# --- end keys-only ---/d' \
    -e 's/^[[:space:]]*(PasswordAuthentication|KbdInteractiveAuthentication|ChallengeResponseAuthentication|PubkeyAuthentication)[[:space:]]/# &/' \
    "$CONF"
} > "$TMP"
cp "$TMP" "$CONF"
rm -f "$TMP"
echo "[3/5] Settings updated."

# Step 4: check for mistakes
if ! sshd -t; then
  echo "The new settings have an error. Putting the backup back."
  cp "$BACKUP" "$CONF"
  exit 1
fi
echo "[4/5] Settings check passed. The server will now use:"
sshd -T 2>/dev/null | grep -iE '^(passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication) ' || true

# Step 5: restart only the listener (by its PID file), then start it again
PIDFILE="$PREFIX/var/run/sshd.pid"
OLD_PID=""
[ -f "$PIDFILE" ] && OLD_PID="$(cat "$PIDFILE")"
if [ -n "$OLD_PID" ] && kill "$OLD_PID" 2>/dev/null; then
  sleep 1
fi
sshd || true
sleep 1
NEW_PID=""
[ -f "$PIDFILE" ] && NEW_PID="$(cat "$PIDFILE")"
# Check a NEW server is really running. If an old one was still holding
# port 8022, the new one quits quietly and the old settings stay in force.
if [ -z "$NEW_PID" ] || [ "$NEW_PID" = "$OLD_PID" ] || ! kill -0 "$NEW_PID" 2>/dev/null; then
  echo "Could not restart the SSH server cleanly, so the new settings are NOT active yet."
  echo "In the Termux app on the phone (not over SSH), run:  pkill sshd; sshd"
  exit 1
fi
echo "[5/5] SSH server restarted. Password login is OFF, key login is ON."
echo "Now test from the Pi (step 6 of docs/guides/ssh-keys-only.md)."
