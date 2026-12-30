#!/usr/bin/env bash
# Installs the RustDesk ID server (hbbs) and relay (hbbr) as systemd services on Ubuntu/Debian.
#
#   sudo bash install-server.sh rd.example.com
#
# Safe to run again: the server keys in /var/lib/remote-server are kept.
# If the VPS cannot reach GitHub, put the release zip next to this script first.
set -euo pipefail

VERSION="1.1.16"
BIN_DIR="/opt/remote-server"
DATA_DIR="/var/lib/remote-server"
SERVICE_USER="remote-server"

die() { echo "error: $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run with sudo"
ADDRESS="${1:-}"
[[ "$ADDRESS" =~ ^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$ ]] \
  || die "usage: sudo bash install-server.sh <domain or public IPv4>"
command -v systemctl >/dev/null || die "systemd is required"
command -v apt-get >/dev/null || die "only Ubuntu and Debian are supported"

# SHA-256 digests as published by GitHub for release 1.1.16.
case "$(uname -m)" in
  x86_64)
    ZIP="rustdesk-server-linux-amd64.zip"
    SHA256="0565c41affe6c3f409b0bddfaf5a24ccbf3f64f5f8e3fec250b69a0d5f6bdbcf"
    ;;
  aarch64)
    ZIP="rustdesk-server-linux-arm64v8.zip"
    SHA256="6a4ae3c5ca257a4278ded72fd17eb2ca4eeb0356a5425e63a3e7fcb0ec6c155c"
    ;;
  *) die "unsupported CPU: $(uname -m)" ;;
esac

apt-get update -qq
apt-get install -y -qq ca-certificates curl unzip >/dev/null

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -f "$SCRIPT_DIR/$ZIP" ]; then
  cp "$SCRIPT_DIR/$ZIP" "$WORK/$ZIP"
else
  curl -fL --retry 3 -o "$WORK/$ZIP" \
    "https://github.com/rustdesk/rustdesk-server/releases/download/$VERSION/$ZIP" \
    || die "download failed; copy $ZIP next to this script and run it again"
fi
echo "$SHA256  $WORK/$ZIP" | sha256sum -c --quiet - || die "$ZIP is damaged or not the expected version"
unzip -q "$WORK/$ZIP" -d "$WORK/unpacked"

id "$SERVICE_USER" >/dev/null 2>&1 \
  || useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin "$SERVICE_USER"
install -d -m 755 "$BIN_DIR"
install -d -m 700 -o "$SERVICE_USER" -g "$SERVICE_USER" "$DATA_DIR"

for name in hbbs hbbr; do
  source_file="$(find "$WORK/unpacked" -type f -name "$name" -print -quit)"
  [ -n "$source_file" ] || die "$name not found in $ZIP"
  # install replaces the file, so this also works while the old version is running.
  install -m 755 "$source_file" "$BIN_DIR/$name"
done

# -k _ : only clients that know the public key can use this server.
write_unit() {
  local name="$1" description="$2"
  cat > "/etc/systemd/system/remote-$name.service" <<UNIT
[Unit]
Description=$description
After=network-online.target
Wants=network-online.target

[Service]
User=$SERVICE_USER
WorkingDirectory=$DATA_DIR
ExecStart=$BIN_DIR/$name -k _
Restart=always
RestartSec=3
LimitNOFILE=65536
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=$DATA_DIR

[Install]
WantedBy=multi-user.target
UNIT
}
write_unit hbbs "Remote desktop ID server"
write_unit hbbr "Remote desktop relay server"
systemctl daemon-reload

# hbbs creates the key pair on its first start and hbbr must read the same one.
systemctl enable --quiet remote-hbbs remote-hbbr
systemctl restart remote-hbbs
for _ in $(seq 1 20); do
  [ -s "$DATA_DIR/id_ed25519.pub" ] && [ -s "$DATA_DIR/id_ed25519" ] && break
  sleep 0.5
done
[ -s "$DATA_DIR/id_ed25519.pub" ] || die "no key was created, see: journalctl -u remote-hbbs"
systemctl restart remote-hbbr
sleep 2
for name in hbbs hbbr; do
  systemctl is-active --quiet "remote-$name" || die "remote-$name is not running, see: journalctl -u remote-$name"
done

# Only add rules to a firewall that is already on; turning one on could cut off SSH.
if command -v ufw >/dev/null && ufw status | grep -q '^Status: active'; then
  ufw allow 21115:21117/tcp >/dev/null
  ufw allow 21116/udp >/dev/null
  echo "ufw: opened 21115-21117/tcp and 21116/udp"
else
  echo "ufw is not active. If the VPS provider has a firewall, open 21115-21117/tcp and 21116/udp there."
fi

cat <<DONE

The server is running. Put these two lines in branding/brand.json and build the app again:

  "server": "$ADDRESS",
  "server_public_key": "$(cat "$DATA_DIR/id_ed25519.pub")",

Back up $DATA_DIR/id_ed25519 and keep it secret: a new key means every client needs a new build.
DONE
