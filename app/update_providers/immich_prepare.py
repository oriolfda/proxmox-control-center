import shlex
import time

from app.update_providers.immich_preflight import _run_remote


def prepare_database_backup(host):
    stamp = time.strftime(
        "%Y%m%d-%H%M%S",
        time.localtime()
    )

    directory = (
        "/home/controlcenter/update-backups"
    )
    filename = (
        f"immich-pre-update-{stamp}.dump"
    )
    path = f"{directory}/{filename}"

    create_command = (
        f"mkdir -p {shlex.quote(directory)} && "
        f"docker exec immich-database-1 "
        f"pg_dump -U immich -d immich -Fc "
        f"> {shlex.quote(path)}"
    )

    started = time.time()

    _run_remote(
        host,
        create_command,
        timeout=900
    )

    verify_command = (
        f"test -s {shlex.quote(path)} && "
        f"docker exec -i immich-database-1 "
        f"pg_restore --list "
        f"< {shlex.quote(path)} "
        f"> /dev/null && "
        f"stat -c '%s' {shlex.quote(path)}"
    )

    output = _run_remote(
        host,
        verify_command,
        timeout=120
    )

    size = int(output.strip())
    elapsed = round(time.time() - started, 1)

    return {
        "ok": True,
        "provider": "immich",
        "type": "postgresql",
        "file": filename,
        "size": size,
        "elapsed": elapsed,
        "verified": True
    }
