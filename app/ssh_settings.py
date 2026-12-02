"""Shared SSH identity inventory and verified connection setup."""
import re
import uuid
import subprocess
import base64
import hashlib
import shlex
from urllib.parse import urlsplit
from app.proxmox_provider import public_proxmox_status
from pathlib import Path
from app import site_config as site
from app.credential_store import credential_root, load_credential_secret, set_credential
from app.managed_host_runtime import generate_ssh_keypair
from app.remote import run

def inventory():
    identities = []
    for path in Path(credential_root()).glob("*/*/metadata.json"):
        ref = "credential:" + "/".join(path.parts[-3:-1])
        try:
            secret = load_credential_secret(ref)
            if secret.get("private_key") and ref.startswith("credential:ssh/"):
                identities.append({"ref": ref, "public_key": secret.get("public_key", "")})
        except (ValueError, RuntimeError, OSError):
            continue
    connections = []
    for host in site.SITE_CONFIG.hosts:
        endpoint = host.endpoints.get("ssh") or {}
        if host.credential_refs.get("ssh"):
            connections.append({"host": host.primary_address, "user": endpoint.get("user"), "ref": host.credential_refs["ssh"], "module": "Apps"})
    network = site.SITE_CONFIG.provider_config("proxmox").get("network_ssh") or {}
    if network.get("host"):
        connections.append({"host": network["host"], "user": network.get("user"), "ref": network.get("credential_ref"), "module": "Xarxa"})
    return {"identities": identities, "connections": connections, "proxmox_host": urlsplit(public_proxmox_status(site.SITE_CONFIG).get("url") or "").hostname or ""}

def generate():
    private, public = generate_ssh_keypair()
    ref = "credential:ssh/" + uuid.uuid4().hex
    set_credential(ref, {"private_key": private, "public_key": public}, kind="ssh")
    return {"ref": ref, "public_key": public}

def fingerprint(record):
    fields = record.split()
    if len(fields) != 3 or fields[1] != "ssh-ed25519":
        raise ValueError("Clau ED25519 no vàlida")
    return "SHA256:" + base64.b64encode(hashlib.sha256(base64.b64decode(fields[2], validate=True)).digest()).decode().rstrip("=")

def prepare(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if host != inventory()["proxmox_host"] or not host or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Host o usuari no vàlid")
    if not ref.startswith("credential:ssh/"):
        raise ValueError("Identitat no vàlida")
    public = load_credential_secret(ref).get("public_key", "").strip()
    if not public or "\n" in public:
        raise ValueError("Clau pública no disponible")
    scan = subprocess.run(["ssh-keyscan", "-T", "5", "-t", "ed25519", host], capture_output=True, text=True, timeout=10)
    records = [line.strip() for line in scan.stdout.splitlines() if line.startswith(host + " ")]
    if not records:
        raise ValueError("No s'ha pogut detectar la clau del servidor")
    record = records[0]
    key = shlex.quote(public)
    command = 'test "$(id -un)" = ' + shlex.quote(user) + " && (umask 077; mkdir -p ~/.ssh && touch ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys && (grep -qxF -- " + key + " ~/.ssh/authorized_keys || printf '%s\\n' " + key + " >> ~/.ssh/authorized_keys) && ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub)"
    return {"ok": True, "record": record, "fingerprint": fingerprint(record), "command": command}

def configure(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]*", host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Host o usuari no vàlid")
    if not load_credential_secret(ref).get("private_key"):
        raise ValueError("Identitat no vàlida")
    records = str(data.get("host_key_records", "")).strip()
    if not records or "\n" in records or not records.startswith(host + " "):
        raise ValueError("Cal la clau pública del servidor, verificada independentment")
    if host != inventory()["proxmox_host"] or not ref.startswith("credential:ssh/") or fingerprint(records) != str(data.get("confirmed_fingerprint", "")).strip():
        raise ValueError("El fingerprint confirmat no coincideix")
    endpoint = {"user": user, "host_key_records": records}
    run({"ip": host, "endpoints": {"ssh": endpoint}, "credential_refs": {"ssh": ref}}, "test -d /sys/class/net && command -v ip && command -v pveversion", timeout=15)
    config = site.SITE_CONFIG.provider_config("proxmox")
    updated = site.SITE_CONFIG.with_provider_config("proxmox", {**config, "network_ssh": {"host": host, "user": user, "credential_ref": ref, "host_key_records": records}})
    path = site.save_site_config(updated)
    site.activate_site_config(updated, path=path)
    return {"ok": True}

def network_host(config):
    return {"ip": config["host"], "endpoints": {"ssh": {"user": config["user"], "host_key_records": config.get("host_key_records", "")}}, "credential_refs": {"ssh": config["credential_ref"]}}
