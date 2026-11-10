"""Strict HTTPS-only PCC discovery adapter. No connections on import.

Transport and secret resolution are injected for deterministic tests.
No deploy/approve/prepare routes exist here.
"""
from http.client import HTTPSConnection
import json
import re
import ssl
from urllib.parse import urlsplit

from app.orchestration.registry import RegisteredOrchestrator
from app.orchestration.response_schema import validate_snapshot, ResponseSchemaError

_ROUTES = ("/v1/health", "/v1/capabilities", "/v1/projects")
_LIMIT = 1024 * 1024


class SecureDiscoveryError(ValueError):
    pass


def _origin(entry):
    if not isinstance(entry, RegisteredOrchestrator) or entry.adapter_kind != "native-v1":
        raise SecureDiscoveryError("Unsupported orchestrator entry")
    try:
        parsed = urlsplit(entry.endpoint)
        port = parsed.port
    except ValueError as exc:
        raise SecureDiscoveryError("Invalid endpoint") from exc
    if (parsed.scheme != "https" or not parsed.hostname or not port
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise SecureDiscoveryError("Only HTTPS origins are supported")
    return parsed.hostname, port


def fetch_json(entry, route, *, resolve_secret, connection_factory=None, ca_file=None):
    """Fetch one allowlisted route with verified TLS and no redirect following.

    resolve_secret(ref) must be supplied by an approved secret store.
    Default transport uses Python's verified system trust store.
    """
    host, port = _origin(entry)
    if route not in _ROUTES:
        raise SecureDiscoveryError("Route not allowed")
    if not entry.enabled:
        raise SecureDiscoveryError("Orchestrator disabled")
    if not callable(resolve_secret):
        raise SecureDiscoveryError("Secret resolver required")
    if not isinstance(entry.credential_ref, str) or not re.fullmatch(
            r"credential:orchestrator/[a-z0-9][a-z0-9_.-]*", entry.credential_ref):
        raise SecureDiscoveryError("Invalid credential reference")
    try:
        token = resolve_secret(entry.credential_ref)
    except Exception as exc:
        raise SecureDiscoveryError("Credential unavailable") from exc
    if (not isinstance(token, str) or len(token) < 32 or len(token) > 4096
            or not token.isascii() or any(c in token for c in "\r\n")):
        raise SecureDiscoveryError("Credential invalid")
    # Never disable certificate or hostname verification.
    try:
        context = ssl.create_default_context(cafile=ca_file)
    except (OSError, ssl.SSLError, ValueError) as exc:
        raise SecureDiscoveryError("TLS trust configuration unavailable") from exc
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    factory = connection_factory or HTTPSConnection
    conn = None
    try:
        conn = factory(host, port, timeout=3, context=context)
        conn.request("GET", route, headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "Connection": "close",
        })
        response = conn.getresponse()
        if response.status != 200:
            raise SecureDiscoveryError("Discovery HTTP request rejected")
        content_type = response.getheader("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            raise SecureDiscoveryError("Unexpected content type")
        body = response.read(_LIMIT + 1)
        if len(body) > _LIMIT:
            raise SecureDiscoveryError("Discovery response too large")
    except SecureDiscoveryError:
        raise
    except (OSError, ssl.SSLError, ValueError) as exc:
        raise SecureDiscoveryError("Secure discovery failed") from exc
    finally:
        if conn is not None:
            conn.close()
    try:
        payload = json.loads(body)
    except (UnicodeError, ValueError) as exc:
        raise SecureDiscoveryError("Invalid discovery JSON") from exc
    if not isinstance(payload, dict):
        raise SecureDiscoveryError("Discovery payload must be an object")
    return payload


def inspect_registered(entry, *, resolve_secret, connection_factory=None, ca_file=None):
    """Read-only snapshot with identity/version checks; no writes."""
    def get(route):
        return fetch_json(entry, route, resolve_secret=resolve_secret,
                          connection_factory=connection_factory, ca_file=ca_file)

    health = get("/v1/health")
    capabilities = get("/v1/capabilities")
    if (health.get("protocol_version") != "1.0"
            or capabilities.get("protocol_version") != "1.0"):
        raise SecureDiscoveryError("Unsupported protocol")
    if (health.get("orchestrator_id") != entry.id
            or capabilities.get("orchestrator_id") != entry.id):
        raise SecureDiscoveryError("Unexpected orchestrator identity")
    features = capabilities.get("features")
    if not isinstance(features, dict) or features.get("read_only_discovery") is not True:
        raise SecureDiscoveryError("Missing discovery capability")
    projects = get("/v1/projects")
    if type(projects.get("schema_version")) is not int or projects["schema_version"] != 1:
        raise SecureDiscoveryError("Unsupported inventory schema")
    if not isinstance(projects.get("bindings"), list):
        raise SecureDiscoveryError("Invalid inventory")
    snapshot = {"orchestrator_id": entry.id, "health": health,
                "capabilities": capabilities, "projects": projects}
    try:
        return validate_snapshot(snapshot, entry.id)
    except ResponseSchemaError as exc:
        raise SecureDiscoveryError("Invalid discovery response schema") from exc
