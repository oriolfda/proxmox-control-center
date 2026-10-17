import base64
import hashlib
import os
import shlex
import subprocess
import tempfile
from pathlib import Path

from app.managed_host_ssh import run_with_password, run_with_private_key


ASSET_ROOT = Path(__file__).with_name("assets")


RUNTIME_ASSETS = (
    ("controlcenter-install", "/usr/local/sbin/controlcenter-install"),
    ("controlcenter-compose", "/usr/local/sbin/controlcenter-compose"),
    ("controlcenter-compose-file", "/usr/local/sbin/controlcenter-compose-file"),
    ("controlcenter-rsa-jwk", "/usr/local/libexec/proxmox-control-center/controlcenter-rsa-jwk"),
)

def runtime_asset_hashes():
    return {
        target: hashlib.sha256((ASSET_ROOT / name).read_bytes()).hexdigest()
        for name, target in RUNTIME_ASSETS
    }

def runtime_revision():
    payload = "\n".join(f"{path}:{digest}" for path, digest in sorted(runtime_asset_hashes().items()))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]

def runtime_health_command():
    lines = ["set -eu"]
    for _name, target in RUNTIME_ASSETS:
        quoted = shlex.quote(target)
        lines.append(f"test -f {quoted} && printf 'asset|{target}|%s\\n' \"$(sha256sum {quoted} | awk '{{print $1}}')\" || printf 'asset|{target}|missing\\n'")
    return "\n".join(lines)

def parse_runtime_health(output):
    expected = runtime_asset_hashes()
    actual = {}
    for line in str(output or "").splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and parts[0] == "asset":
            actual[parts[1]] = parts[2]
    mismatches = [path for path, digest in expected.items() if actual.get(path) != digest]
    return {
        "revision": runtime_revision(),
        "status": "current" if not mismatches else "update_available",
        "current": not mismatches,
        "mismatches": mismatches,
    }

def verify_runtime_with_private_key(access, private_key, known_hosts):
    """Validate the exact canonical PCC runtime installed by preparation/reconcile."""
    output = run_with_private_key(
        access.get("address"),
        "controlcenter",
        private_key,
        known_hosts,
        runtime_health_command(),
        port=access.get("port") or 22,
        timeout=30,
    )
    return parse_runtime_health(output)


def runtime_reconcile_command(vmid):
    vmid = int(vmid)
    writes = []
    for name, target in RUNTIME_ASSETS:
        encoded = _encoded_asset(name)
        writes.append(f"printf '%s' '{encoded}' | base64 -d > {shlex.quote(target)}")
    expected = runtime_asset_hashes()
    verifies = [f"test \"$(sha256sum {shlex.quote(path)} | awk '{{print $1}}')\" = {shlex.quote(digest)}" for path, digest in expected.items()]
    body = "\n".join([
        "set -eu",
        "test -f /etc/proxmox-control-center/managed-host.env",
        "id controlcenter >/dev/null 2>&1",
        "install -d -o root -g root -m 0755 /usr/local/libexec/proxmox-control-center",
        *writes,
        "chmod 0755 /usr/local/sbin/controlcenter-install /usr/local/sbin/controlcenter-compose /usr/local/sbin/controlcenter-compose-file /usr/local/libexec/proxmox-control-center/controlcenter-rsa-jwk",
        "cat > /etc/sudoers.d/proxmox-control-center <<'EOF'",
        "controlcenter ALL=(root) NOPASSWD: /usr/local/sbin/controlcenter-install *, /usr/local/sbin/controlcenter-compose *, /usr/local/sbin/controlcenter-compose-file *",
        "EOF",
        "chmod 0440 /etc/sudoers.d/proxmox-control-center",
        "visudo -cf /etc/sudoers.d/proxmox-control-center",
        *verifies,
        "/usr/local/sbin/controlcenter-install host-ready",
        f"printf 'PCC runtime {runtime_revision()} actualitzat correctament.\\n'",
    ])
    return f"pct exec {vmid} -- sh -s <<'PCC_RUNTIME'\n{body}\nPCC_RUNTIME"


def generate_ssh_keypair():
    with tempfile.TemporaryDirectory(prefix="pcc-managed-key-") as directory:
        path = os.path.join(directory, "id_ed25519")
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "pcc-managed-host", "-f", path],
            check=True,
            capture_output=True,
            timeout=15,
        )
        private_key = Path(path).read_text(encoding="utf-8")
        public_key = Path(path + ".pub").read_text(encoding="utf-8").strip()
    return private_key, public_key


def _encoded_asset(name):
    return base64.b64encode((ASSET_ROOT / name).read_bytes()).decode("ascii")


