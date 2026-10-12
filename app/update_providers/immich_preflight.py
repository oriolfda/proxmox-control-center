import json
import shlex
import subprocess

from app.update_engine.preflight import (
    CheckStatus,
    VerificationType,
    build_preflight,
    check
)


def _run_remote(host, command, timeout=15):
    from app.main import SSH_KEY

    if host.get("local"):
        cmd = ["sh", "-lc", command]
    else:
        cmd = [
            "ssh",
            "-i", SSH_KEY,
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=3",
            "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no",
            f"controlcenter@{host['ip']}",
            command
        ]

    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout
    )

    if r.returncode != 0:
        raise RuntimeError(
            r.stderr.strip()
            or r.stdout.strip()
            or "Remote command failed"
        )

    return r.stdout.strip()


def _inspect_immich(host):
    command = (
        "docker inspect "
        "immich-machine-learning-1 "
        "immich-server-1 "
        "immich-database-1 "
        "immich-redis-1 "
        "--format '{{json .}}'"
    )

    raw = _run_remote(host, command)
    result = {}

    for line in raw.splitlines():
        obj = json.loads(line)
        result[obj["Name"].lstrip("/")] = obj

    return result


def _container_health(obj):
    state = obj.get("State") or {}

    if not state.get("Running"):
        return "stopped"

    health = (state.get("Health") or {}).get("Status")

    if health:
        return health

    return "running"


def _image_version(obj):
    image = (obj.get("Config") or {}).get("Image", "")

    if ":" not in image:
        return None

    return image.rsplit(":", 1)[1]


