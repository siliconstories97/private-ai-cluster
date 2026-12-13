#!/data/data/com.termux/files/usr/bin/bash
# Runs on: the PHONE, in the Termux app itself.
# What it does: the ROLLBACK. Turns password login back on by putting back the
# settings file saved by disable-password-login.sh, then restarts the SSH listener.
# Your key keeps working too.

set -euo pipefail

CONF="$PREFIX/etc/ssh/sshd_config"
BACKUP="$CONF.before-keys-only"

if [ -f "$BACKUP" ]; then
  cp "$BACKUP" "$CONF"
  echo "[1/3] Put back the original settings from $BACKUP"
else
  # No backup: just remove our block and make sure passwords are allowed.
  sed -i -E '/^# --- keys-only/,/^# --- end keys-only ---/d' "$CONF"
  sed -i -E 's/^[[:space:]]*PasswordAuthentication[[:space:]].*/PasswordAuthentication yes/' "$CONF"
  grep -qE '^PasswordAuthentication yes' "$CONF" || echo "PasswordAuthentication yes" >> "$CONF"
  echo "[1/3] No backup found, so set PasswordAuthentication yes directly."
fi

sshd -t
echo "[2/3] Settings check passed."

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
echo "[3/3] SSH server restarted. Password login is ON again."
