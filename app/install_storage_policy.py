"""Infer private bind mounts solely from rendered service contracts."""
import posixpath


def private_mount_images(compose, path):
    """None preserves legacy handling. A tuple requires local image verification."""
    images = set()
    writable = False
    for service in compose.get("services", {}).values():
        if service.get("volumes_from") or service.get("extends"):
            return None
        for volume in service.get("volumes") or []:
            if isinstance(volume, str):
                parts = volume.split(":", 2)
                if len(parts) < 2:
                    continue
                source = parts[0]
                readonly = len(parts) == 3 and "ro" in parts[2].split(",")
            elif isinstance(volume, dict):
                if volume.get("type") != "bind":
                    continue
                source = volume.get("source") or ""
                readonly = volume.get("read_only", False)
            else:
                return None
            if not source.startswith("/"):
                continue
            source = posixpath.normpath(source)
            if source != path:
                if path.startswith(source.rstrip("/") + "/") or source.startswith(path + "/"):
                    return None
                continue
            writable |= not readonly
            # All consumers must agree, including read-only and init services.
            if (service.get("privileged") or service.get("userns_mode")
                    or service.get("cap_add") or service.get("build")
                    or "ALL" not in (service.get("cap_drop") or [])):
                return None
            user = service.get("user")
            if user is None or user == "":
                image = service.get("image")
                if not image or "$" in image:
                    return None
                images.add(image)
            elif str(user) not in ("0", "0:0"):
                return None
    return tuple(sorted(images)) if writable else None
