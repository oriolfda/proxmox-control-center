#!/usr/bin/env bash
set -euo pipefail

die() { echo "ERROR: $*" >&2; exit 1; }
ask() { local value; read -r -p "$1 [$2]: " value </dev/tty; printf '%s' "${value:-$2}"; }
[[ $EUID == 0 ]] || die "Run as root on Proxmox."
command -v qm >/dev/null || die "Proxmox VE required."

if [[ ${1:-} == --inside ]]; then
    # Guard against accidentally provisioning the physical Proxmox.
    [[ $(hostname -s) == proxmox-lab ]] || die "Expected hostname proxmox-lab."
    systemd-detect-virt --quiet --vm || die "Expected a virtual machine."
    [[ -e /dev/kvm ]] || die "Nested KVM unavailable."
    echo "Inner lab: create TrueNAS and three empty Debian containers."
    pvesm status
    store=$(ask "Guest disk storage" local-lvm)
    iso_store=$(ask "ISO and template storage" local)
    bridge=$(ask "Bridge" vmbr0)
    tn_iso=$(ask "TrueNAS ISO volume (optional; blank skips VM creation)" "")
    if [[ -n $tn_iso ]]; then pvesm path "$tn_iso" >/dev/null; fi
    for id in 100 110 111 112; do
        [[ ! -e /etc/pve/qemu-server/$id.conf && ! -e /etc/pve/lxc/$id.conf ]] || die "Guest ID $id already exists."
    done
    pveam update
    template=$(pveam available --section system | awk '$2 ~ /^debian-13-standard_.*amd64/ {print $2}' | sort -V | tail -1)
    [[ -n $template ]] || die "No Debian 13 template found."
    echo "Create VM 100 and CTs 110 infra, 111 apps, 112 altres in this nested host only."
    [[ $(ask "Proceed (yes/no)" no) == yes ]] || exit 0
    pveam download "$iso_store" "$template"
    if [[ -n $tn_iso ]]; then qm create 100 --name truenas --memory 4096 --cores 2 --cpu host --scsihw virtio-scsi-single --scsi0 "$store:20" --ide2 "$tn_iso,media=cdrom" --net0 "virtio,bridge=$bridge" --boot 'order=ide2;scsi0' --onboot 0; fi
    for spec in '110 infra 2048 16' '111 apps 512 4' '112 altres 512 4'; do
        read -r id name ram disk <<<"$spec"
        pct create "$id" "$iso_store:vztmpl/$template" --hostname "$name" --cores 1 --memory "$ram" --rootfs "$store:$disk" --unprivileged 1 --features nesting=1,keyctl=1 --net0 "name=eth0,bridge=$bridge,ip=dhcp" --onboot 0
        if [[ $id == 110 ]]; then pct start "$id"; fi
    done
    echo "Lab ready. TrueNAS, apps and altres remain stopped to save resources. Keep TrueNAS stopped during PCC tests."
    echo "Run the PCC installer on this nested Proxmox, not the physical host."
    exit 0
fi

[[ ${1:-} == "" ]] || die "Unknown argument."
[[ $(hostname -s) != proxmox-lab ]] || die "Already inside lab; use --inside."
[[ -e /dev/kvm ]] || die "KVM unavailable."
nested=$(cat /sys/module/kvm_intel/parameters/nested /sys/module/kvm_amd/parameters/nested 2>/dev/null || true)
[[ $nested == Y || $nested == 1 ]] || die "Nested virtualization is not enabled. No host configuration changed."

command -v python3 >/dev/null || die "Python 3 required."
avail=$(awk '/MemAvailable:/ {print $2}' /proc/meminfo)
(( avail >= 12*1024*1024 )) || die "Need at least 12 GiB currently available to reserve 8 GiB for the lab."
pvesm status
id=$(ask "New VM ID" "$(pvesh get /cluster/nextid)")
[[ $id =~ ^[0-9]+$ ]] || die "Invalid VM ID."
[[ ! -e /etc/pve/qemu-server/$id.conf && ! -e /etc/pve/lxc/$id.conf ]] || die "Guest ID already used locally."
store=$(ask "VM disk storage" local-lvm)
iso_store=$(ask "ISO storage" local)
iso=$(ask "Existing official Proxmox ISO volume" "$iso_store:iso/proxmox-ve_9.3-1.iso")
source_iso=$(pvesm path "$iso")
[[ -f $source_iso ]] || die "Upload the official Proxmox ISO to the selected storage first."
bridge=$(ask "LAN bridge" vmbr0)
ip link show "$bridge" >/dev/null
# Require explicit opt-in: shared LAN, no isolation from other LAN devices.
if ! command -v proxmox-auto-install-assistant >/dev/null || ! command -v xorriso >/dev/null; then
    echo "Missing ISO preparation packages (proxmox-auto-install-assistant, xorriso) will be installed on this host after confirmation."
fi
echo "VM $id: PROXMOX-LAB; 4 cores, 8 GiB RAM, 64 GiB virtual disk; DHCP on $bridge."
echo "This lab shares your LAN. Do not configure production credentials or mounts."
while true; do
    read -r -s -p "New lab root password (min. 12 characters): " password </dev/tty; echo
    if (( ${#password} < 12 )); then
        echo "Password too short. Please try again." >&2
        continue
    fi
    read -r -s -p "Confirm lab root password: " confirmation </dev/tty; echo
    if [[ $password != "$confirmation" ]]; then
        echo "Passwords do not match. Please try again." >&2
        unset confirmation
        continue
    fi
    unset confirmation
    break
done
[[ $(ask "Create this new VM (yes/no)" no) == yes ]] || exit 0
if ! command -v proxmox-auto-install-assistant >/dev/null || ! command -v xorriso >/dev/null; then
    echo "Installing official Proxmox auto-install assistant (no repository changes)."
    apt-get update
    apt-get install -y --no-install-recommends proxmox-auto-install-assistant xorriso
fi
umask 077
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
# JSON string quoting is compatible with TOML basic strings.
printf '%s' "$password" | python3 -c 'import json,sys; print("[global]\nfqdn = \"proxmox-lab.local\"\nkeyboard = \"es\"\ncountry = \"es\"\ntimezone = \"Europe/Madrid\"\nmailto = \"root@proxmox-lab.local\"\nroot-password = "+json.dumps(sys.stdin.read())+"\n\n[network]\nsource = \"from-dhcp\"\n\n[disk-setup]\nfilesystem = \"ext4\"\ndisk-list = [\"sda\"]")' > "$tmp/answer.toml"
unset password
proxmox-auto-install-assistant validate-answer "$tmp/answer.toml"
target_vol="$iso_store:iso/pcc-lab-$id-auto.iso"
target=$(pvesm path "$target_vol")
[[ ! -e $target ]] || die "Prepared ISO already exists."
proxmox-auto-install-assistant prepare-iso "$source_iso" --fetch-from iso --answer-file "$tmp/answer.toml" --output "$tmp/lab.iso"
install -m 0600 "$tmp/lab.iso" "$target"
qm create "$id" --name PROXMOX-LAB --cpu host --cores 4 --memory 8192 --balloon 0 --scsihw virtio-scsi-single --scsi0 "$store:64" --ide2 "$target_vol,media=cdrom" --net0 "virtio,bridge=$bridge" --boot 'order=scsi0;ide2' --onboot 0
qm start "$id"
echo "VM $id created. Open its Proxmox console to check automated installation and IP."
echo "After boot: detach the prepared ISO (contains lab credentials) and remove only that ISO."
echo "Then upload TrueNAS ISO to the nested host and execute this script there with --inside."
