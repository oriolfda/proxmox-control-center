"""Explicit, non-mutating HTTPS probe of the native simulation endpoint.

An unregistered project MUST be rejected. This is a security/transport probe,
not proof of a successful authorized plan or of execution capabilities.
"""
import json
from http.client import HTTPSConnection
import ssl

from app.orchestration.discovery import _origin, SecureDiscoveryError
from app.orchestration.credentials import resolve_orchestrator_token


class SimulationEndpointNotSupported(SecureDiscoveryError):
    """The authenticated native service does not implement POST /v1/plan."""


def probe_rejected_plan(entry, *, ca_file=None, connection_factory=None, credential_root=None):
    if not entry.enabled:
        raise SecureDiscoveryError("Orchestrator disabled")
    host, port = _origin(entry)
    try:
        context = ssl.create_default_context(cafile=ca_file)
        context.check_hostname = True
        context.verify_mode = ssl.CERT_REQUIRED
        token = resolve_orchestrator_token(entry.credential_ref, root=credential_root)
    except (OSError, ValueError, ssl.SSLError) as exc:
        raise SecureDiscoveryError("Probe configuration unavailable") from exc
    payload = json.dumps({
        "project_id": "pcc-probe-unregistered",
        "environment_id": "qa",
        "action": "prepare",
        "expected_commit": None,
    }).encode("utf-8")
    factory = connection_factory or HTTPSConnection
    conn = None
    try:
        conn = factory(host, port, timeout=3, context=context)
        conn.request("POST", "/v1/plan", body=payload, headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Connection": "close",
        })
        response = conn.getresponse()
        if response.status in (404, 405):
            raise SimulationEndpointNotSupported("Native simulation API not available")
        if response.status != 400:
            raise SecureDiscoveryError("Unexpected simulation probe status")
        if not response.getheader("Content-Type", "").lower().startswith("application/json"):
            raise SecureDiscoveryError("Unexpected probe content type")
        body = response.read(4097)
        if len(body) > 4096 or json.loads(body) != {"error": "invalid_plan_request"}:
            raise SecureDiscoveryError("Unexpected simulation probe response")
    except SecureDiscoveryError:
        raise
    except (OSError, ValueError, ssl.SSLError, UnicodeError) as exc:
        raise SecureDiscoveryError("Simulation probe failed") from exc
    finally:
        if conn is not None:
            conn.close()
    return {"simulation_endpoint_reachable": True,
            "unregistered_project_rejected": True,
            "authorized_plan_verified": False,
            "execution_authorized": False}
