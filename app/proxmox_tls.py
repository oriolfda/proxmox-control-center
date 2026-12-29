"""TLS trust scoped to Proxmox clients."""
import ssl
from pathlib import Path

import certifi

from app.site_config import site_config_path


def proxmox_verify(enabled):
    if not enabled:
        return False
    ca = Path(site_config_path()).with_name("proxmox-ca.pem")
    if not ca.exists():
        return True
    context = ssl.create_default_context(cafile=certifi.where())
    context.load_verify_locations(cafile=str(ca))
    return context
