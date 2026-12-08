import hashlib
import os
import subprocess
import tempfile


class ManagedHostSshError(RuntimeError):
    pass


def _ssh_diagnostic(result):
    if result.returncode != 255:
        return None
    detail = result.stderr.lower()
    if "host key verification failed" in detail or "remote host identification has changed" in detail:
        return "SSH host key changed or not trusted"
    if "permission denied" in detail:
        return "SSH authentication rejected"
    if any(reason in detail for reason in (
        "connection refused", "connection timed out", "no route to host",
        "network is unreachable", "could not resolve hostname",
        "connection reset", "connection closed",
    )):
        return "SSH connection unavailable"
    return None


def _run_ssh(*args, **kwargs):
    try:
        return subprocess.run(*args, **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise ManagedHostSshError("SSH connection unavailable") from exc


def _address(value):
    value = str(value or "").strip()
    if not value or any(char.isspace() for char in value):
        raise ManagedHostSshError("Adreça SSH no vàlida.")
    return value


def scan_host_key(address, port=22, timeout=8):
    address = _address(address)
    port = int(port or 22)
    result = _run_ssh(
        ["ssh-keyscan", "-T", str(max(1, int(timeout))), "-p", str(port), address],
        capture_output=True,
        text=True,
        timeout=timeout + 2,
    )
    records = [
        line for line in result.stdout.splitlines()
        if line and not line.startswith("#")
    ]
    if not records:
        raise ManagedHostSshError("No s'ha pogut obtenir la host key SSH.")

    fingerprints = []
    for record in records:
        key = " ".join(record.split()[1:3]) + "\n"
        fingerprint = subprocess.run(
            ["ssh-keygen", "-lf", "-", "-E", "sha256"],
            input=key,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if fingerprint.returncode == 0:
            parts = fingerprint.stdout.strip().split()
            if len(parts) >= 2:
                fingerprints.append(parts[1])
    if not fingerprints:
        raise ManagedHostSshError("No s'ha pogut calcular la fingerprint SSH.")
    return {
        "records": "\n".join(records) + "\n",
        "fingerprints": sorted(set(fingerprints)),
    }


def run_with_password(
    address,
    user,
    password,
    command,
    *,
    expected_fingerprint,
    port=22,
    timeout=30,
    input_text=None,
):
    address = _address(address)
    user = str(user or "").strip()
    password = str(password or "")
    if not user or not password:
        raise ManagedHostSshError("Cal l'accés administratiu temporal.")

    scanned = scan_host_key(address, port=port)
    if expected_fingerprint not in scanned["fingerprints"]:
        raise ManagedHostSshError("SSH host key changed or not trusted")

    with tempfile.TemporaryDirectory(prefix="pcc-host-bootstrap-") as directory:
        known_hosts = os.path.join(directory, "known_hosts")
        askpass = os.path.join(directory, "askpass")
        with open(known_hosts, "w", encoding="utf-8") as handle:
            handle.write(scanned["records"])
        with open(askpass, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nprintf '%s\\n' \"$PCC_TEMP_SSH_PASSWORD\"\n")
        os.chmod(known_hosts, 0o600)
        os.chmod(askpass, 0o700)

        env = os.environ.copy()
        env.update({
            "PCC_TEMP_SSH_PASSWORD": password,
            "SSH_ASKPASS": askpass,
            "SSH_ASKPASS_REQUIRE": "force",
            "DISPLAY": "pcc:0",
        })
        cmd = [
            "setsid", "-w", "ssh",
            "-p", str(int(port or 22)),
            "-o", "BatchMode=no",
            "-o", "NumberOfPasswordPrompts=1",
            "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={known_hosts}",
            "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "ConnectTimeout=5",
            f"{user}@{address}",
            command,
        ]
        result = _run_ssh(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    if result.returncode != 0:
        diagnostic = _ssh_diagnostic(result)
        if diagnostic:
            raise ManagedHostSshError(diagnostic)
        detail = (result.stderr.strip() or result.stdout.strip() or "sense detall remot")
        detail = detail[:1000]
        raise ManagedHostSshError(
            f"L'accés SSH temporal ha fallat (exit {result.returncode}): {detail}"
        )
    return result.stdout.strip()


def inspect_with_password(access):
    output = run_with_password(
        access.get("address"),
        access.get("user"),
        access.get("password"),
        inspection_command(),
        expected_fingerprint=access.get("host_key_fingerprint"),
        port=access.get("port") or 22,
        timeout=30,
    )
    return parse_inspection(output, access)


def inspection_command():
    return "\n".join((
        "set -eu",
        "printf 'accessible=yes\\n'",
        "printf 'architecture=%s\\n' \"$(uname -m)\"",
        ". /etc/os-release; printf 'os_id=%s\\n' \"${ID:-unknown}\"; printf 'os_version=%s\\n' \"${VERSION_ID:-unknown}\"",
        "command -v docker >/dev/null 2>&1 && printf 'docker=yes\\n' || printf 'docker=no\\n'",
        "docker compose version >/dev/null 2>&1 && printf 'compose_v2=yes\\n' || printf 'compose_v2=no\\n'",
        "test -r /etc/proxmox-control-center/managed-host.env && . /etc/proxmox-control-center/managed-host.env; printf 'host_mode=%s\\n' \"${PCC_HOST_MODE:-}\"",
        "test -x /usr/local/sbin/controlcenter-install && test -x /usr/local/sbin/controlcenter-compose && printf 'lifecycle_wrapper=yes\\n' || printf 'lifecycle_wrapper=no\\n'",
        "id controlcenter >/dev/null 2>&1 && sudo -n /usr/local/sbin/controlcenter-install host-ready >/dev/null 2>&1 && sudo -n /usr/local/sbin/controlcenter-install inventory >/dev/null 2>&1 && printf 'restricted_access=yes\\npermissions_ready=yes\\n' || printf 'restricted_access=no\\npermissions_ready=no\\n'",
        "test -d \"${PCC_MANAGED_STORAGE_ROOT:-/srv/pcc/apps}\" && printf 'storage_ready=yes\\n' || printf 'storage_ready=no\\n'",
        "test -d \"${PCC_MANAGED_STORAGE_ROOT:-/srv/pcc/apps}\" && [ -z \"$(find \"${PCC_MANAGED_STORAGE_ROOT:-/srv/pcc/apps}\" -mindepth 1 -maxdepth 1 -print -quit 2>/dev/null)\" ] && printf 'storage_empty=yes\\n' || printf 'storage_empty=no\\n'",
        "df -PB1 / 2>/dev/null | awk 'NR==2 {print \"free_bytes=\"$4}'",
    ))


def parse_inspection(output, access):
    values = {}
    for line in output.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key.strip()] = value.strip()
    return {
        "accessible": values.get("accessible") == "yes",
        "restricted_access": values.get("restricted_access") == "yes",
        "architecture": values.get("architecture"),
        "os_id": values.get("os_id"),
        "os_version": values.get("os_version"),
        "docker": values.get("docker") == "yes",
        "compose_v2": values.get("compose_v2") == "yes",
        "host_mode": values.get("host_mode"),
        "lifecycle_wrapper": values.get("lifecycle_wrapper") == "yes",
        "permissions_ready": values.get("permissions_ready") == "yes",
        "storage_ready": values.get("storage_ready") == "yes",
        "storage_empty": values.get("storage_empty") == "yes",
        "free_bytes": int(values["free_bytes"])
        if str(values.get("free_bytes") or "").isdigit()
        else None,
        "storage_root": access.get("storage_root"),
    }


def run_with_private_key(
    address,
    user,
    private_key,
    known_hosts,
    command,
    *,
    port=22,
    timeout=30,
    input_text=None,
):
    address = _address(address)
    with tempfile.TemporaryDirectory(prefix="pcc-managed-validate-") as directory:
        key_path = os.path.join(directory, "id_ed25519")
        known_hosts_path = os.path.join(directory, "known_hosts")
        with open(key_path, "w", encoding="utf-8") as handle:
            handle.write(str(private_key).rstrip() + "\n")
        with open(known_hosts_path, "w", encoding="utf-8") as handle:
            handle.write(str(known_hosts).rstrip() + "\n")
        os.chmod(key_path, 0o600)
        os.chmod(known_hosts_path, 0o600)
        result = _run_ssh(
            [
                "ssh", "-i", key_path, "-p", str(int(port or 22)),
                "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                "-o", f"UserKnownHostsFile={known_hosts_path}",
                "-o", "GlobalKnownHostsFile=/dev/null", "-o", "ConnectTimeout=5",
                f"{user}@{address}", command,
            ],
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    if result.returncode != 0:
        diagnostic = _ssh_diagnostic(result)
        if diagnostic:
            raise ManagedHostSshError(diagnostic)
        detail = (result.stderr.strip() or result.stdout.strip() or "sense detall remot")
        detail = detail[:1000]
        raise ManagedHostSshError(
            f"L'operació SSH amb la identitat PCC ha fallat (exit {result.returncode}): {detail}"
        )
    return result.stdout.strip()


def inspect_with_private_key(access, private_key, known_hosts, *, user="controlcenter"):
    output = run_with_private_key(
        access.get("address"),
        user,
        private_key,
        known_hosts,
        inspection_command(),
        port=access.get("port") or 22,
        timeout=30,
    )
    return parse_inspection(output, access)
