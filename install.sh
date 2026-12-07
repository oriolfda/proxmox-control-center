#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$root/installer/pcc_installer.py" && ! -x /usr/sbin/pct ]]; then
  cd "$root"
  exec python3 installer/pcc_installer.py "$@"
fi
if [[ ! -x /usr/sbin/pct ]]; then
  echo "Run on a Proxmox node, or use a complete PCC checkout on a Docker host." >&2
  exit 1
fi
if [[ -f "$root/installer/proxmox_bootstrap.py" ]]; then
  exec python3 "$root/installer/proxmox_bootstrap.py" "$@"
fi
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/installer/proxmox_bootstrap.py -o "$tmp/bootstrap.py"
python3 "$tmp/bootstrap.py" "$@"
