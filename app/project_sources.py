"""Client for a configurable project-orchestrator HTTPS API.

No installation-specific hostnames, environment names or credentials belong here.
"""
from datetime import datetime, timezone
from urllib.parse import urlsplit
import re
import ssl

import httpx

_SHA = re.compile(r"^[0-9a-f]{40}$")
_PROJECT = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class ProjectSourceError(RuntimeError):
    """The project source is unavailable or returned invalid data."""


def validate_endpoint(endpoint: str) -> str:
    if not isinstance(endpoint, str):
        raise ValueError("Project source URL must be a string.")
    endpoint = endpoint.strip()
    parsed = urlsplit(endpoint)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Project source requires an HTTPS URL without embedded credentials.")
    if parsed.path not in ("", "/", "/api/projects"):
        raise ValueError("Project source URL must point to the service root or /api/projects.")
    return endpoint.rstrip("/") if parsed.path == "/api/projects" else endpoint.rstrip("/") + "/api/projects"


def normalize_snapshot(payload: dict, *, max_age_seconds: int = 900, now=None) -> dict:
    if not isinstance(payload, dict) or payload.get("schema") != 1:
        raise ProjectSourceError("Unsupported project snapshot schema.")
    projects = payload.get("projects")
    if not isinstance(projects, list) or len(projects) > 1000:
        raise ProjectSourceError("Invalid project list.")
    try:
        generated = datetime.fromisoformat(payload["generated_at"].replace("Z", "+00:00"))
        if generated.tzinfo is None:
            raise ValueError("Missing timezone")
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise ProjectSourceError("Invalid snapshot timestamp.") from exc
    now = now or datetime.now(timezone.utc)
    age = (now - generated).total_seconds()
    if age < -60:
        raise ProjectSourceError("Snapshot timestamp is in the future.")
    result = []
    seen = set()
    for item in projects:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not _PROJECT.fullmatch(item["id"]):
            raise ProjectSourceError("Invalid project identifier.")
        if item["id"] in seen:
            raise ProjectSourceError("Duplicate project identifier.")
        seen.add(item["id"])
        project = {"id": item["id"]}
        if item.get("manifest") is not None:
            if item["manifest"] not in ("valid", "invalid"):
                raise ProjectSourceError("Invalid manifest status.")
            project["manifest"] = item["manifest"]
        for field in ("prepared_commit", "deployed_commit", "validated_commit"):
            value = item.get(field)
            if value is not None:
                if not isinstance(value, str) or not _SHA.fullmatch(value):
                    raise ProjectSourceError("Invalid commit identifier.")
                project[field] = value
        actions = item.get("available_actions", [])
        if (not isinstance(actions, list) or len(actions) > 10
                or any(a not in ("deploy", "approve") for a in actions)
                or len(actions) != len(set(actions))):
            raise ProjectSourceError("Invalid available actions.")
        project["available_actions"] = actions
        qa_commit = item.get("qa_commit")
        if qa_commit is not None:
            if not isinstance(qa_commit, str) or not _SHA.fullmatch(qa_commit):
                raise ProjectSourceError("Invalid QA commit.")
            project["qa_commit"] = qa_commit
        result.append(project)
    return {
        "schema": 1,
        "next_poll_ms": payload.get("next_poll_ms") if type(payload.get("next_poll_ms")) is int and 1000 <= payload["next_poll_ms"] <= 60000 else 10000,
        "generated_at": generated.isoformat(),
        "environment": payload.get("environment") if isinstance(payload.get("environment"), str) else None,
        "stale": age > max_age_seconds,
        "age_seconds": max(0, int(age)),
        "projects": result,
    }


async def fetch_projects(endpoint: str, token: str, *, timeout: float = 5.0, max_age_seconds: int = 900, ca_file: str | None = None) -> dict:
    url = validate_endpoint(endpoint)
    if not isinstance(token, str) or not token.strip():
        raise ValueError("A project-source credential is required.")
    try:
        tls_context = ssl.create_default_context(cafile=ca_file) if ca_file else True
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False, verify=tls_context) as client:
            response = await client.get(
                url,
                headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            )
            response.raise_for_status()
            if len(response.content) > 1024 * 1024:
                raise ProjectSourceError("Project response exceeds size limit.")
            return normalize_snapshot(response.json(), max_age_seconds=max_age_seconds)
    except (httpx.HTTPError, ValueError, OSError, ssl.SSLError) as exc:
        # Never include request URLs or Authorization headers in public errors.
        raise ProjectSourceError("Unable to retrieve projects from the configured source.") from exc


