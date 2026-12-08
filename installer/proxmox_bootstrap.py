#!/usr/bin/env python3
"""Initial PCC provisioning on the local Proxmox node."""
import argparse
import json
import ipaddress
import time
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
WORDS.update({
"network": ("1 DHCP / 2 Static IPv4", "1 DHCP / 2 IPv4 fixa", "1 DHCP / 2 IPv4 fija", "1 DHCP / 2 IPv4 fixa", "1 DHCP / 2 IPv4 finkoa"),
"address": ("IPv4/CIDR",)*5,
"gateway": ("IPv4 gateway", "Passarel·la IPv4", "Puerta de enlace IPv4", "Pasarela IPv4", "IPv4 atebidea"),
"download": ("Download Debian template", "Descarregar plantilla Debian", "Descargar plantilla Debian", "Descargar modelo Debian", "Deskargatu Debian txantiloia"),
"prepare": ("Install Docker Engine and Compose v2 in selected CT", "Instal·lar Docker Engine i Compose v2 al CT seleccionat", "Instalar Docker Engine y Compose v2 en el CT seleccionado", "Instalar Docker Engine e Compose v2 no CT seleccionado", "Instalatu Docker Engine eta Compose v2 hautatutako CTan"),
"unchanged": ("No package or LXC changes", "Sense canvis de paquets ni LXC", "Sin cambios de paquetes ni LXC", "Sen cambios de paquetes nin LXC", "Pakete edo LXC aldaketarik ez"),
"no_options": ("No compatible options", "No hi ha opcions compatibles", "No hay opciones compatibles", "Non hai opcións compatibles", "Ez dago aukera bateragarririk"),
"invalid": ("Invalid value", "Valor invàlid", "Valor no válido", "Valor non válido", "Balio baliogabea"),
"retained": ("No CT is automatically destroyed. Inspect the selected CT before retrying.", "No es destrueix cap CT automàticament. Revisa el CT abans de repetir.", "No se destruye ningún CT automáticamente. Revisa el CT antes de repetir.", "Non se destrúe ningún CT automaticamente. Revisa o CT antes de repetir.", "Ez da CTrik automatikoki ezabatzen. Berrikusi CTa berriro saiatu aurretik."),
"no_ip": ("No usable IPv4 found.", "No s'ha trobat una IPv4 utilitzable.", "No se ha encontrado una IPv4 utilizable.", "Non se atopou unha IPv4 utilizable.", "Ez da IPv4 erabilgarririk aurkitu."),
})
WORDS.update({
"resume": ("Resume installer-owned incomplete installation", "Reprendre instal·lació incompleta pròpia de l'instal·lador", "Reanudar instalación incompleta propia del instalador", "Continuar instalación incompleta propia do instalador", "Berrekin instalatzailearen instalazio osatugabeari"),
"foreign": ("Existing directory is not an incomplete PCC installation owned by this installer", "El directori existent no és una instal·lació incompleta pròpia de PCC", "El directorio existente no es una instalación incompleta propia de PCC", "O directorio existente non é unha instalación incompleta propia de PCC", "Direktorioa ez da PCC instalatzailearen instalazio osatugabea"),
"root": ("Run as root on Proxmox VE", "Executa com a root a Proxmox VE", "Ejecuta como root en Proxmox VE", "Executa como root en Proxmox VE", "Exekutatu root gisa Proxmox VEn"),
"debian": ("Docker preparation requires Debian 12 or 13", "La preparació de Docker requereix Debian 12 o 13", "La preparación de Docker requiere Debian 12 o 13", "A preparación de Docker require Debian 12 ou 13", "Docker prestatzeko Debian 12 edo 13 behar da"),
"docker_bad": ("Existing Docker is unhealthy or incomplete; repair it first", "Docker existent incomplet o amb errors; repara'l primer", "Docker existente incompleto o con errores; repáralo primero", "Docker existente incompleto ou con erros; repárao primeiro", "Docker osatugabea edo akastuna; konpondu lehenik"),
"features": ("Administrator must enable required nesting/keyctl features", "L'administrador ha d'activar nesting/keyctl", "El administrador debe activar nesting/keyctl", "O administrador debe activar nesting/keyctl", "Administratzaileak nesting/keyctl aktibatu behar ditu"),
"occupied": ("CT ID already in use", "CT ID ja ocupat", "CT ID ya ocupado", "CT ID xa ocupado", "CT ID erabilita dago"),
"complete": ("PCC already installed; use its own update mechanism", "PCC ja instal·lat; utilitza el seu mecanisme d'actualització", "PCC ya instalado; usa su mecanismo de actualización", "PCC xa instalado; usa o seu mecanismo de actualización", "PCC instalatuta dago; erabili bere eguneratze-mekanismoa"),
})
WORDS.update({
"storage_insufficient": ("Insufficient physical free storage", "Espai físic lliure insuficient", "Espacio físico libre insuficiente", "Espazo físico libre insuficiente", "Ez dago behar adina espazio fisiko libre"),
"thin_warning": ("Thin pool: virtual allocations may exceed physical capacity. Check actual pool usage before continuing.", "Thin pool: les assignacions virtuals poden superar la capacitat física. Comprova l’ús real abans de continuar.", "Thin pool: las asignaciones virtuales pueden superar la capacidad física. Comprueba el uso real antes de continuar.", "Thin pool: as asignacións virtuais poden superar a capacidade física. Comproba o uso real antes de continuar.", "Thin pool: esleipen birtualek edukiera fisikoa gaindi dezakete. Egiaztatu benetako erabilera jarraitu aurretik."),
})
WORDS["thin_unknown"] = ("Virtual allocation unavailable; verify the thin pool manually.", "Assignació virtual no disponible; comprova el thin pool manualment.", "Asignación virtual no disponible; comprueba el thin pool manualmente.", "Asignación virtual non dispoñible; comproba o thin pool manualmente.", "Esleipen birtuala ez dago erabilgarri; egiaztatu thin pool eskuz.")
WORDS["docker_repo_exists"] = ("Existing Docker repository file; inspect it before retrying", "Fitxer del repositori Docker existent; revisa’l abans de repetir", "Archivo del repositorio Docker existente; revísalo antes de repetir", "Ficheiro do repositorio Docker existente; revísao antes de repetir", "Docker biltegiaren fitxategia badago; berrikusi berriro saiatu aurretik")
lang = "en"