def lxc_bootstrap_command(vmid, public_key):
    vmid = int(vmid)
    quoted_key = shlex.quote(str(public_key).strip())
    return f"""pct exec {vmid} -- sh -s <<'PCC_BOOTSTRAP'
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends openssh-server sudo
getent group pcc-bootstrap >/dev/null || groupadd --system pcc-bootstrap
if ! id pcc-bootstrap >/dev/null 2>&1; then
  # useradd --system may pick an UID that is absent from /etc/passwd but already
  # visible in this LXC through container/user namespaces. Such a collision
  # makes pgrep/userdel mistake unrelated services for bootstrap processes.
  bootstrap_uid=''
  candidate=998
  while [ "$candidate" -ge 700 ]; do
    if ! getent passwd "$candidate" >/dev/null 2>&1 && \
       ! awk -v uid="$candidate" '$1 == "Uid:" && $2 == uid {{ found=1; exit }} END {{ exit !found }}' /proc/[0-9]*/status 2>/dev/null; then
      bootstrap_uid=$candidate
      break
    fi
    candidate=$((candidate - 1))
  done
  test -n "$bootstrap_uid" || {{ echo 'No collision-free bootstrap UID available.' >&2; exit 27; }}
  useradd --system --uid "$bootstrap_uid" --create-home --shell /bin/sh --gid pcc-bootstrap pcc-bootstrap
fi
install -d -o pcc-bootstrap -g pcc-bootstrap -m 0700 /home/pcc-bootstrap/.ssh
printf '%s\\n' {quoted_key} > /home/pcc-bootstrap/.ssh/authorized_keys
chown pcc-bootstrap:pcc-bootstrap /home/pcc-bootstrap/.ssh/authorized_keys
chmod 0600 /home/pcc-bootstrap/.ssh/authorized_keys
printf '%s\\n' 'pcc-bootstrap ALL=(root) NOPASSWD: /bin/sh -s' > /etc/sudoers.d/pcc-bootstrap
chmod 0440 /etc/sudoers.d/pcc-bootstrap
visudo -cf /etc/sudoers.d/pcc-bootstrap
systemctl enable --now ssh
PCC_BOOTSTRAP
"""


def preparation_script(public_key, storage_root, *, adopt_existing_runtime=False):
    quoted_key = shlex.quote(str(public_key).strip())
    quoted_root = shlex.quote(str(storage_root).rstrip("/"))
    install_asset = _encoded_asset("controlcenter-install")
    compose_asset = _encoded_asset("controlcenter-compose")
    compose_file_asset = _encoded_asset("controlcenter-compose-file")
    rsa_asset = _encoded_asset("controlcenter-rsa-jwk")
    adopt = "yes" if adopt_existing_runtime else "no"
    return f"""set -eu
if [ "$(id -u)" -ne 0 ]; then exec sudo -n sh -s; fi
. /etc/os-release
case "${{ID:-}}" in debian|ubuntu) ;; *) echo 'Unsupported guest OS' >&2; exit 3 ;; esac
export DEBIAN_FRONTEND=noninteractive
adopt_existing_runtime={adopt}
if [ "$adopt_existing_runtime" = no ]; then
  apt-get update
  apt-get install -y --no-install-recommends ca-certificates curl gpg python3-yaml python3-cryptography sudo
fi
if [ "$adopt_existing_runtime" = no ] && ! docker compose version >/dev/null 2>&1; then
  install -d -m 0755 /etc/apt/keyrings
  curl --fail --silent --show-error --location "https://download.docker.com/linux/${{ID}}/gpg" -o /etc/apt/keyrings/docker.asc
  fingerprint=$(gpg --show-keys --with-colons /etc/apt/keyrings/docker.asc | awk -F: '$1=="fpr" {{print $10; exit}}')
  test "$fingerprint" = "9DC858229FC7DD38854AE2D88D81803C0EBFCD88"
  chmod 0644 /etc/apt/keyrings/docker.asc
  arch=$(dpkg --print-architecture)
  codename=${{VERSION_CODENAME:-}}
  test -n "$codename"
  printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/%s %s stable\\n' "$arch" "$ID" "$codename" > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
if [ "$adopt_existing_runtime" = no ]; then
  systemctl enable --now docker
else
  command -v docker >/dev/null
  docker compose version >/dev/null
  command -v sudo >/dev/null
fi
getent group controlcenter >/dev/null || groupadd --system controlcenter
id controlcenter >/dev/null 2>&1 || useradd --system --create-home --shell /bin/sh --gid controlcenter controlcenter
install -d -o controlcenter -g controlcenter -m 0700 /home/controlcenter/.ssh
touch /home/controlcenter/.ssh/authorized_keys
grep -qxF {quoted_key} /home/controlcenter/.ssh/authorized_keys || printf '%s\\n' {quoted_key} >> /home/controlcenter/.ssh/authorized_keys
chown controlcenter:controlcenter /home/controlcenter/.ssh/authorized_keys
chmod 0600 /home/controlcenter/.ssh/authorized_keys
install -d -o root -g root -m 0755 /usr/local/libexec/proxmox-control-center
printf '%s' '{install_asset}' | base64 -d > /usr/local/sbin/controlcenter-install
printf '%s' '{compose_asset}' | base64 -d > /usr/local/sbin/controlcenter-compose
printf '%s' '{compose_file_asset}' | base64 -d > /usr/local/sbin/controlcenter-compose-file
printf '%s' '{rsa_asset}' | base64 -d > /usr/local/libexec/proxmox-control-center/controlcenter-rsa-jwk
chmod 0755 /usr/local/sbin/controlcenter-install /usr/local/sbin/controlcenter-compose /usr/local/sbin/controlcenter-compose-file /usr/local/libexec/proxmox-control-center/controlcenter-rsa-jwk
install -d -o root -g root -m 0755 /etc/proxmox-control-center
if [ "$adopt_existing_runtime" = yes ]; then
  printf 'PCC_HOST_MODE=adopt_existing_runtime\\n' > /etc/proxmox-control-center/managed-host.env
else
  install -d -o controlcenter -g controlcenter -m 0750 {quoted_root}
  printf 'PCC_HOST_MODE=prepare_host\\nPCC_MANAGED_STORAGE_ROOT=%s\\n' {quoted_root} > /etc/proxmox-control-center/managed-host.env
fi
chmod 0644 /etc/proxmox-control-center/managed-host.env
cat > /etc/sudoers.d/proxmox-control-center <<'EOF'
controlcenter ALL=(root) NOPASSWD: /usr/local/sbin/controlcenter-install *, /usr/local/sbin/controlcenter-compose *, /usr/local/sbin/controlcenter-compose-file *
EOF
chmod 0440 /etc/sudoers.d/proxmox-control-center
visudo -cf /etc/sudoers.d/proxmox-control-center
/usr/local/sbin/controlcenter-install host-ready
"""


