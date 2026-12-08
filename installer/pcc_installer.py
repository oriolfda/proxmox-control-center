#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ipaddress
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path


INSTALL_MESSAGES = {
    "Aquest instal·lador només suporta Linux.": {
        "en": "This installer only supports Linux.",
        "es": "Este instalador solo admite Linux.",
        "gl": "Este instalador só admite Linux.",
        "eu": "Instalatzaileak Linux soilik onartzen du."
    },
    "Docker no està disponible o no és usable.": {
        "en": "Docker is unavailable or unusable.",
        "es": "Docker no está disponible o no funciona.",
        "gl": "Docker non está dispoñible ou non funciona.",
        "eu": "Docker ez dago erabilgarri."
    },
    "Docker Compose v2 no està disponible.": {
        "en": "Docker Compose v2 is unavailable.",
        "es": "Docker Compose v2 no está disponible.",
        "gl": "Docker Compose v2 non está dispoñible.",
        "eu": "Docker Compose v2 ez dago erabilgarri."
    },
    "No hi ha prou espai lliure: calen com a mínim 2 GiB.": {
        "en": "At least 2 GiB of free space is required.",
        "es": "Se necesitan al menos 2 GiB libres.",
        "gl": "Precísanse polo menos 2 GiB libres.",
        "eu": "Gutxienez 2 GiB libre behar dira."
    },
    "Instal·lació existent detectada; es conserven dades.": {
        "en": "Existing installation detected; data retained.",
        "es": "Instalación existente detectada; se conservan los datos.",
        "gl": "Instalación existente detectada; consérvanse os datos.",
        "eu": "Instalazioa aurkitu da; datuak gordeko dira."
    },
    "PCC no ha respost correctament a /api/health.": {
        "en": "PCC did not respond successfully at /api/health.",
        "es": "PCC no respondió correctamente en /api/health.",
        "gl": "PCC non respondeu correctamente en /api/health.",
        "eu": "PCCk ez du behar bezala erantzun /api/health helbidean."
    },
    "Proxmox Control Center està en marxa.": {
        "en": "Proxmox Control Center is running.",
        "es": "Proxmox Control Center está en marcha.",
        "gl": "Proxmox Control Center está en marcha.",
        "eu": "Proxmox Control Center martxan dago."
    },
    "Següent pas: obre el navegador i completa l'onboarding de Proxmox.": {
        "en": "Next: open the browser and complete Proxmox onboarding.",
        "es": "Siguiente: abre el navegador y completa la configuración de Proxmox.",
        "gl": "A continuación abre o navegador e completa a configuración de Proxmox.",
        "eu": "Ireki nabigatzailea eta osatu Proxmox konfigurazioa."
    },
    "No s'ha trobat cap port lliure.": {
        "en": "No free port found.",
        "es": "No se encontró ningún puerto libre.",
        "gl": "Non se atopou ningún porto libre.",
        "eu": "Ez da ataka librerik aurkitu."
    }
}

def translate(message):
    return INSTALL_MESSAGES.get(message, {}).get(os.environ.get("PCC_INSTALL_LANG", "ca"), message)


DEFAULT_PORT = 8080
DEFAULT_INSTANCE_NAME = "proxmox-control-center"
MIN_FREE_BYTES = 2 * 1024 * 1024 * 1024
SUPPORTED_ARCHITECTURES = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "aarch64": "arm64",
    "arm64": "arm64",
}

PERSISTENT_DIRECTORIES = (
    "data",
    "data/site",
    "data/secrets",
    "data/app-secrets",
    "data/app-config",
    "data/app-lifecycle",
    "data/app-icons",
    "data/install-sessions",
    "data/update-sessions",
    "data/renderer-run",
)


@dataclass
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass
class PreflightReport:
    ok: bool
    port: int
    instance_name: str
    architecture: str
    existing_install: bool = False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class InstallerError(RuntimeError):
    pass


