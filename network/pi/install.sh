#!/usr/bin/env bash
# Installs ClearTube on a Raspberry Pi (64-bit Raspberry Pi OS / Debian / Ubuntu).
# Run from a checkout of the repo:   sudo ./network/pi/install.sh
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
case "$(uname -m)" in
  aarch64|x86_64) ;;
  *) echo "ClearTube needs a 64-bit OS (found $(uname -m)). Install 64-bit Raspberry Pi OS."; exit 1 ;;
esac

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"

echo "==> Installing packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-dev build-essential libffi-dev rsync >/dev/null

echo "==> Creating user and folders"
id cleartube >/dev/null 2>&1 || useradd --system --home /var/lib/cleartube --shell /usr/sbin/nologin cleartube
install -d -o cleartube -g cleartube -m 700 /var/lib/cleartube
install -d /opt/cleartube/app /etc/cleartube

echo "==> Copying ClearTube"
rsync -a --delete "$REPO/network/cleartube_net" /opt/cleartube/app/
install -d /opt/cleartube/app/cleartube_net/extension/src
rsync -a --delete "$REPO/extension/src/" /opt/cleartube/app/cleartube_net/extension/src/
[ -f /etc/cleartube/cleartube.conf ] || install -m 644 "$HERE/cleartube.conf" /etc/cleartube/cleartube.conf

echo "==> Installing Python dependencies (first run can take a few minutes)"
[ -d /opt/cleartube/venv ] || python3 -m venv /opt/cleartube/venv
/opt/cleartube/venv/bin/pip install -q --upgrade pip
/opt/cleartube/venv/bin/pip install -q "mitmproxy>=11"

# systemd-resolved (Ubuntu) holds port 53; turn off just its stub listener.
if systemctl is-active -q systemd-resolved && ss -lunp | grep -q '127.0.0.53:53'; then
  echo "==> Freeing port 53 from systemd-resolved's stub listener"
  mkdir -p /etc/systemd/resolved.conf.d
  printf '[Resolve]\nDNSStubListener=no\n' > /etc/systemd/resolved.conf.d/cleartube.conf
  ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
  systemctl restart systemd-resolved
fi

echo "==> Starting service"
install -m 644 "$HERE/cleartube.service" /etc/systemd/system/cleartube.service
systemctl daemon-reload
systemctl enable --now cleartube
sleep 3
systemctl --no-pager --lines=5 status cleartube || true

IP="$(hostname -I | awk '{print $1}')"
cat <<MSG

ClearTube is running.
  Dashboard + setup guide:  http://$IP/
  Whole-network blocking:   set your router's DNS server to $IP
  YouTube video ads:        follow "step 2" on the dashboard for each device

Give this Pi a fixed IP (DHCP reservation in your router) so devices keep finding it.
MSG
