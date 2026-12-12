#!/usr/bin/env bash
# Installs ClearTube on a Raspberry Pi (Raspberry Pi OS / Debian / Ubuntu).
# Run from a checkout of the repo:   sudo ./network/pi/install.sh [--lite]
#
# Full install (64-bit OS): DNS ad blocking + TV ad skipper + YouTube filtering proxy.
# Lite install (32-bit OS, e.g. Pi Zero W / Pi 1 / Pi 2, or --lite): DNS ad blocking +
# TV ad skipper, no proxy. Lite needs no extra Python packages and little memory.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
LITE=0
[ "${1:-}" = "--lite" ] && LITE=1
case "$(uname -m)" in
  aarch64|x86_64) ;;
  armv6l|armv7l)
    if [ "$LITE" -eq 0 ]; then
      echo "==> 32-bit OS ($(uname -m)): installing ClearTube Lite (DNS blocking + TV ad skipper, no YouTube proxy)"
      LITE=1
    fi ;;
  *) echo "Unsupported CPU: $(uname -m)."; exit 1 ;;
esac

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"

echo "==> Installing packages"
apt-get update -qq
if [ "$LITE" -eq 1 ]; then
  apt-get install -y -qq python3 python3-venv rsync iproute2 >/dev/null
else
  apt-get install -y -qq python3 python3-venv python3-dev build-essential libffi-dev rsync iproute2 >/dev/null
fi
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' || {
  echo "ClearTube needs Python 3.11 or newer (found $(python3 -V)). Use Raspberry Pi OS Bookworm or later."; exit 1; }

echo "==> Creating user and folders"
id cleartube >/dev/null 2>&1 || useradd --system --home /var/lib/cleartube --shell /usr/sbin/nologin cleartube
install -d -o cleartube -g cleartube -m 700 /var/lib/cleartube
install -d /opt/cleartube/app /etc/cleartube

echo "==> Copying ClearTube"
rsync -a --delete "$REPO/network/cleartube_net" /opt/cleartube/app/
install -d /opt/cleartube/app/cleartube_net/extension/src
rsync -a --delete "$REPO/extension/src/" /opt/cleartube/app/cleartube_net/extension/src/
[ -f /etc/cleartube/cleartube.conf ] || install -m 644 "$HERE/cleartube.conf" /etc/cleartube/cleartube.conf
if [ "$LITE" -eq 1 ] && ! grep -qE '^CLEARTUBE_ARGS=.*--no-proxy' /etc/cleartube/cleartube.conf; then
  sed -i 's/^CLEARTUBE_ARGS="/CLEARTUBE_ARGS="--no-proxy /' /etc/cleartube/cleartube.conf
fi

[ -d /opt/cleartube/venv ] || python3 -m venv /opt/cleartube/venv
if [ "$LITE" -eq 0 ]; then
  echo "==> Installing Python dependencies (first run can take a few minutes)"
  /opt/cleartube/venv/bin/pip install -q --upgrade pip
  /opt/cleartube/venv/bin/pip install -q "mitmproxy>=11"
fi

# systemd-resolved (Ubuntu) holds port 53; turn off just its stub listener.
# (ss prints the stub as 127.0.0.53%lo:53, hence the loose match.)
if systemctl is-active -q systemd-resolved && ss -lun | grep -qE '127\.0\.0\.5[34](%[a-z0-9]+)?:53[[:space:]]'; then
  echo "==> Freeing port 53 from systemd-resolved's stub listener"
  mkdir -p /etc/systemd/resolved.conf.d
  printf '[Resolve]\nDNSStubListener=no\n' > /etc/systemd/resolved.conf.d/cleartube.conf
  ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
  systemctl restart systemd-resolved
fi

# Anything else on port 53 (Pi-hole, dnsmasq, AdGuard Home) would stop ClearTube's DNS.
if ss -lun | grep -qE ':53[[:space:]]' && ! grep -qE '^CLEARTUBE_ARGS=.*--no-dns' /etc/cleartube/cleartube.conf; then
  echo "Port 53 is already used by another DNS server:"
  ss -lunp | grep -E ':53[[:space:]]' || true
  echo "Either stop it, or keep it and add --no-dns to CLEARTUBE_ARGS in /etc/cleartube/cleartube.conf"
  echo "(ClearTube then runs only the YouTube proxy and dashboard). Re-run this installer afterwards."
  exit 1
fi

echo "==> Starting service"
install -m 644 "$HERE/cleartube.service" /etc/systemd/system/cleartube.service
systemctl daemon-reload
systemctl enable --now cleartube
sleep 8
if ! systemctl is-active -q cleartube; then
  echo "ClearTube failed to start. Last log lines:"
  journalctl -u cleartube --no-pager -n 25
  exit 1
fi

IP="$(hostname -I | awk '{print $1}')"
cat <<MSG

ClearTube is running.
  Dashboard + setup guide:  http://$IP/
  Whole-network blocking:   set your router's DNS server to $IP
  Apple TV / smart TVs:     pair them in "step 3" on the dashboard
MSG
[ "$LITE" -eq 1 ] || cat <<MSG
  YouTube in browsers:      follow "step 2" on the dashboard for each device
MSG
cat <<MSG

Give this Pi a fixed IP (DHCP reservation in your router) so devices keep finding it.
MSG