def tr(key):
    return WORDS[key][LANGS.index(lang)]

def run(*args, capture=True):
    return subprocess.run(list(map(str, args)), check=True, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          env={**os.environ, "LC_ALL": "C", "LANG": "C", "LANGUAGE": "C"}).stdout

def api(path):
    return json.loads(run("pvesh", "get", path, "--output-format", "json"))

def ask(key, default=None):
    value = input(tr(key) + (f" [{default}]" if default is not None else "") + ": ").strip()
    return value or default

def choose(key, items):
    if not items:
        raise RuntimeError(f"{tr('no_options')}: {tr(key)}")
    for i, item in enumerate(items, 1):
        print(f"{i}. {item}")
    n = int(ask(key, "1"))
    if not 1 <= n <= len(items):
        raise ValueError(tr("invalid"))
    return items[n-1]

def integer(key, default, low, high):
    n = int(ask(key, str(default)))
    if not low <= n <= high:
        raise ValueError(f"{tr('invalid')}: {tr(key)} = {n}")
    return n

def ct(id, *args, capture=True):
    return run("pct", "exec", id, "--", "env", "LC_ALL=C", "LANG=C", "LANGUAGE=C", *args, capture=capture)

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

def network_config(bridge):
    mode = ask("network", "1")
    if mode == "1":
        return f"name=eth0,bridge={bridge},ip=dhcp"
    if mode != "2":
        raise ValueError(tr("invalid"))
    addr = ipaddress.IPv4Interface(ask("address"))
    gw = ipaddress.IPv4Address(ask("gateway"))
    if gw not in addr.network or gw == addr.ip:
        raise ValueError(tr("invalid"))
    return f"name=eth0,bridge={bridge},ip={addr},gw={gw}"

def debian_template(name):
    return bool(re.search(r"(?:^|[:/])debian-(?:12|13)-standard_", name))

def docker_ready(id):
    if docker_absent(id):
        return False
    try:
        ct(id, "sh", "-c", "command -v docker >/dev/null && docker info")
        ct(id, "docker", "compose", "version")
        return True
    except subprocess.CalledProcessError:
        return False

def docker_absent(id):
    return ct(id, "sh", "-c",
              "command -v docker || command -v dockerd || true").strip() == ""

