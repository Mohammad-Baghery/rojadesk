#!/usr/bin/env bash
# Removes what install-server.sh added. The server keys stay in /var/lib/remote-server.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "error: run with sudo" >&2; exit 1; }

for name in hbbs hbbr; do
  systemctl disable --now "remote-$name" 2>/dev/null || true
  rm -f "/etc/systemd/system/remote-$name.service"
done
systemctl daemon-reload
rm -rf /opt/remote-server

if command -v ufw >/dev/null; then
  ufw delete allow 21115:21117/tcp >/dev/null || true
  ufw delete allow 21116/udp >/dev/null || true
fi
echo "Removed. The keys are still in /var/lib/remote-server."
