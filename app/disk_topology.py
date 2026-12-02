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

def owners(result, block):
    mapping = {}
    def walk(node, disk):
        if node.get("path"):
            mapping.setdefault(node["path"], []).append(disk)
        for child in node.get("children") or []:
            walk(child, disk)
    disks = {d.get("devpath"): d for d in result["disks"]}
    for root in block.get("blockdevices", []):
        if root.get("path") in disks:
            walk(root, disks[root["path"]])
    return mapping

def add_storage(disk, name, kind, used=None, total=None):
    entry = {"name": name, "type": kind, "used": used, "total": total}
    if entry not in disk.setdefault("storage_associations", []):
        disk["storage_associations"].append(entry)

def associate_zfs(result, block, status):
    mapping = owners(result, block)
    pools = {p["name"]: p for p in result["pools"]}
    pool = None
    members = {}
    for line in status.splitlines():
        fields = line.strip().split()
        if len(fields) >= 2 and fields[0] == "pool:":
            pool = fields[1]
        elif pool in pools and fields and fields[0].startswith("/dev/"):
            for disk in mapping.get(fields[0], []):
                members.setdefault(pool, {})[disk["devpath"]] = disk
    for name, disks in members.items():
        p = pools[name]
        for disk in disks.values():
            add_storage(disk, name, "ZFS", p["alloc"], p["size"])
            if len(disks) == 1 and p["size"]:
                disk.update(role=name+" · ZFS", usage_pct=p["usage"], usage_bytes=p["alloc"], usage_total=p["size"])

def associate_lvm(result, block, report):
    mapping = owners(result, block)
    for section in report.get("report", []):
        for pv in section.get("pv", []):
            for disk in mapping.get(pv.get("pv_name"), []):
                total = int(float(pv["pv_size"]))
                free = int(float(pv["pv_free"]))
                add_storage(disk, pv.get("vg_name") or "LVM", "LVM · assignat", total-free, total)
