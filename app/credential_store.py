import json
import os
import re
import tempfile
import time
from dataclasses import dataclass


CREDENTIAL_ROOT = "/app/data/secrets"
CREDENTIAL_ROOT_ENV = "PCC_CREDENTIAL_STORE_DIR"
SECRET_REF_PREFIX = "credential:"
SECRET_REF_RE = re.compile(
    r"^credential:([a-z0-9][a-z0-9_.-]*)/([a-z0-9][a-z0-9_.-]*)$"
)


class CredentialStoreError(RuntimeError):
    pass


class InvalidSecretRefError(CredentialStoreError):
    pass


class MissingCredentialError(CredentialStoreError):
    pass


@dataclass(frozen=True)
class ParsedSecretRef:
    ref: str
    provider: str
    name: str


def make_secret_ref(provider, name):
    provider = str(provider or "").strip().lower()
    name = str(name or "").strip().lower()
    ref = f"{SECRET_REF_PREFIX}{provider}/{name}"
    parse_secret_ref(ref)
    return ref


def parse_secret_ref(ref):
    value = str(ref or "").strip()
    match = SECRET_REF_RE.fullmatch(value)
    if not match:
        raise InvalidSecretRefError("Invalid credential reference.")

    return ParsedSecretRef(
        ref=value,
        provider=match.group(1),
        name=match.group(2),
    )


def credential_root(root=None):
    return root or os.environ.get(
        CREDENTIAL_ROOT_ENV,
        CREDENTIAL_ROOT,
    )


def credential_dir(ref, root=None):
    parsed = parse_secret_ref(ref)
    return os.path.join(
        credential_root(root),
        parsed.provider,
        parsed.name,
    )


def credential_paths(ref, root=None):
    directory = credential_dir(ref, root=root)
    return {
        "directory": directory,
        "metadata": os.path.join(directory, "metadata.json"),
        "secret": os.path.join(directory, "secret.json"),
    }


def _now():
    return int(time.time())


def _ensure_directory(path):
    os.makedirs(path, mode=0o700, exist_ok=True)
    os.chmod(path, 0o700)


def _atomic_json(path, data):
    directory = os.path.dirname(path)
    _ensure_directory(directory)

    fd, tmp = tempfile.mkstemp(
        prefix=".",
        suffix=".tmp",
        dir=directory,
        text=True,
    )

    try:
        os.fchmod(fd, 0o600)

        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(tmp, path)
        os.chmod(path, 0o600)

        dir_fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def _read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise CredentialStoreError("Invalid credential store record.")

    return data


def credential_exists(ref, root=None):
    paths = credential_paths(ref, root=root)
    return (
        os.path.isfile(paths["metadata"])
        and os.path.isfile(paths["secret"])
    )


def load_credential_metadata(ref, root=None):
    paths = credential_paths(ref, root=root)
    try:
        metadata = _read_json(paths["metadata"])
    except FileNotFoundError:
        raise MissingCredentialError("Credential is not configured.")

    metadata.pop("secret", None)
    metadata.pop("secret_values", None)
    return metadata


def load_credential_secret(ref, root=None):
    paths = credential_paths(ref, root=root)
    try:
        data = _read_json(paths["secret"])
    except FileNotFoundError:
        raise MissingCredentialError("Credential secret is not configured.")

    values = data.get("values")
    if not isinstance(values, dict):
        raise CredentialStoreError("Invalid credential secret record.")

    return values


def get_public_credential_status(ref, root=None):
    parsed = parse_secret_ref(ref)
    exists = credential_exists(ref, root=root)
    metadata = {}

    if exists:
        metadata = load_credential_metadata(ref, root=root)

    return {
        "ref": parsed.ref,
        "provider": parsed.provider,
        "name": parsed.name,
        "configured": exists,
        "kind": metadata.get("kind"),
        "created_at": metadata.get("created_at"),
        "updated_at": metadata.get("updated_at"),
        "validation_status": metadata.get("validation_status"),
        "validated_at": metadata.get("validated_at"),
        "label": metadata.get("label"),
    }


def set_credential(
    ref,
    secret_values,
    *,
    kind,
    label=None,
    validation_status=None,
    validated_at=None,
    root=None,
    metadata=None,
):
    parsed = parse_secret_ref(ref)
    if not isinstance(secret_values, dict) or not secret_values:
        raise CredentialStoreError("Credential secret values are required.")

    paths = credential_paths(ref, root=root)
    _ensure_directory(paths["directory"])

    existing = {}
    if credential_exists(ref, root=root):
        existing = load_credential_metadata(ref, root=root)

    now = _now()
    public_metadata = {
        "ref": parsed.ref,
        "provider": parsed.provider,
        "name": parsed.name,
        "kind": str(kind or "").strip(),
        "label": label,
        "created_at": existing.get("created_at") or now,
        "updated_at": now,
        "validation_status": validation_status,
        "validated_at": validated_at,
        "metadata": dict(metadata or {}),
    }

    if not public_metadata["kind"]:
        raise CredentialStoreError("Credential kind is required.")

    _atomic_json(
        paths["secret"],
        {
            "ref": parsed.ref,
            "provider": parsed.provider,
            "name": parsed.name,
            "kind": public_metadata["kind"],
            "values": dict(secret_values),
            "updated_at": now,
        },
    )
    _atomic_json(paths["metadata"], public_metadata)

    return get_public_credential_status(ref, root=root)


def delete_credential(ref, root=None):
    paths = credential_paths(ref, root=root)
    removed = False

    for key in ("secret", "metadata"):
        try:
            os.unlink(paths[key])
            removed = True
        except FileNotFoundError:
            pass

    try:
        os.rmdir(paths["directory"])
    except OSError:
        pass

    return removed


def snapshot_credential(ref, root=None):
    paths = credential_paths(ref, root=root)
    if not credential_exists(ref, root=root):
        return {"exists": False}

    return {
        "exists": True,
        "metadata": _read_json(paths["metadata"]),
        "secret": _read_json(paths["secret"]),
    }


def restore_credential_snapshot(ref, snapshot, root=None):
    if not snapshot.get("exists"):
        delete_credential(ref, root=root)
        return

    paths = credential_paths(ref, root=root)
    _ensure_directory(paths["directory"])
    _atomic_json(paths["secret"], snapshot["secret"])
    _atomic_json(paths["metadata"], snapshot["metadata"])
