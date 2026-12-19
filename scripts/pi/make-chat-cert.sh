#!/usr/bin/env bash
# Runs on: the Raspberry Pi.
# Usage:   ./scripts/pi/make-chat-cert.sh ADDRESS [ADDRESS ...]
#   e.g.   ./scripts/pi/make-chat-cert.sh 192.168.1.50 100.101.102.103 raspberrypi.local
#   Give every address you type in the browser to reach the chat: the Pi's
#   Wi-Fi IP (hostname -I), its Tailscale IP (tailscale ip -4), and names.
#
# What it does: makes the files the chat needs to serve https://
#   1. A home "certificate authority" (CA), only the first time: ca.key and
#      ca.crt. Each iPad or phone is told to trust ca.crt once. The CA is
#      LIMITED to home addresses (private IPs, Tailscale IPs and *.local), so
#      even if ca.key were stolen it could not be used to fake google.com or
#      your bank on your devices.
#   2. The chat's own certificate, signed by that CA, for exactly the
#      addresses you list: chat.key and chat.crt. Run this again whenever an
#      address changes. The CA stays the same, so no device needs re-trusting.
#
# Files go in ~/.config/private-ai-chat/tls/ (or $CHAT_TLS_DIR), outside the
# git repo. The .key files are secrets: readable only by you, never shared or
# committed. The .crt files are public.

set -euo pipefail

DIR="${CHAT_TLS_DIR:-$HOME/.config/private-ai-chat/tls}"
CA_DAYS=3650     # the home CA lasts 10 years
CERT_DAYS=825    # the longest Apple devices accept for a server certificate

if [ $# -lt 1 ]; then
  echo "Usage: $0 ADDRESS [ADDRESS ...]   e.g. $0 192.168.1.50 100.101.102.103 raspberrypi.local"
  echo "Find them with: hostname -I   and   tailscale ip -4"
  exit 1
fi
if ! command -v openssl > /dev/null; then
  echo "openssl is not installed: sudo apt install -y openssl" >&2
  exit 1
fi

# The ranges the CA may sign for: home networks, Tailscale and the Pi itself.
CONSTRAINTS="permitted;IP:10.0.0.0/255.0.0.0,permitted;IP:172.16.0.0/255.240.0.0,permitted;IP:192.168.0.0/255.255.0.0,permitted;IP:100.64.0.0/255.192.0.0,permitted;IP:127.0.0.0/255.0.0.0,permitted;DNS:local,permitted;DNS:localhost"

# Is this IPv4 address inside one of the ranges above?
home_ip() {
  local a b c d
  IFS=. read -r a b c d <<< "$1"
  for n in "$a" "$b" "$c" "$d"; do
    [[ "$n" =~ ^[0-9]{1,3}$ ]] && [ "$n" -le 255 ] || return 1
  done
  [ "$a" -eq 10 ] || [ "$a" -eq 127 ] ||
    { [ "$a" -eq 172 ] && [ "$b" -ge 16 ] && [ "$b" -le 31 ]; } ||
    { [ "$a" -eq 192 ] && [ "$b" -eq 168 ]; } ||
    { [ "$a" -eq 100 ] && [ "$b" -ge 64 ] && [ "$b" -le 127 ]; }
}

SAN=""
for addr in "$@"; do
  if [[ "$addr" =~ ^[0-9.]+$ ]]; then
    if ! home_ip "$addr"; then
      echo "'$addr' is not a home, Tailscale or local IP address, so the home CA can't sign it." >&2
      exit 1
    fi
    SAN="${SAN:+$SAN,}IP:$addr"
  elif [[ "$addr" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.local$ ]] || [ "$addr" = localhost ]; then
    SAN="${SAN:+$SAN,}DNS:$addr"
  else
    echo "'$addr' must be an IP address, a NAME.local name, or localhost." >&2
    exit 1
  fi
done

umask 077
mkdir -p "$DIR"
chmod 700 "$DIR"
cd "$DIR"

# Step 1: the home CA, only once.
if [ -f ca.key ] && [ -f ca.crt ]; then
  echo "[1/2] Keeping the home CA in $DIR (devices that trust it stay trusting)."
else
  echo "[1/2] Making a home CA in $DIR"
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
    -keyout ca.key -out ca.crt -days "$CA_DAYS" \
    -subj "/CN=Guru home CA ($(hostname))" \
    -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "nameConstraints=critical,$CONSTRAINTS" 2> /dev/null
fi

# Step 2: the chat's certificate, for exactly these addresses.
echo "[2/2] Making the chat's certificate for: $*"
EXT="$(mktemp)"
trap 'rm -f "$EXT" chat.csr' EXIT
cat > "$EXT" <<EOF
basicConstraints=CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
subjectAltName=$SAN
EOF
openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
  -keyout chat.key -out chat.csr -subj "/CN=Guru chat" 2> /dev/null
openssl x509 -req -in chat.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -days "$CERT_DAYS" -extfile "$EXT" -out chat.crt 2> /dev/null
chmod 600 ca.key chat.key
chmod 644 ca.crt chat.crt
openssl verify -CAfile ca.crt chat.crt > /dev/null

echo
echo "Done. Files in $DIR:"
echo "  ca.crt    home CA, public: each device trusts it once"
echo "  ca.key    home CA secret key: never share it"
echo "  chat.crt  chat certificate, public"
echo "  chat.key  chat secret key: never share it"
echo
echo "Home CA fingerprint (check that a device shows the same before trusting it):"
openssl x509 -in ca.crt -noout -fingerprint -sha256 | cut -d= -f2
