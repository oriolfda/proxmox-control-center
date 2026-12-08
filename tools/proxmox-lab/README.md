# Minimal nested Proxmox lab for PCC installer testing

Two stages of the same script. No PCC installation, production mounts or host
network changes. The lab uses the normal LAN (not isolated); keep production
credentials out of it. Existing guests are not adopted or deleted.

1. On the physical Proxmox, ensure nested KVM is enabled and install the official
   proxmox-auto-install-assistant package if missing. Upload an official Proxmox
   ISO to ISO storage. Execute:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/tools/proxmox-lab/create-lab.sh -o /tmp/pcc-lab.sh
   bash /tmp/pcc-lab.sh
   ```

2. Check the VM console for completion and its DHCP IP. Log in to the nested
   Proxmox at https://IP:8006. Detach and remove the generated lab-only ISO
   (it contains the lab root password). Upload a TrueNAS ISO to the nested host.
   Run the same download command **inside the nested Proxmox shell**, followed by:

   ```bash
   bash /tmp/pcc-lab.sh --inside
   ```

3. Three Debian CTs are created and started. TrueNAS is prepared with an ISO
   and a virtual boot disk; install it manually if needed. No pool is required
   for installer testing. The TrueNAS VM is initially stopped to save RAM.

4. Test PCC from the nested host using the QA installer, first creating a new CT,
   then selecting an existing CT. The default infra CT has deliberately minimal
   resources; increase its RAM/disk before building PCC (2 GiB/16 GiB recommended).
   Do not use a physical production CT for tests.

This script requires pre-uploaded ISOs rather than guessing download locations.
The Proxmox installation is unattended through the official answer ISO; the
handoff to the inner host is manual. No real nested KVM test has been performed
by repository CI. A failed operation leaves its new guests for inspection.