def verify_debian(id):
    release = ct(id, "cat", "/etc/os-release")
    values = dict(line.split("=", 1) for line in release.splitlines() if "=" in line)
    if values.get("ID", "").strip('"') != "debian" or values.get("VERSION_ID", "").strip('"') not in ("12", "13"):
        raise RuntimeError(tr("debian"))
    suite = values["VERSION_CODENAME"].strip('"')
    if suite not in ("bookworm", "trixie"):
        raise RuntimeError(tr("debian"))
    return suite

def check_docker_repo(id):
    for path in ("/etc/apt/sources.list.d/pcc-docker.list", "/etc/apt/keyrings/pcc-docker.asc"):
        for flag in ("-e", "-L"):
            try:
                ct(id, "test", "!", flag, path)
            except subprocess.CalledProcessError as exc:
                if exc.returncode != 1:
                    raise
                raise RuntimeError(f"{tr('docker_repo_exists')}: {path}") from None

def prepare_docker(id):
    suite = verify_debian(id)
    if not docker_absent(id):
        raise RuntimeError(tr("docker_bad"))
    check_docker_repo(id)
    arch = ct(id, "dpkg", "--print-architecture").strip()
    if arch not in ("amd64", "arm64"):
        raise RuntimeError("Unsupported architecture")
    ct(id, "apt-get", "update", capture=False)
    ct(id, "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
       "ca-certificates", "curl", "python3", capture=False)
    ct(id, "install", "-m", "0755", "-d", "/etc/apt/keyrings")
    ct(id, "curl", "-fsSL", "https://download.docker.com/linux/debian/gpg",
       "-o", "/etc/apt/keyrings/pcc-docker.asc")
    ct(id, "chmod", "a+r", "/etc/apt/keyrings/pcc-docker.asc")
    source = f"deb [arch={arch} signed-by=/etc/apt/keyrings/pcc-docker.asc] https://download.docker.com/linux/debian {suite} stable"
    ct(id, "sh", "-c", 'printf "%s\\n" "$1" > /etc/apt/sources.list.d/pcc-docker.list', "sh", source)
    ct(id, "apt-get", "update", capture=False)
    ct(id, "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y",
       "docker-ce", "docker-ce-cli", "containerd.io", "docker-buildx-plugin",
       "docker-compose-plugin", capture=False)
    ct(id, "systemctl", "enable", "--now", "docker", capture=False)
    if not docker_ready(id):
        raise RuntimeError(tr("docker_bad"))

def wait_network(id):
    for _ in range(30):
        ips = ct(id, "hostname", "-I").split()
        if any(usable_ipv4(ip) for ip in ips):
            return
        time.sleep(2)
    raise RuntimeError(tr("no_ip"))

def usable_ipv4(ip):
    try:
        addr = ipaddress.IPv4Address(ip)
        return not (addr.is_loopback or addr.is_link_local or addr.is_unspecified)
    except ValueError:
        return False

def read_resume(id):
    # Never adopt an arbitrary directory, even if it contains PCC source.
    try:
        ct(id, "test", "!", "-e", DEST)
        ct(id, "test", "!", "-L", DEST)
        return None
    except subprocess.CalledProcessError:
        pass
    try:
        ct(id, "test", "!", "-L", DEST)
        ct(id, "test", "!", "-L", DEST + "/.pcc-bootstrap.json")
        state = json.loads(ct(id, "cat", DEST + "/.pcc-bootstrap.json"))
        if state.get("owner") != "pcc-bootstrap-v1" or not re.fullmatch(r"[a-f0-9]{40}", state.get("sha", "")):
            raise ValueError()
        if state.get("phase") not in ("source", "deploy", "complete"):
            raise ValueError()
        port = state.get("port")
        if type(port) is not int or not 0 <= port <= 65535:
            raise ValueError()
    except (ValueError, TypeError, AttributeError, subprocess.CalledProcessError):
        raise RuntimeError(tr("foreign")) from None
    if state["phase"] == "complete":
        raise RuntimeError(tr("complete"))
    return state

def write_state(id, state):
    ct(id, "sh", "-c",
       'set -e; f=$(mktemp "$1/.pcc-state.XXXXXX"); printf "%s\\n" "$2" > "$f"; mv -T "$f" "$1/.pcc-bootstrap.json"',
       "sh", DEST, json.dumps(state))

def confirm_plan():
    while True:
        answer = input(tr("confirm") + ": ").strip().casefold()
        if answer in {"y", "yes", "s", "si", "sí", "sim", "bai", "b"}:
            return True
        if answer in {"", "n", "no", "non", "ez"}:
            return False
        print(tr("invalid"))