class ProductInstaller:
    def __init__(
        self,
        root: Path,
        *,
        port: int | None = None,
        instance_name: str | None = None,
        non_interactive: bool = False,
        runner=subprocess.run,
        port_checker=None,
        input_func=input,
        output_func=print,
        health_checker=None,
        sleep_func=time.sleep,
    ):
        self.root = Path(root).resolve()
        self.requested_port = port
        self.requested_instance_name = instance_name
        self.non_interactive = non_interactive
        self.runner = runner
        self.port_checker = port_checker or port_available
        self.input = input_func
        self.output = output_func
        self.health_checker = health_checker or http_health_ok
        self.sleep = sleep_func
        self.created_paths: list[Path] = []

    @property
    def env_path(self) -> Path:
        return self.root / ".env"

    @property
    def data_path(self) -> Path:
        return self.root / "data"

    def command(self, args: list[str], *, timeout: int = 120) -> CommandResult:
        try:
            result = self.runner(
                args,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except FileNotFoundError as exc:
            return CommandResult(returncode=127, stderr=str(exc))
        except subprocess.TimeoutExpired as exc:
            return CommandResult(returncode=124, stderr=str(exc))
        return CommandResult(
            returncode=result.returncode,
            stdout=result.stdout or "",
            stderr=result.stderr or "",
        )

    def preflight(self) -> PreflightReport:
        errors: list[str] = []
        warnings: list[str] = []

        if platform.system() != "Linux":
            errors.append(translate("Aquest instal·lador només suporta Linux."))

        raw_arch = platform.machine().lower()
        architecture = SUPPORTED_ARCHITECTURES.get(raw_arch, "")
        if not architecture:
            errors.append(
                f"Arquitectura no suportada: {raw_arch or 'desconeguda'}."
            )

        if not os.access(self.root, os.W_OK):
            errors.append(f"No hi ha permisos d'escriptura a {self.root}.")
        elif not can_write_directory(self.root):
            errors.append(f"No es pot escriure a {self.root}.")

        docker = self.command(["docker", "info"], timeout=20)
        if docker.returncode != 0:
            errors.append(translate("Docker no està disponible o no és usable."))

        compose = self.command(["docker", "compose", "version"], timeout=20)
        if compose.returncode != 0:
            errors.append(translate("Docker Compose v2 no està disponible."))

        free = shutil.disk_usage(self.root).free
        if free < MIN_FREE_BYTES:
            errors.append(
                translate("No hi ha prou espai lliure: calen com a mínim 2 GiB.")
            )

        existing = self.install_exists()
        port = self.choose_port()
        instance_name = self.choose_instance_name()
        if not existing and self.compose_project_in_use(instance_name):
            errors.append(
                "Ja existeix una instància Docker Compose de PCC amb "
                f"COMPOSE_PROJECT_NAME={instance_name}. Tria un altre "
                "--instance-name o un altre directori d'instal·lació."
            )

        return PreflightReport(
            ok=not errors,
            port=port,
            instance_name=instance_name,
            architecture=architecture or raw_arch,
            existing_install=existing,
            errors=errors,
            warnings=warnings,
        )

    def choose_port(self) -> int:
        if self.requested_port is not None:
            validate_port(self.requested_port)
            if not self.port_checker(self.requested_port):
                raise InstallerError(
                    f"El port {self.requested_port} no està disponible."
                )
            return self.requested_port

        existing_port = read_env_port(self.env_path)
        if existing_port:
            return existing_port

        if self.port_checker(DEFAULT_PORT):
            return DEFAULT_PORT

        candidate = next_free_port(DEFAULT_PORT + 1, self.port_checker)
        if self.non_interactive:
            return candidate

        response = self.input(
            f"El port {DEFAULT_PORT} està ocupat. Port a usar [{candidate}]: "
        ).strip()
        chosen = int(response) if response else candidate
        validate_port(chosen)
        if not self.port_checker(chosen):
            raise InstallerError(f"El port {chosen} no està disponible.")
        return chosen

    def choose_instance_name(self) -> str:
        existing_name = read_env_value(self.env_path, "COMPOSE_PROJECT_NAME")
        if existing_name:
            validate_instance_name(existing_name)
            return existing_name

        name = self.requested_instance_name or DEFAULT_INSTANCE_NAME
        validate_instance_name(name)
        return name

    def compose_project_in_use(self, instance_name: str) -> bool:
        result = self.command(
            [
                "docker",
                "ps",
                "-a",
                "--filter",
                f"label=com.docker.compose.project={instance_name}",
                "--format",
                "{{.ID}}",
            ],
            timeout=20,
        )
        if result.returncode != 0:
            return False
        return bool(result.stdout.strip())

    def install_exists(self) -> bool:
        return self.env_path.exists() or self.data_path.exists()

    def write_local_env(self, port: int, instance_name: str) -> None:
        if self.env_path.exists():
            return

        origin = os.environ.get("PCC_PROXMOX_ORIGIN_URL", "")
        match = re.fullmatch(r"https://([0-9.]+):8006", origin)
        if os.environ.get("PCC_BOOTSTRAP") != "1" or not match:
            origin = ""
        else:
            try:
                address = ipaddress.IPv4Address(match.group(1))
                if address.is_loopback or address.is_link_local or address.is_unspecified or address.is_multicast:
                    origin = ""
            except ValueError:
                origin = ""

        self.env_path.write_text(
            "\n".join((
                "# Generated by ./install.sh",
                f"PCC_PORT={port}",
                f"COMPOSE_PROJECT_NAME={instance_name}",
                *((f"PCC_PROXMOX_ORIGIN_URL={origin}",) if origin else ()),
                "",
            )),
            encoding="utf-8",
        )
        self.created_paths.append(self.env_path)

    def ensure_persistent_directories(self) -> None:
        for relative in PERSISTENT_DIRECTORIES:
            path = self.root / relative
            existed = path.exists()
            mode = 0o1777 if relative == "data/renderer-run" else 0o700
            path.mkdir(mode=mode, parents=True, exist_ok=True)
            if relative == "data/renderer-run":
                path.chmod(mode)
            if not existed:
                self.created_paths.append(path)

    def deploy(self) -> None:
        for command, timeout in (
            (["docker", "compose", "build"], 900),
            (["docker", "compose", "up", "-d"], 240),
        ):
            result = self.command(command, timeout=timeout)
            if result.returncode != 0:
                raise InstallerError(
                    f"Ha fallat {' '.join(command)}:\n"
                    f"{result.stderr or result.stdout}"
                )

    def wait_for_health(self, port: int, *, attempts: int = 30) -> None:
        url = f"http://127.0.0.1:{port}/api/health"
        for _ in range(attempts):
            if self.health_checker(url):
                return
            self.sleep(2)
        raise InstallerError(translate("PCC no ha respost correctament a /api/health."))

    def rollback(self, existing_install: bool) -> None:
        if existing_install:
            return

        self.command(["docker", "compose", "down"], timeout=120)
        for path in reversed(self.created_paths):
            if not path.exists():
                continue
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()

    def install(self) -> PreflightReport:
        report = self.preflight()
        if not report.ok:
            raise InstallerError("\n".join(report.errors))

        self.output("Preflight OK")
        if report.existing_install:
            self.output(translate("Instal·lació existent detectada; es conserven dades."))

        try:
            self.ensure_persistent_directories()
            self.write_local_env(report.port, report.instance_name)
            self.deploy()
            self.wait_for_health(report.port)
        except Exception:
            self.rollback(report.existing_install)
            raise

        return report


def validate_port(port: int) -> None:
    if port < 1 or port > 65535:
        raise InstallerError(f"Port invàlid: {port}.")


def validate_instance_name(name: str) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", name or ""):
        raise InstallerError(
            "Nom d'instància invàlid. Usa minúscules, dígits, guions o "
            "guions baixos, començant per lletra o dígit."
        )


def port_available(port: int) -> bool:
    validate_port(port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", port))
        except OSError:
            return False
    return True


def next_free_port(start: int, checker=port_available) -> int:
    for port in range(start, 65536):
        if checker(port):
            return port
    raise InstallerError(translate("No s'ha trobat cap port lliure."))


def can_write_directory(path: Path) -> bool:
    try:
        probe = path / ".pcc-install-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def read_env_port(path: Path) -> int | None:
    value = read_env_value(path, "PCC_PORT")
    if not value:
        return None
    try:
        port = int(value)
        validate_port(port)
        return port
    except (ValueError, InstallerError):
        return None


def read_env_value(path: Path, key: str) -> str | None:
    if not path.exists():
        return None

    prefix = f"{key}="
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return stripped.split("=", 1)[1].strip()
    return None


def http_health_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def display_host() -> str:
    override = os.environ.get("PCC_INSTALL_HOST")
    if override:
        return override

    try:
        host = socket.gethostbyname(socket.gethostname())
        if host and not host.startswith("127."):
            return host
    except OSError:
        pass
    return "localhost"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Instal·la Proxmox Control Center localment amb Docker.",
    )
    parser.add_argument("--port", type=int, help="Port HTTP públic.")
    parser.add_argument(
        "--instance-name",
        help=(
            "Nom de projecte Docker Compose. Permet diverses instal·lacions "
            "PCC a la mateixa màquina si ports i directoris són diferents."
        ),
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="No preguntis; usa defaults segurs o falla.",
    )
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Executa només comprovacions prèvies.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    installer = ProductInstaller(
        Path.cwd(),
        port=args.port,
        instance_name=args.instance_name,
        non_interactive=args.non_interactive,
    )

    try:
        if args.preflight_only:
            report = installer.preflight()
            if not report.ok:
                for error in report.errors:
                    print(f"ERROR: {error}", file=sys.stderr)
                return 1
            print(
                f"Preflight OK. Port: {report.port}. "
                f"Instance: {report.instance_name}"
            )
            return 0

        report = installer.install()
    except InstallerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print()
    print(translate("Proxmox Control Center està en marxa."))
    if os.environ.get("PCC_BOOTSTRAP") != "1":
        print(f"URL: http://{display_host()}:{report.port}/")
    print(translate("Següent pas: obre el navegador i completa l'onboarding de Proxmox."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
