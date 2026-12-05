"""Conservative post-validation retention for explicitly versioned Docker images."""
import re
import shlex

from app.remote import run


def _version(tag):
    if not re.fullmatch(r"v?\d+(?:\.\d+)+", tag):
        return None
    return tuple(int(part) for part in tag.lstrip("v").split("."))


def _id(host, image):
    value = run(host, "docker image inspect --format '{{.Id}}' " + shlex.quote(image)).strip()
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise RuntimeError("Unexpected image ID")
    return value


def retain_images(host, pairs):
    """Keep installed and previous tags; never force removal or prune globally."""
    result = {"removed": [], "skipped": [], "warnings": []}
    try:
        for previous, current in pairs:
            repo, old = previous.rsplit(":", 1)
            new_repo, new = current.rsplit(":", 1)
            if repo != new_repo or not _version(old) or not _version(new) or _version(new) <= _version(old) or old.startswith("v") != new.startswith("v"):
                result["skipped"].append(previous)
                continue
            protected = {_id(host, previous), _id(host, current)}
            rows = run(host, "docker image ls --no-trunc --format '{{.Repository}} {{.Tag}} {{.ID}}' " + shlex.quote(repo)).splitlines()
            for row in rows:
                repository, tag, image_id = row.split()
                version = _version(tag)
                if repository != repo or tag in (old, new) or not version or tag.startswith("v") != old.startswith("v") or version >= _version(old):
                    continue
                candidate = repository + ":" + tag
                if image_id in protected:
                    result["skipped"].append(candidate)
                    continue
                try:
                    # Include stopped containers. Recheck immediately before removal.
                    if run(host, "docker ps -aq --filter ancestor=" + shlex.quote(image_id)).strip():
                        result["skipped"].append(candidate)
                        continue
                    if _id(host, candidate) != image_id:
                        result["skipped"].append(candidate)
                        continue
                    run(host, "docker image rm --no-prune " + shlex.quote(candidate), timeout=60)
                    result["removed"].append(candidate)
                except Exception as exc:
                    result["warnings"].append(str(exc))
    except Exception as exc:
        result["warnings"].append(str(exc))
    return result


def retain_plan_images(host, plan):
    try:
        target = plan["target"]
        pairs = [(c["image"], c["image"].rsplit(":", 1)[0] + ":" + target)
                 for c in plan["components"]]
        return retain_images(host, pairs)
    except Exception as exc:
        return {"removed": [], "skipped": [], "warnings": [str(exc)]}
