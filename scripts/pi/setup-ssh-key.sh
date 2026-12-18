#!/usr/bin/env bash
# Runs on: the Raspberry Pi.
# What it does:
#   1. Makes an SSH key pair for talking to phones (only if you don't have one yet).
#      One Pi key is enough for any number of phones.
#   2. Adds a short name for the phone to ~/.ssh/config, so `ssh NAME` just works.
#   3. Copies the PUBLIC half to the phone (asks for the phone password one last time).
#   4. Tests that the key works on its own, with passwords switched off for the test,
#      and saves the label on the phone in ~/.node-name.
#   5. Adds the phone to ~/.config/private-ai/phones.conf with its own Pi port,
#      used by the tunnel service (ai-tunnel@NAME) and the web chat.
#
# Usage:  ./scripts/pi/setup-ssh-key.sh NAME USERNAME PHONE_IP
#   NAME is a label you choose, e.g. node1. It need not be the phone's model,
#   so two phones of the same model can be node1 and node2.
# Run it once per phone. Safe to run again: steps already done are skipped.

set -euo pipefail

if [ $# -ne 3 ]; then
  echo "Usage: $0 NAME USERNAME PHONE_IP"
  echo "NAME is a label you choose for this phone, e.g. node1 (letters, digits, -)."
  echo "Find the others in Termux on the phone: 'whoami' for the username,"
  echo "and Android Settings > Wi-Fi > your network for the IP."
  exit 1
fi

NAME="$1"
PHONE_USER="$2"
PHONE_IP="$3"
PORT=8022
KEY="$HOME/.ssh/id_ed25519_phone"
CONFIG="$HOME/.ssh/config"
PHONES="$HOME/.config/private-ai/phones.conf"
FIRST_PORT=11434

if ! [[ "$NAME" =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ ]]; then
  echo "NAME '$NAME' may use only letters, digits and '-', e.g. node1."
  exit 1
fi

# Is NAME already a Host in ~/.ssh/config? Matches "Host node1" and "Host node1 phone".
host_exists() {
  [ -f "$CONFIG" ] && awk -v n="$1" 'tolower($1) == "host" { for (i = 2; i <= NF; i++) if ($i == n) f = 1 } END { exit !f }' "$CONFIG"
}

# Names must be unique: refuse a NAME that already points at a different phone.
if host_exists "$NAME"; then
  # The HostName line inside the "Host ... NAME ..." block.
  OLD_IP="$(awk -v n="$NAME" '
    tolower($1) == "host" { inblock = 0; for (i = 2; i <= NF; i++) if ($i == n) inblock = 1 }
    inblock && tolower($1) == "hostname" { print $2; exit }' "$CONFIG")"
  if [ "$OLD_IP" != "$PHONE_IP" ]; then
    echo "The name '$NAME' is already used for $OLD_IP in $CONFIG."
    echo "Pick another name for this phone, e.g. node2."
    exit 1
  fi
fi

mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

# Step 1: key pair
if [ -f "$KEY" ]; then
  echo "[1/5] Key already exists at $KEY, keeping it."
else
  echo "[1/5] Making a new key at $KEY"
  echo "      You will be asked for a passphrase. Press Enter twice for none"
  echo "      (needed later if the tunnel should start on its own at boot)."
  ssh-keygen -t ed25519 -f "$KEY" -C "ironpi-to-phone"
fi

# Step 2: short name in ~/.ssh/config
# HostKeyAlias makes SSH remember the phone's identity under its label, not its
# IP. So a new IP from the router is no false alarm, but two phones swapping
# IPs is caught. If you reset a phone, forget its old identity: ssh-keygen -R NAME
touch "$CONFIG"
chmod 600 "$CONFIG"
if host_exists "$NAME"; then
  echo "[2/5] 'Host $NAME' is already in $CONFIG, leaving it as it is."
else
  echo "[2/5] Adding 'Host $NAME' to $CONFIG"
  cat >> "$CONFIG" <<EOF

Host $NAME
    HostName $PHONE_IP
    Port $PORT
    User $PHONE_USER
    IdentityFile $KEY
    IdentitiesOnly yes
    HostKeyAlias $NAME
EOF
fi

# Step 3: copy the public key to the phone, using the short name
echo "[3/5] Copying the public key to the phone. Type the PHONE password if asked."
ssh-copy-id -i "$KEY.pub" "$NAME"

# Step 4: test with passwords forbidden, so only the key can succeed.
# It also writes the label to ~/.node-name on the phone, so later checks
# (ai-status) can prove which phone answered.
echo "[4/5] Testing key login (passwords are not allowed in this test)..."
if ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
       "$NAME" "echo $NAME > ~/.node-name && echo \"Key login works on \$(cat ~/.node-name)\""; then
  echo
  echo "SUCCESS. You can now type 'ssh $NAME' with no password."
else
  echo
  echo "FAILED: the key did not log in. Do NOT turn off passwords yet."
  echo "See 'If something goes wrong' in docs/guides/ssh-keys-only.md."
  exit 1
fi

# Step 5: give the phone its own Pi port in phones.conf
mkdir -p "$(dirname "$PHONES")"
touch "$PHONES"
LOCAL_PORT="$(awk -v n="$NAME" '$1 == n { print $2; exit }' "$PHONES")"
if [ -n "$LOCAL_PORT" ]; then
  echo "[5/5] '$NAME' is already in $PHONES with Pi port $LOCAL_PORT."
else
  # Next free port: one above the highest used so far, or 11434 for the first phone.
  LOCAL_PORT="$(awk -v first="$FIRST_PORT" '!/^[[:space:]]*(#|$)/ && $2 + 0 >= max { max = $2 + 1 } END { print (max ? max : first) }' "$PHONES")"
  # Skip ports another program on the Pi already uses (for example an Ollama
  # installed on the Pi itself, on 11434).
  while command -v ss > /dev/null && [ -n "$(ss -Hltn "sport = :$LOCAL_PORT" 2> /dev/null)" ]; do
    echo "      Port $LOCAL_PORT is already used on the Pi, trying the next one."
    LOCAL_PORT=$((LOCAL_PORT + 1))
  done
  echo "[5/5] Adding '$NAME' to $PHONES with Pi port $LOCAL_PORT"
  printf '%-8s %s\n' "$NAME" "$LOCAL_PORT" >> "$PHONES"
fi

echo
echo "Done. Phone '$NAME' will appear on the Pi at http://127.0.0.1:$LOCAL_PORT"
echo "once its tunnel runs: sudo systemctl enable --now ai-tunnel@$NAME"
echo "If passwords are still on for this phone, follow step 4 of docs/guides/ssh-keys-only.md."
