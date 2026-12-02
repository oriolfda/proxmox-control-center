"""Read-only block topology; filesystem usage is not physical allocation."""
def enrich(result, block):
    roots = {d.get("path"): d for d in block.get("blockdevices", [])}
    def walk(node):
        yield node
        for child in node.get("children") or []:
            yield from walk(child)
    for disk in result["disks"]:
        root = roots.get(disk.get("devpath"))
        if not root:
            continue
        nodes = list(walk(root))
        disk["partitions"] = [{"path": n.get("path"), "type": n.get("type"), "fstype": n.get("fstype"), "mountpoints": n.get("mountpoints")} for n in nodes[1:]]
        roles = []
        if any("/" in (n.get("mountpoints") or []) for n in nodes):
            roles.append("Sistema Proxmox")
        if any(n.get("fstype") == "LVM2_member" for n in nodes):
            roles.append("LVM")
        if any(n.get("fstype") == "zfs_member" for n in nodes):
            roles.append("ZFS")
        disk["role"] = " · ".join(roles) or "Ús no identificat"
        # A mounted filesystem's utilization is meaningful only with its own denominator.
        filesystems = [n for n in nodes if n.get("fsused") is not None and n.get("size") and n.get("type") in ("disk", "part")]
        if len(filesystems) == 1 and not roles:
            fs = filesystems[0]
            disk.update(usage_bytes=fs["fsused"], usage_total=fs["size"], usage_pct=round(100*fs["fsused"]/fs["size"],1), role="Sistema de fitxers")
