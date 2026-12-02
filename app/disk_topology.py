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
            disk.update(usage_bytes=fs["fsused"], usage_total=fs["size"], usage_pct=round(100*int(fs["fsused"])/int(fs["size"]),1), role="Sistema de fitxers")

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

def associate_api_pool(result, pool, detail):
    import re
    def leaves(node):
        if isinstance(node, list):
            for item in node:
                yield from leaves(item)
        elif isinstance(node, dict):
            children = node.get("children") or node.get("devices")
            if children:
                yield from leaves(children)
            elif node.get("name"):
                yield str(node["name"])
    names = list(leaves(detail.get("children") or detail.get("devices") or []))
    matched = {}
    for name in names:
        for disk in result["disks"]:
            path = disk.get("devpath") or ""
            serial = disk.get("serial") or ""
            base = path.rsplit("/", 1)[-1]
            leaf = name.rsplit("/", 1)[-1]
            if base and (leaf == base or re.fullmatch(re.escape(base)+r"p?\d+", leaf)) or serial and serial in leaf:
                matched[name] = disk
    for disk in matched.values():
        add_storage(disk, pool["name"], "ZFS", pool["alloc"], pool["size"])
    if names and len(matched) == len(names) and len({d["devpath"] for d in matched.values()}) == 1 and pool["size"]:
        disk = next(iter(matched.values()))
        disk.update(role=pool["name"]+" · ZFS", usage_pct=pool["usage"], usage_bytes=pool["alloc"], usage_total=pool["size"])

def associate_logical(result, block, configs):
    mapping = owners(result, block)
    active = {s["name"]: s for s in result["storages"] if s.get("active")}
    for disk in result["disks"]:
        groups = {s["name"] for s in disk.get("storage_associations", []) if s["type"].startswith("LVM")}
        candidates = []
        for config in configs:
            st = active.get(config.get("storage"))
            if not st or not st.get("total"):
                continue
            if config.get("type") == "lvmthin" and config.get("vgname") in groups:
                candidates.append(st)
            elif config.get("type") == "dir" and config.get("path"):
                path = config["path"]
                mounts = []
                for root in block.get("blockdevices", []):
                    stack = [root]
                    while stack:
                        n = stack.pop()
                        stack.extend(n.get("children") or [])
                        for mount in n.get("mountpoints") or []:
                            if mount and (path == mount or path.startswith(mount.rstrip("/")+"/")):
                                mounts.append((len(mount), n.get("path")))
                if mounts:
                    device = max(mounts)[1]
                    if any(x is disk for x in mapping.get(device, [])):
                        candidates.append(st)
        for st in candidates:
            add_storage(disk, st["name"], st["type"], st["used"], st["total"])
        if candidates and not any(s["type"]=="ZFS" for s in disk.get("storage_associations", [])):
            # Use the largest logical storage, not a sum of possibly overlapping filesystems.
            st = max(candidates, key=lambda x:x["total"])
            disk.update(role=st["name"]+" · "+st["type"], usage_pct=st["usage"], usage_bytes=st["used"], usage_total=st["total"])

def associate_guests(result, block, raw):
    import re
    mapping = owners(result, block)
    vm = name = ""
    for line in raw.splitlines():
        if line.startswith("VM "):
            vm = line[3:].removesuffix(".conf")
            name = ""
        elif line.startswith("name:"):
            name = line.split(":",1)[1].strip()
        elif re.match(r"^(scsi|sata|virtio|ide)\d+:", line):
            device = line.split(":",1)[1].strip().split(",")[0]
            if not device.startswith("/dev/"):
                continue
            for disk in result["disks"]:
                serial = disk.get("serial") or ""
                if any(x is disk for x in mapping.get(device, [])) or (device.startswith("/dev/disk/by-id/") and serial and serial in device):
                    add_storage(disk, "VM "+vm, "Disc assignat")
                    if not disk.get("usage_total"):
                        disk["role"] = "VM "+vm+" · Disc assignat"

def associate_guest_config(result, guest, config):
    import re
    for key, value in config.items():
        if not re.fullmatch(r"(scsi|sata|virtio|ide)\d+", key) or not isinstance(value, str):
            continue
        device = value.split(",")[0].removeprefix("file=")
        if not device.startswith("/dev/"):
            continue
        for disk in result["disks"]:
            serial = disk.get("serial") or ""
            path = disk.get("devpath") or ""
            partitions = {p.get("path") for p in disk.get("partitions", [])}
            if device == path or device in partitions or (device.startswith("/dev/disk/by-id/") and serial and serial in device):
                name = str(guest.get("name") or config.get("name") or guest["vmid"])
                status = guest.get("status")
                state = {"stopped": "Aturada", "running": "En execució"}.get(status, "Estat desconegut")
                add_storage(disk, "VM "+str(guest["vmid"])+" · "+name, state)
                disk["guest_status"] = status
                if disk.get("usage_pct") is None:
                    disk["role"] = name+" · "+state

def associate_pci_guest(result, guest, address, paths):
    import re
    for line in paths.splitlines():
        fields = line.split(None, 1)
        if len(fields) != 2:
            continue
        name, path = fields
        if not any(part == address or ("." not in address and part.startswith(address+".")) for part in path.split("/")):
            continue
        for disk in result["disks"]:
            if disk.get("devpath") != "/dev/"+name:
                continue
            status = guest.get("status")
            state = {"stopped":"Aturada","running":"En execució"}.get(status,"Estat desconegut")
            label = str(guest.get("name") or guest["vmid"])
            add_storage(disk, "VM "+str(guest["vmid"])+" · "+label, state)
            disk["guest_status"] = status
            if disk.get("usage_pct") is None:
                disk["role"] = label+" · "+state

def associate_unimported(result, block, output):
    mapping = owners(result, block)
    pool = state = None
    in_config = False
    for line in output.splitlines():
        fields = line.strip().split()
        if not fields:
            continue
        if fields[0] == "pool:":
            pool, state, in_config = fields[1], None, False
        elif fields[0] == "state:":
            state = fields[1]
        elif fields[0] == "config:":
            in_config = True
        elif in_config and pool and state and len(fields) >= 2:
            path = fields[0] if fields[0].startswith("/dev/") else "/dev/"+fields[0]
            for disk in mapping.get(path, []):
                if not any(p.get("path")==path and p.get("fstype")=="zfs_member" for p in disk.get("partitions", [])) and path != disk.get("devpath"):
                    continue
                label = "No importat" if state in ("ONLINE","DEGRADED") else "No importat · "+state
                add_storage(disk, pool, "ZFS · "+label)
                if disk.get("usage_pct") is None:
                    disk["role"] = pool+" · "+label