def _runtime_checks(host):
    checks = []

    try:
        containers = _inspect_immich(host)
    except Exception as exc:
        return [
            check(
                "IMMICH_RUNTIME",
                "Immich runtime",
                CheckStatus.BLOCKED,
                f"No s'ha pogut inspeccionar Immich: {exc}",
                verification=VerificationType.AUTOMATIC,
                verified=False
            )
        ]

    expected = [
        "immich-server-1",
        "immich-machine-learning-1",
        "immich-database-1",
        "immich-redis-1"
    ]

    missing = [
        name for name in expected
        if name not in containers
    ]

    if missing:
        checks.append(check(
            "COMPONENTS",
            "Application components",
            CheckStatus.BLOCKED,
            "Falten components: " + ", ".join(missing),
            verification=VerificationType.AUTOMATIC,
            verified=False
        ))
        return checks

    states = {
        name: _container_health(containers[name])
        for name in expected
    }

    running = sum(
        1 for status in states.values()
        if status in ("running", "healthy")
    )

    unhealthy = [
        name for name, status in states.items()
        if status in ("unhealthy", "stopped")
    ]

    if unhealthy:
        checks.append(check(
            "COMPONENTS",
            "Application components",
            CheckStatus.BLOCKED,
            f"{running}/4 running. Problemes: "
            + ", ".join(unhealthy),
            verification=VerificationType.AUTOMATIC,
            verified=False,
            metadata={"states": states}
        ))
    else:
        checks.append(check(
            "COMPONENTS",
            "Application components",
            CheckStatus.PASS,
            f"{running}/4 components running",
            verification=VerificationType.AUTOMATIC,
            verified=True,
            metadata={"states": states}
        ))

    healthchecks = {
        name: status
        for name, status in states.items()
        if status in ("healthy", "unhealthy", "starting")
    }

    bad_health = [
        name for name, status in healthchecks.items()
        if status != "healthy"
    ]

    if bad_health:
        checks.append(check(
            "HEALTHCHECKS",
            "Docker healthchecks",
            CheckStatus.BLOCKED,
            "Healthcheck no saludable: "
            + ", ".join(bad_health),
            verification=VerificationType.AUTOMATIC,
            verified=False,
            metadata={"healthchecks": healthchecks}
        ))
    else:
        checks.append(check(
            "HEALTHCHECKS",
            "Docker healthchecks",
            CheckStatus.PASS,
            f"{len(healthchecks)}/{len(healthchecks)} "
            "healthchecks healthy",
            verification=VerificationType.AUTOMATIC,
            verified=True,
            metadata={"healthchecks": healthchecks}
        ))

    server_version = _image_version(
        containers["immich-server-1"]
    )
    ml_version = _image_version(
        containers["immich-machine-learning-1"]
    )

    if server_version and server_version == ml_version:
        checks.append(check(
            "VERSION_CONSISTENCY",
            "Immich component versions",
            CheckStatus.PASS,
            f"Server and Machine Learning: {server_version}",
            verification=VerificationType.AUTOMATIC,
            verified=True
        ))
    else:
        checks.append(check(
            "VERSION_CONSISTENCY",
            "Immich component versions",
            CheckStatus.BLOCKED,
            f"Server: {server_version or 'unknown'} · "
            f"Machine Learning: {ml_version or 'unknown'}",
            verification=VerificationType.AUTOMATIC,
            verified=False
        ))

    try:
        out = _run_remote(
            host,
            "docker exec immich-database-1 "
            "pg_isready -q && echo READY"
        )

        if out.strip() == "READY":
            checks.append(check(
                "DATABASE",
                "PostgreSQL",
                CheckStatus.PASS,
                "Database accepting connections",
                verification=VerificationType.AUTOMATIC,
                verified=True
            ))
        else:
            raise RuntimeError("Unexpected database response")

    except Exception as exc:
        checks.append(check(
            "DATABASE",
            "PostgreSQL",
            CheckStatus.BLOCKED,
            f"Database check failed: {exc}",
            verification=VerificationType.AUTOMATIC,
            verified=False
        ))

    try:
        out = _run_remote(
            host,
            "docker exec immich-redis-1 "
            "valkey-cli ping 2>/dev/null || "
            "docker exec immich-redis-1 "
            "redis-cli ping 2>/dev/null"
        )

        if "PONG" in out:
            message = "Cache service responding"
        elif "NOAUTH" in out and "Authentication required" in out:
            message = (
                "Cache service responding · "
                "authentication required"
            )
        else:
            raise RuntimeError(
                "Cache service did not return a valid response"
            )

        checks.append(check(
            "REDIS",
            "Valkey / Redis",
            CheckStatus.PASS,
            message,
            verification=VerificationType.AUTOMATIC,
            verified=True
        ))

    except Exception as exc:
        checks.append(check(
            "REDIS",
            "Valkey / Redis",
            CheckStatus.BLOCKED,
            f"Cache check failed: {exc}",
            verification=VerificationType.AUTOMATIC,
            verified=False
        ))

    try:
        command = (
            "docker exec immich-server-1 sh -c "
            + shlex.quote(
                "test -r /data && "
                "df -Pk /data | tail -1 && "
                "echo __EXTERNAL__ && "
                "test -r /hdd-photos && "
                "df -Pk /hdd-photos | tail -1"
            )
        )

        out = _run_remote(host, command)
        parts = out.split("__EXTERNAL__")

        if len(parts) != 2:
            raise RuntimeError("Unexpected filesystem response")

        def parse_df(text):
            line = text.strip().splitlines()[-1]
            cols = line.split()

            if len(cols) < 6:
                raise RuntimeError("Invalid df output")

            total_kb = int(cols[-5])
            available_kb = int(cols[-3])
            percent = cols[-2]

            return {
                "total_gb": round(total_kb / 1024 / 1024, 1),
                "available_gb": round(
                    available_kb / 1024 / 1024, 1
                ),
                "used_percent": percent
            }

        data_fs = parse_df(parts[0])
        external_fs = parse_df(parts[1])

        checks.append(check(
            "STORAGE_DATA",
            "Immich data storage",
            CheckStatus.PASS,
            f"/data accessible · "
            f"{data_fs['available_gb']} GB available",
            verification=VerificationType.AUTOMATIC,
            verified=True,
            metadata=data_fs
        ))

        checks.append(check(
            "STORAGE_EXTERNAL",
            "External library",
            CheckStatus.PASS,
            f"/hdd-photos accessible · "
            f"{external_fs['available_gb']} GB available",
            verification=VerificationType.AUTOMATIC,
            verified=True,
            metadata=external_fs
        ))

    except Exception as exc:
        checks.append(check(
            "STORAGE",
            "Immich storage",
            CheckStatus.BLOCKED,
            f"Storage check failed: {exc}",
            verification=VerificationType.AUTOMATIC,
            verified=False
        ))

    try:
        command = (
            "docker exec immich-server-1 sh -c "
            + shlex.quote(
                "if [ -f "
                "/data/backups/immich-final-ct113.sql.gz ]; "
                "then "
                "stat -c '%Y %s' "
                "/data/backups/immich-final-ct113.sql.gz; "
                "else echo MISSING; fi"
            )
        )

        out = _run_remote(host, command)

        if out == "MISSING":
            checks.append(check(
                "BACKUP",
                "Database backup",
                CheckStatus.WARNING,
                "No s'ha trobat el backup de migració esperat.",
                verification=VerificationType.AUTOMATIC,
                verified=False
            ))
        else:
            ts, size = out.split()[:2]

            checks.append(check(
                "BACKUP",
                "Existing database backup",
                CheckStatus.WARNING,
                "Existeix un backup anterior, però abans "
                "d'actualitzar en caldrà crear un de nou.",
                verification=VerificationType.AUTOMATIC,
                verified=True,
                metadata={
                    "mtime": int(ts),
                    "size": int(size)
                }
            ))

    except Exception as exc:
        checks.append(check(
            "BACKUP",
            "Database backup",
            CheckStatus.UNKNOWN,
            f"No s'ha pogut verificar el backup: {exc}",
            verification=VerificationType.NONE,
            verified=False
        ))

    checks.append(check(
        "ROLLBACK",
        "Rollback protection",
        CheckStatus.UNKNOWN,
        "Encara no està configurada la creació i verificació "
        "automàtica d'un nou punt de rollback abans de l'upgrade.",
        verification=VerificationType.NONE,
        verified=False
    ))

    return checks


