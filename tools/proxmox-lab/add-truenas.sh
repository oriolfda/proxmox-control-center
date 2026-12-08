#!/usr/bin/env bash
set -euo pipefail
die(){ echo "ERROR: $*" >&2; exit 1; }
[[ $EUID == 0 && $(hostname -s) == proxmox-lab ]] || die "Run only as root inside proxmox-lab."
systemd-detect-virt --quiet --vm || die "Not a virtual machine."
[[ -e /dev/kvm ]] || die "Nested KVM unavailable."
[[ ! -e /etc/pve/qemu-server/100.conf && ! -e /etc/pve/lxc/100.conf ]] || die "Guest 100 already exists; no changes made."
version=25.10.6
file="TrueNAS-SCALE-$version.iso"
url="https://download.truenas.com/TrueNAS-SCALE-Goldeye/$version/$file"
vol="local:iso/$file"
iso=$(pvesm path "$vol")
ip link show vmbr0 >/dev/null
pvesm status
echo "VM 100: 2 cores, 4 GiB RAM (below recommended 8 GiB), 20 GiB boot + 2 x 5 GiB virtual disks."
echo "Disks use thin provisioning on local-lvm; actual free space must be monitored."
echo "VM remains stopped. No existing CT or host configuration is changed."
read -r -p "Create TrueNAS lab VM? [yes/no]: " answer </dev/tty
[[ $answer == yes ]] || exit 0
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
curl -fL --retry 3 "$url.sha256" -o "$tmp/checksum"
hash=$(awk 'NR==1 {print $1}' "$tmp/checksum")
[[ $hash =~ ^[a-fA-F0-9]{64}$ ]] || die "Invalid official checksum."
if [[ ! -f $iso ]]; then
    mkdir -p "$(dirname "$iso")"
    curl -fL --retry 3 "$url" -o "$tmp/$file"
    printf '%s  %s\n' "$hash" "$tmp/$file" | sha256sum -c -
    mv -n "$tmp/$file" "$iso"
fi
printf '%s  %s\n' "$hash" "$iso" | sha256sum -c -
qm create 100 --name truenas --cores 2 --cpu host --memory 4096 --balloon 0 --scsihw virtio-scsi-single --scsi0 local-lvm:20 --scsi1 local-lvm:5 --scsi2 local-lvm:5 --ide2 "$vol,media=cdrom" --net0 virtio,bridge=vmbr0 --boot 'order=ide2;scsi0' --onboot 0
echo "TrueNAS VM 100 created and stopped. Start manually and install to the 20 GiB disk only."