def rollback_script(public_key, storage_root):
    quoted_key = shlex.quote(str(public_key).strip())
    quoted_root = shlex.quote(str(storage_root).rstrip("/"))
    return f"""set -eu
if [ "$(id -u)" -ne 0 ]; then exec sudo -n sh -s; fi
if [ -f /home/controlcenter/.ssh/authorized_keys ]; then
  temporary=$(mktemp)
  grep -vxF {quoted_key} /home/controlcenter/.ssh/authorized_keys > "$temporary" || true
  install -o controlcenter -g controlcenter -m 0600 "$temporary" /home/controlcenter/.ssh/authorized_keys
  rm -f "$temporary"
fi
rm -f /etc/sudoers.d/proxmox-control-center
rm -f /usr/local/sbin/controlcenter-install /usr/local/sbin/controlcenter-compose /usr/local/sbin/controlcenter-compose-file
rm -f /usr/local/libexec/proxmox-control-center/controlcenter-rsa-jwk
rmdir /usr/local/libexec/proxmox-control-center 2>/dev/null || true
rm -f /etc/proxmox-control-center/managed-host.env
rmdir /etc/proxmox-control-center 2>/dev/null || true
rmdir {quoted_root} 2>/dev/null || true
"""


def apply_preparation(access, public_key, storage_root, *, adopt_existing_runtime=False):
    return run_with_password(
        access.get("address"),
        access.get("user"),
        access.get("password"),
        "sh -s",
        expected_fingerprint=access.get("host_key_fingerprint"),
        port=access.get("port") or 22,
        timeout=900,
        input_text=preparation_script(public_key, storage_root, adopt_existing_runtime=adopt_existing_runtime),
    )


def apply_preparation_with_private_key(
    access,
    bootstrap_private_key,
    known_hosts,
    public_key,
    storage_root,
    *,
    adopt_existing_runtime=False,
):
    return _run_private_script(
        access,
        "pcc-bootstrap",
        bootstrap_private_key,
        known_hosts,
        preparation_script(public_key, storage_root, adopt_existing_runtime=adopt_existing_runtime),
        timeout=900,
    )


def cleanup_bootstrap_with_private_key(access, managed_private_key, known_hosts):
    return run_with_private_key(
        access.get("address"),
        "controlcenter",
        managed_private_key,
        known_hosts,
        "sudo -n /usr/local/sbin/controlcenter-install cleanup-bootstrap",
        port=access.get("port") or 22,
        timeout=60,
    )


def _run_private_script(access, user, private_key, known_hosts, script, *, timeout):
    return run_with_private_key(
        access.get("address"),
        user,
        private_key,
        known_hosts,
        "sudo -n /bin/sh -s",
        port=access.get("port") or 22,
        timeout=timeout,
        input_text=script,
    )


def rollback_preparation(access, public_key, storage_root):
    return run_with_password(
        access.get("address"),
        access.get("user"),
        access.get("password"),
        "sh -s",
        expected_fingerprint=access.get("host_key_fingerprint"),
        port=access.get("port") or 22,
        timeout=120,
        input_text=rollback_script(public_key, storage_root),
    )


def rollback_preparation_with_private_key(
    access,
    private_key,
    known_hosts,
    public_key,
    storage_root,
):
    return _run_private_script(
        access,
        "controlcenter",
        private_key,
        known_hosts,
        rollback_script(public_key, storage_root),
        timeout=120,
    )


def rollback_preparation_with_bootstrap_key(
    access,
    bootstrap_private_key,
    known_hosts,
    public_key,
    storage_root,
):
    return _run_private_script(
        access,
        "pcc-bootstrap",
        bootstrap_private_key,
        known_hosts,
        rollback_script(public_key, storage_root),
        timeout=120,
    )
