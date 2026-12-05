"""Conservative compatibility guard for explicit Docker image tags."""
import re

def tag_variant(tag):
    match = re.fullmatch(r"(v?)(\d+(?:\.\d+){1,3})([-+_].+)?", str(tag or ""))
    if not match:
        raise ValueError("Unsupported explicit version tag: %s" % tag)
    return match.group(1), match.group(3) or ""

def require_same_variant(installed, target):
    if tag_variant(installed) != tag_variant(target):
        raise ValueError("Docker image variant mismatch: %s -> %s" % (installed, target))

def compatible_target(installed, candidate):
    """Use the installed variant, never the catalog's foreign variant."""
    prefix, suffix = tag_variant(installed)
    match = re.fullmatch(r"v?(\d+(?:\.\d+){1,3})(?:[-+_].+)?", str(candidate or ""))
    if not match:
        raise ValueError("Unsupported catalog version")
    return prefix + match.group(1) + suffix
