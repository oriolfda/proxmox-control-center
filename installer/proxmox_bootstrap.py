#!/usr/bin/env python3
"""Initial PCC provisioning on the local Proxmox node."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "https://github.com/oriolfda/proxmox-control-center"
DEST = "/opt/proxmox-control-center"
LANGS = ("en", "ca", "es", "gl", "eu")
# Each prompt has a translation in the five supported languages.
WORDS = {
"mode": ("1 New CT / 2 Existing CT", "1 CT nou / 2 CT existent", "1 CT nuevo / 2 CT existente", "1 CT novo / 2 CT existente", "1 CT berria / 2 Lehendik dagoen CTa"),
"select": ("Select", "Selecciona", "Selecciona", "Selecciona", "Hautatu"),
"id": ("CT ID",)*5,
"name": ("Hostname",)*5,
"disk": ("Disk (GiB)", "Disc (GiB)", "Disco (GiB)", "Disco (GiB)", "Diskoa (GiB)"),
"ram": ("RAM (MiB)",)*5,
"cpu": ("CPU cores", "Nuclis CPU", "Núcleos CPU", "Núcleos CPU", "CPU nukleoak"),
"storage": ("Storage", "Emmagatzematge", "Almacenamiento", "Almacenamento", "Biltegiratzea"),
"template": ("Debian template", "Plantilla Debian", "Plantilla Debian", "Modelo Debian", "Debian txantiloia"),
"bridge": ("Network bridge", "Pont de xarxa", "Puente de red", "Ponte de rede", "Sare-zubia"),
"port": ("PCC port (0 = automatic)", "Port PCC (0 = automàtic)", "Puerto PCC (0 = automático)", "Porto PCC (0 = automático)", "PCC ataka (0 = automatikoa)"),
"confirm": ("Apply the displayed plan? [y/N]", "Aplicar el pla mostrat? [y/N]", "¿Aplicar el plan mostrado? [y/N]", "Aplicar o plan mostrado? [y/N]", "Erakutsitako plana aplikatu? [y/N]"),
"done": ("Open PCC to complete onboarding:", "Obre PCC per completar la configuració:", "Abre PCC para completar la configuración:", "Abre PCC para completar a configuración:", "Ireki PCC konfigurazioa osatzeko:"),
"cancel": ("Cancelled", "Cancel·lat", "Cancelado", "Cancelado", "Bertan behera"),
}
lang = "en"

def tr(key):
    return WORDS[key][LANGS.index(lang)]

def run(*args, capture=True):
    return subprocess.run(list(map(str, args)), check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout

def api(path):
    return json.loads(run("pvesh", "get", path, "--output-format", "json"))

def ask(key, default=None):
    value = input(tr(key) + (f" [{default}]" if default is not None else "") + ": ").strip()
    return value or default

def choose(key, items):
    if not items:
        raise RuntimeError(f"No compatible options: {key}")
    for i, item in enumerate(items, 1):
        print(f"{i}. {item}")
    n = int(ask(key, "1"))
    if not 1 <= n <= len(items):
        raise ValueError("Invalid selection")
    return items[n-1]

def integer(key, default, low, high):
    n = int(ask(key, str(default)))
    if not low <= n <= high:
        raise ValueError(f"Invalid {key}: {n}")
    return n

def ct(id, *args, capture=True):
    return run("pct", "exec", id, "--", *args, capture=capture)

def resolve_commit(ref):
    # Resolve once; deploy an immutable archive, never execute a moving checkout.
    request = urllib.request.Request(
        f"https://api.github.com/repos/oriolfda/proxmox-control-center/commits/{ref}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "PCC-installer"})
    with urllib.request.urlopen(request, timeout=30) as response:
        sha = json.load(response)["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise RuntimeError("Invalid source commit")
    return sha

def main():
    global lang
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", choices=("main", "qa"), default="main")
    args = parser.parse_args()
    if os.geteuid() != 0 or not Path("/usr/sbin/pct").exists():
        raise RuntimeError("Run as root on Proxmox VE")
    lang = input("Language [en/ca/es/gl/eu] [en]: ").strip() or "en"
    if lang not in LANGS:
        raise ValueError("Unsupported language")
    node = run("hostname", "-s").strip()
    containers = api(f"/nodes/{node}/lxc")
    mode = ask("mode", "1")
    if mode not in ("1", "2"):
        raise ValueError("Invalid mode")
    new = mode == "1"
    plan = []
    if new:
        id = integer("id", api("/cluster/nextid"), 100, 999999999)
        if any(int(r["vmid"]) == id for r in api("/cluster/resources")):
            raise RuntimeError("CT ID already in use")
        name = ask("name", "pcc")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,62}", name):
            raise ValueError("Invalid hostname")
        storages = api(f"/nodes/{node}/storage")
        roots = [r["storage"] for r in storages if r.get("active") and "rootdir" in r.get("content", "").split(",")]
        storage = choose("storage", roots)
        templates = []
        for r in storages:
            if r.get("active") and "vztmpl" in r.get("content", "").split(","):
                templates += [x["volid"] for x in api(f"/nodes/{node}/storage/{r['storage']}/content")
                              if "debian-" in x.get("volid", "") and x.get("content") == "vztmpl"]
        template = choose("template", sorted(templates))
        bridge = choose("bridge", [r["iface"] for r in api(f"/nodes/{node}/network")
                                  if r.get("type") == "bridge" and r.get("active")])
        disk = integer("disk", 16, 8, 1024)
        ram = integer("ram", 2048, 1024, 65536)
        cpu = integer("cpu", 2, 1, 64)
        plan = ["pct", "create", str(id), template, "--hostname", name,
                "--rootfs", f"{storage}:{disk}", "--memory", str(ram),
                "--cores", str(cpu), "--unprivileged", "1",
                "--features", "nesting=1,keyctl=1", "--onboot", "1",
                "--net0", f"name=eth0,bridge={bridge},ip=dhcp"]
    else:
        running = [r for r in containers if r.get("status") == "running"]
        labels = [f"{r['vmid']} | {r.get('name', '')}" for r in running]
        id = int(choose("select", labels).split(" | ")[0])
        ct(id, "test", "!", "-e", DEST)
        ct(id, "docker", "info")
        ct(id, "docker", "compose", "version")
        ct(id, "python3", "--version")
        ct(id, "tar", "--version")
    port = integer("port", 0, 0, 65535)
    sha = resolve_commit(args.ref)
    print(f"CT {id} | PCC {sha} | {DEST} | port={port or 'auto'}")
    if new:
        print(" ".join(plan))
        print("apt-get install docker.io docker-compose-v2 python3 ca-certificates")
    else:
        print("Existing CT: no package, LXC feature or network changes")
    if input(tr("confirm") + ": ").strip().lower() != "y":
        print(tr("cancel"))
        return
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "pcc.tar.gz"
        run("curl", "-fSL", "--retry", "2", f"{REPO}/archive/{sha}.tar.gz", "-o", archive, capture=False)
        if new:
            run(*plan, capture=False)
            run("pct", "start", id, capture=False)
            ct(id, "apt-get", "update", capture=False)
            ct(id, "apt-get", "install", "-y", "docker.io", "docker-compose-v2",
               "python3", "ca-certificates", capture=False)
            ct(id, "systemctl", "enable", "--now", "docker", capture=False)
        # Exclusive mkdir prevents overwriting any pre-existing installation.
        ct(id, "mkdir", "-m", "700", DEST)
        remote = f"{DEST}/source.tar.gz"
        run("pct", "push", id, archive, remote)
        ct(id, "tar", "-xzf", remote, "--strip-components=1", "-C", DEST)
        ct(id, "rm", remote)
        # Pass source SHA to the existing Compose build, and preserve it in .env.
        command = ["python3", "installer/pcc_installer.py", "--non-interactive"]
        if port:
            command += ["--port", str(port)]
        ct(id, "sh", "-c", 'cd "$1"; export PCC_SOURCE_COMMIT="$2"; shift 2; exec "$@"',
           "sh", DEST, sha, *command, capture=False)
        env = ct(id, "cat", f"{DEST}/.env")
        actual_port = next(line.split("=", 1)[1] for line in env.splitlines() if line.startswith("PCC_PORT="))
        ips = ct(id, "hostname", "-I").split()
        print(tr("done"))
        for ip in ips:
            if re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", ip) and not ip.startswith("127."):
                print(f"http://{ip}:{actual_port}/")
        print(f"CT {id}; PCC port {actual_port}")

if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("No CT is automatically destroyed. Inspect the selected CT before retrying.", file=sys.stderr)
        sys.exit(1)
