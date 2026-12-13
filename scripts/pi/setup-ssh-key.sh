#!/usr/bin/env bash
# Runs on: the Raspberry Pi.
# What it does:
#   1. Makes an SSH key pair for talking to the phone (only if you don't have one yet).
#   2. Copies the PUBLIC half to the phone (asks for the phone password one last time).
#   3. Adds a short name "phone" to ~/.ssh/config, so `ssh phone` just works.
#   4. Tests that the key works on its own, with passwords switched off for the test.
#
# Usage:  ./scripts/pi/setup-ssh-key.sh USERNAME PHONE_IP
# Safe to run more than once: steps that are already done are skipped.

set -euo pipefail

if [ $# -ne 2 ]; then
  echo "Usage: $0 USERNAME PHONE_IP"
  echo "Find both in Termux on the phone: 'whoami' for the username,"
  echo "and Android Settings > Wi-Fi > your network for the IP."
  exit 1
fi

PHONE_USER="$1"
PHONE_IP="$2"
PORT=8022
KEY="$HOME/.ssh/id_ed25519_phone"
CONFIG="$HOME/.ssh/config"

mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

# Step 1: key pair
if [ -f "$KEY" ]; then
  echo "[1/4] Key already exists at $KEY, keeping it."
else
  echo "[1/4] Making a new key at $KEY"
  echo "      You will be asked for a passphrase. Press Enter twice for none"
  echo "      (needed later if the tunnel should start on its own at boot)."
  ssh-keygen -t ed25519 -f "$KEY" -C "ironpi-to-phone"
fi

# Step 2: copy the public key to the phone
echo "[2/4] Copying the public key to the phone. Type the PHONE password if asked."
ssh-copy-id -i "$KEY.pub" -p "$PORT" "$PHONE_USER@$PHONE_IP"

# Step 3: short name in ~/.ssh/config
touch "$CONFIG"
chmod 600 "$CONFIG"
if grep -qE '^Host[[:space:]]+phone([[:space:]]|$)' "$CONFIG"; then
  echo "[3/4] 'Host phone' is already in $CONFIG, leaving it as it is."
else
  echo "[3/4] Adding 'Host phone' to $CONFIG"
  cat >> "$CONFIG" <<EOF

Host phone
    HostName $PHONE_IP
    Port $PORT
    User $PHONE_USER
    IdentityFile $KEY
    IdentitiesOnly yes
EOF
fi

# Step 4: test with passwords forbidden, so only the key can succeed
echo "[4/4] Testing key login (passwords are not allowed in this test)..."
if ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no \
       phone 'echo "Key login works on $(uname -m)"'; then
  echo
  echo "SUCCESS. You can now type 'ssh phone' with no password."
  echo "Next: follow step 4 of docs/ssh-keys-only.md to turn off passwords on the phone."
else
  echo
  echo "FAILED: the key did not log in. Do NOT turn off passwords yet."
  echo "See 'If something goes wrong' in docs/ssh-keys-only.md."
  exit 1
fi
