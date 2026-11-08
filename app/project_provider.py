"""Generic project inventory and restricted action provider.

Configuration lives in SiteConfig.providers["projects"]; secrets remain in the
existing credential store. This module never embeds site-specific addresses.
"""
from app.credential_store import (
    make_secret_ref,
    get_public_credential_status,
    load_credential_secret,
    MissingCredentialError,
)
from app.project_sources import fetch_projects, validate_endpoint, execute_project_action, fetch_project_operation, ProjectSourceError

PROJECT_CREDENTIAL_REF = make_secret_ref("projects", "orchestrator")
PROJECT_ACTION_CREDENTIAL_REF = make_secret_ref("projects", "actions")


def public_project_source(site_config):
    settings = site_config.provider_config("projects")
    endpoint = settings.get("endpoint")
    status = get_public_credential_status(PROJECT_CREDENTIAL_REF)
    return {
        "configured": bool(endpoint) and status["configured"],
        "endpoint": endpoint if isinstance(endpoint, str) else None,
        "credential_ref": PROJECT_CREDENTIAL_REF,
        "credential": status,
    }


async def read_project_inventory(site_config):
    settings = site_config.provider_config("projects")
    endpoint = settings.get("endpoint")
    if not endpoint:
        raise ProjectSourceError("Project source is not configured.")
    try:
        url = validate_endpoint(endpoint)
        values = load_credential_secret(PROJECT_CREDENTIAL_REF)
        token = values.get("token")
        if not isinstance(token, str) or not token:
            raise ProjectSourceError("Project source credential is incomplete.")
        ca_file = settings.get("ca_file")
        if ca_file is not None and (not isinstance(ca_file, str) or not ca_file.startswith("/")):
            raise ValueError("Project CA path must be absolute.")
        return await fetch_projects(url, token, ca_file=ca_file)
    except (ValueError, MissingCredentialError) as exc:
        raise ProjectSourceError("Project source configuration is invalid.") from exc


async def run_project_action(site_config, action: str, project: str, *, expected_sha: str | None = None) -> dict:
    settings = site_config.provider_config("projects")
    endpoint = settings.get("endpoint")
    if not endpoint:
        raise ProjectSourceError("Project source is not configured.")
    try:
        url = validate_endpoint(endpoint)
        values = load_credential_secret(PROJECT_ACTION_CREDENTIAL_REF)
        token = values.get("token")
        ca_file = settings.get("ca_file")
        if ca_file is not None and (not isinstance(ca_file, str) or not ca_file.startswith("/")):
            raise ValueError("Project CA path must be absolute.")
        return await execute_project_action(url, token, action, project, expected_sha=expected_sha, ca_file=ca_file)
    except (ValueError, MissingCredentialError) as exc:
        raise ProjectSourceError("Project action configuration is invalid.") from exc

async def read_project_operation(site_config, operation_id: str) -> dict:
    settings = site_config.provider_config("projects")
    endpoint = settings.get("endpoint")
    if not endpoint:
        raise ProjectSourceError("Project source is not configured.")
    try:
        url = validate_endpoint(endpoint)
        values = load_credential_secret(PROJECT_CREDENTIAL_REF)
        token = values.get("token")
        ca_file = settings.get("ca_file")
        if ca_file is not None and (not isinstance(ca_file, str) or not ca_file.startswith("/")):
            raise ValueError("Project CA path must be absolute.")
        return await fetch_project_operation(url, token, operation_id, ca_file=ca_file)
    except (ValueError, MissingCredentialError) as exc:
        raise ProjectSourceError("Project operation configuration is invalid.") from exc