def ct_addresses(id):
    config = run("pct", "config", id)
    names = set(re.findall(r"^net\d+:.*?\bname=([^,\s]+)", config, re.M))
    links = json.loads(ct(id, "ip", "-j", "-4", "addr", "show"))
    return list(dict.fromkeys(a["local"] for link in links
        if link.get("ifname") in names
        for a in link.get("addr_info", [])
        if a.get("local") and usable_ipv4(a["local"])))

def proxmox_origin_url(id):
    """Suggest only a unique host source address on a directly routed CT network."""
    try:
        addresses = ct_addresses(id)
        sources = set()
        for address in addresses:
            routes = json.loads(run("ip", "-j", "-4", "route", "get", address))
            if len(routes) != 1:
                return ""
            route = routes[0]
            source = route.get("prefsrc", "")
            if route.get("gateway") or not usable_ipv4(source) or source == address:
                return ""
            sources.add(source)
        if len(sources) == 1:
            return f"https://{sources.pop()}:8006"
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError):
        pass
    return ""


def check_storage(row, disk, node=None):
    gib = 1024 ** 3
    available = int(row["avail"])
    total = int(row["total"])
    print(f"{row['storage']}: {available/gib:.2f} GiB / {total/gib:.2f} GiB")
    if available < disk * gib:
        raise RuntimeError(tr("storage_insufficient"))
    if row.get("type") == "lvmthin":
        print(tr("thin_warning"))
        if node is not None:
            # Include all thin LVs, including snapshots and unregistered volumes.
            try:
                config = api(f"/storage/{row['storage']}")
                vg, pool = config["vgname"], config["thinpool"]
                report = json.loads(run("lvs", "--reportformat", "json",
                    "--units", "b", "--nosuffix", "-o",
                    "vg_name,lv_name,pool_lv,lv_size", vg))
                volumes = [lv for group in report["report"] for lv in group["lv"]
                           if lv["vg_name"].strip() == vg]
                capacity = int(next(lv["lv_size"] for lv in volumes
                                    if lv["lv_name"].strip() == pool))
                allocated = sum(int(lv["lv_size"]) for lv in volumes
                                if lv["pool_lv"].strip() == pool)
                if capacity <= 0:
                    raise ValueError("Invalid thin pool capacity")
                projected = allocated + disk * gib
                print(f"{vg}/{pool}: {allocated/gib:.2f} + {disk} = "
                      f"{projected/gib:.2f} GiB / {capacity/gib:.2f} GiB "
                      f"({projected/capacity:.1%})")
            except (subprocess.CalledProcessError, ValueError, KeyError,
                    TypeError, StopIteration, OSError):
                print(tr("thin_unknown"))