async def run_preflight(assessment, host=None):
    checks = []

    if not assessment.get("update_available"):
        checks.append(check(
            "UPDATE_AVAILABLE",
            "Update available",
            CheckStatus.BLOCKED,
            "No hi ha cap actualització disponible.",
            verification=VerificationType.AUTOMATIC,
            verified=True
        ))
        return build_preflight(checks)

    checks.append(check(
        "VERSION_DETECTED",
        "Installed and target versions",
        CheckStatus.PASS,
        f'{assessment.get("installed")} → '
        f'{assessment.get("latest")}',
        verification=VerificationType.AUTOMATIC,
        verified=True
    ))

    if host:
        checks.extend(_runtime_checks(host))
    else:
        checks.append(check(
            "RUNTIME",
            "Runtime checks",
            CheckStatus.UNKNOWN,
            "No s'ha pogut determinar el host de l'aplicació.",
            verification=VerificationType.NONE
        ))

    direct = assessment.get("direct_upgrade")

    if direct is True:
        checks.append(check(
            "UPGRADE_PATH",
            "Upgrade path",
            CheckStatus.PASS,
            "La ruta directa està verificada.",
            verification=VerificationType.AUTOMATIC,
            verified=True
        ))
    elif direct is False:
        checks.append(check(
            "UPGRADE_PATH",
            "Upgrade path",
            CheckStatus.BLOCKED,
            "La ruta directa no és vàlida. "
            "Cal una versió intermèdia.",
            verification=VerificationType.AUTOMATIC,
            verified=True,
            metadata={
                "next_safe_version":
                    assessment.get("next_safe_version")
            }
        ))
    else:
        official_rules = assessment.get("official_rules", [])

        blocking_rules = [
            rule for rule in official_rules
            if (
                rule.get("blocking") is True
                or rule.get("required_version")
                or rule.get("manual_action")
            )
        ]

        if not blocking_rules:
            checks.append(check(
                "UPGRADE_PATH",
                "Upgrade path",
                CheckStatus.PASS,
                "No mandatory intermediate version or "
                "manual upgrade step detected in official rules.",
                verification=VerificationType.AUTOMATIC,
                verified=True,
                metadata={
                    "direct_upgrade": "not_explicitly_verified",
                    "official_rules_checked": True
                }
            ))
        else:
            checks.append(check(
                "UPGRADE_PATH",
                "Upgrade path",
                CheckStatus.UNKNOWN,
                "Official upgrade requirements require review.",
                verification=VerificationType.NONE,
                verified=False,
                metadata={
                    "rules_detected": len(blocking_rules)
                }
            ))

    for issue in assessment.get("known_issues", []):
        if issue.get("state") != "open":
            continue

        checks.append(check(
            f'ISSUE_{issue.get("number")}',
            f'Known issue #{issue.get("number")}',
            CheckStatus.WARNING,
            issue.get("title"),
            source_url=issue.get("url"),
            verification=VerificationType.MANUAL_CONFIRMATION,
            verified=False,
            metadata={
                "relevance": issue.get("relevance"),
                "score": issue.get("score")
            }
        ))

    for rule in assessment.get("official_rules", []):
        action = rule.get("manual_action")

        if action:
            checks.append(check(
                rule.get("code", "MANUAL_ACTION"),
                rule.get(
                    "title",
                    "Manual action required"
                ),
                CheckStatus.MANUAL,
                action,
                source_url=rule.get("source_url"),
                verification=rule.get(
                    "verification",
                    VerificationType.MANUAL_CONFIRMATION
                ),
                verified=False,
                metadata={
                    "required_version":
                        rule.get("required_version")
                }
            ))

    return build_preflight(checks)