async def execute_project_action(endpoint: str, token: str, action: str, project: str, *, expected_sha: str | None = None, ca_file: str | None = None) -> dict:
    """Execute only the explicitly supported T01 operations through the orchestrator."""
    if action not in ("prepare", "deploy", "approve") or not isinstance(project, str) or not _PROJECT.fullmatch(project):
        raise ValueError("Invalid project action.")
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Project action credential is required.")
    if action == "approve":
        if not isinstance(expected_sha, str) or not _SHA.fullmatch(expected_sha):
            raise ValueError("Invalid approval SHA.")
    elif expected_sha is not None:
        raise ValueError("Unexpected approval SHA.")
    url = validate_endpoint(endpoint) + "/actions"
    try:
        tls_context = ssl.create_default_context(cafile=ca_file) if ca_file else True
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False, trust_env=False, verify=tls_context) as client:
            response = await client.post(
                url,
                json={"action": action, "project": project, **({"expected_sha": expected_sha} if action == "approve" else {})},
                headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            )
            if len(response.content) > 128 * 1024:
                raise ProjectSourceError("Project action response exceeds size limit.")
            if response.status_code not in (200, 202, 409):
                raise ProjectSourceError("Project action service rejected the request.")
            payload = response.json()
            if response.status_code == 202:
                if (not isinstance(payload, dict) or payload.get("action") != action
                        or payload.get("project") != project
                        or not isinstance(payload.get("id"), str)
                        or not re.fullmatch(r"[0-9a-f]{32}", payload["id"])
                        or payload.get("status") not in ("queued", "running")):
                    raise ProjectSourceError("Invalid asynchronous operation response.")
                return {"accepted": True, "operation_id": payload["id"],
                        "action": action, "project": project, "status": payload["status"]}
            if not isinstance(payload, dict) or payload.get("action") != action or payload.get("project") != project or not isinstance(payload.get("ok"), bool):
                raise ProjectSourceError("Invalid project action response.")
            return {
                "ok": payload["ok"],
                "action": action,
                "project": project,
                "exit_code": payload.get("exit_code"),
                "stdout": str(payload.get("stdout") or "")[-12000:],
                "stderr": str(payload.get("stderr") or "")[-12000:],
                "error": str(payload.get("error") or "")[:500],
            }
    except (httpx.HTTPError, ValueError, OSError, ssl.SSLError) as exc:
        raise ProjectSourceError("Project action service unavailable.") from exc

async def fetch_project_operation(endpoint: str, token: str, operation_id: str, *, ca_file: str | None = None) -> dict:
    """Read an authoritative persisted operation result from O01."""
    if not isinstance(operation_id, str) or not re.fullmatch(r"[0-9a-f]{32}", operation_id):
        raise ValueError("Invalid operation ID.")
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Project-source credential is required.")
    url = validate_endpoint(endpoint) + "/operations/" + operation_id
    try:
        tls_context = ssl.create_default_context(cafile=ca_file) if ca_file else True
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=False, trust_env=False, verify=tls_context) as client:
            response = await client.get(url, headers={
                "Authorization": "Bearer " + token, "Accept": "application/json"})
            if response.status_code == 404:
                raise ProjectSourceError("Operation not found.")
            response.raise_for_status()
            if len(response.content) > 128 * 1024:
                raise ProjectSourceError("Operation response exceeds size limit.")
            payload = response.json()
            if (not isinstance(payload, dict) or payload.get("id") != operation_id
                    or payload.get("status") not in ("queued", "running", "succeeded", "failed", "unknown")
                    or not isinstance(payload.get("project"), str)
                    or not _PROJECT.fullmatch(payload["project"])
                    or payload.get("action") not in ("prepare", "deploy", "approve")):
                raise ProjectSourceError("Invalid operation response.")
            result = payload.get("result") if isinstance(payload.get("result"), dict) else {}
            return {"id": operation_id, "project": payload["project"],
                    "action": payload["action"], "status": payload["status"],
                    "result": {"ok": result.get("ok") is True,
                               "stdout": str(result.get("stdout") or "")[-12000:],
                               "stderr": str(result.get("stderr") or "")[-12000:],
                               "error": str(result.get("error") or payload.get("error") or "")[:500]}}
    except (httpx.HTTPError, ValueError, OSError, ssl.SSLError) as exc:
        raise ProjectSourceError("Unable to retrieve project operation.") from exc