def main():
    global lang
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", choices=("main", "qa"), default="main")
    args = parser.parse_args()
    if os.geteuid() != 0 or not Path("/usr/sbin/pct").exists():
        raise RuntimeError(tr("root"))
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
    download = None
    prepare = False
    resume = None
    if new:
        id = integer("id", api("/cluster/nextid"), 100, 999999999)
        if any(int(r.get("vmid") or 0) == id for r in api("/cluster/resources")):
            raise RuntimeError(tr("occupied"))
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
                              if debian_template(x.get("volid", "")) and x.get("content") == "vztmpl"]
        if templates:
            template = choose("template", sorted(templates))
        else:
            template_storage = choose("storage", [r["storage"] for r in storages
                if r.get("active") and "vztmpl" in r.get("content", "").split(",")])
            available = [line.split()[-1] for line in run("pveam", "available", "--section", "system").splitlines()
                         if line.split() and debian_template(line.split()[-1])]
            filename = choose("download", available)
            template = f"{template_storage}:vztmpl/{filename}"
            download = ("pveam", "download", template_storage, filename)
        bridge = choose("bridge", [r["iface"] for r in api(f"/nodes/{node}/network")
                                  if r.get("type") == "bridge" and r.get("active")])
        network = network_config(bridge)
        disk = integer("disk", 16, 8, 1024)
        check_storage(next(r for r in storages if r["storage"] == storage), disk, node)
        ram = integer("ram", 2048, 1024, 65536)
        cpu = integer("cpu", 2, 1, 64)
        plan = ["pct", "create", str(id), template, "--hostname", name,
                "--rootfs", f"{storage}:{disk}", "--memory", str(ram),
                "--cores", str(cpu), "--unprivileged", "1",
                "--features", "nesting=1,keyctl=1", "--onboot", "1",
                "--net0", network]
        prepare = True
    else:
        running = [r for r in containers if r.get("status") == "running"]
        labels = [f"{r['vmid']} | {r.get('name', '')}" for r in running]
        id = int(choose("select", labels).split(" | ")[0])
        resume = read_resume(id)
        config = run("pct", "config", id)
        if not docker_ready(id):
            if not docker_absent(id):
                raise RuntimeError(tr("docker_bad"))
            verify_debian(id)
            check_docker_repo(id)
            features = next((line for line in config.splitlines() if line.startswith("features:")), "")
            if "nesting=1" not in features or ("unprivileged: 1" in config and "keyctl=1" not in features):
                raise RuntimeError(tr("features"))
            prepare = True
        else:
            ct(id, "python3", "--version")
        ct(id, "tar", "--version")
    if resume:
        port, sha = resume["port"], resume["sha"]
        print(tr("resume"))
    else:
        port = integer("port", 0, 0, 65535)
        sha = resolve_commit(args.ref)
    print(f"CT {id} | PCC {sha} | {DEST} | port={port or 'auto'}")
    if new:
        print(" ".join(plan))
        if download:
            print(" ".join(download))
    print(tr("prepare") if prepare else tr("unchanged"))
    if not confirm_plan():
        print(tr("cancel"))
        return
    with tempfile.TemporaryDirectory() as temp:
        archive = Path(temp) / "pcc.tar.gz"
        run("curl", "-fSL", "--retry", "2", f"{REPO}/archive/{sha}.tar.gz", "-o", archive, capture=False)
        if new:
            if download:
                run(*download, capture=False)
            run(*plan, capture=False)
            run("pct", "start", id, capture=False)
        if prepare:
            wait_network(id)
            prepare_docker(id)
        state = resume or {"owner": "pcc-bootstrap-v1", "sha": sha, "port": port, "phase": "source"}
        if not resume:
            ct(id, "mkdir", "-m", "700", DEST)
            write_state(id, state)
        if state["phase"] == "source":
            # Never extract over runtime data or an existing deployment.
            for path in (".env", "data"):
                ct(id, "test", "!", "-e", DEST + "/" + path)
                ct(id, "test", "!", "-L", DEST + "/" + path)
            remote = f"{DEST}/source.tar.gz"
            ct(id, "test", "!", "-L", remote)
            run("pct", "push", id, archive, remote)
            ct(id, "tar", "-xzf", remote, "--strip-components=1", "-C", DEST)
            ct(id, "rm", remote)
            state["phase"] = "deploy"
            write_state(id, state)
        command = ["python3", "installer/pcc_installer.py", "--non-interactive"]
        # The persisted .env is authoritative when resuming a partial deploy.
        if port and not resume:
            command += ["--port", str(port)]
        elif port and state["phase"] == "deploy":
            try:
                ct(id, "test", "-f", DEST + "/.env")
            except subprocess.CalledProcessError:
                command += ["--port", str(port)]
        ct(id, "sh", "-c", 'cd "$1"; export PCC_SOURCE_COMMIT="$2"; export PCC_INSTALL_LANG="$3"; export PCC_BOOTSTRAP=1; export PCC_PROXMOX_ORIGIN_URL="$4"; shift 4; exec "$@"',
           "sh", DEST, sha, lang, proxmox_origin_url(id), *command, capture=False)
        env = ct(id, "cat", f"{DEST}/.env")
        actual_port = next(line.split("=", 1)[1] for line in env.splitlines() if line.startswith("PCC_PORT="))
        if not any(line.startswith("PCC_SOURCE_COMMIT=") for line in env.splitlines()):
            ct(id, "sh", "-c", 'printf "%s\\n" "PCC_SOURCE_COMMIT=$1" >> "$2/.env"', "sh", sha, DEST)
        state["phase"] = "complete"
        write_state(id, state)
        ips = ct_addresses(id)
        print(tr("done") if ips else tr("no_ip"))
        for ip in ips:
            print(f"http://{ip}:{actual_port}/")
        print(f"CT {id}; PCC port {actual_port}")

if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print(tr("retained"), file=sys.stderr)
        sys.exit(1)
