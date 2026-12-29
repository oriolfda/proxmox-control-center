import os
import time
from dataclasses import dataclass

import httpx

from app.proxmox_tls import proxmox_verify

from app.credential_store import (
    CredentialStoreError,
    MissingCredentialError,
    get_public_credential_status,
    load_credential_secret,
    make_secret_ref,
    set_credential,
)


PROXMOX_PROVIDER = "proxmox"
PROXMOX_CREDENTIAL_NAME = "api-token"
PROXMOX_CREDENTIAL_REF = make_secret_ref(
    PROXMOX_PROVIDER,
    PROXMOX_CREDENTIAL_NAME,
)


class ProxmoxProviderError(RuntimeError):
    pass


class ProxmoxNotConfiguredError(ProxmoxProviderError):
    pass


@dataclass(frozen=True)
class ProxmoxCredentials:
    source: str
    url: str
    user: str
    token_id: str
    token_secret: str
    verify_tls: bool = False
    credential_ref: str | None = None

    @property
    def configured(self):
        return all((
            self.url,
            self.user,
            self.token_id,
            self.token_secret,
        ))

    def headers(self):
        if not self.configured:
            raise ProxmoxNotConfiguredError(
                "Proxmox provider is not configured."
            )

        return {
            "Authorization":
            f"PVEAPIToken={self.user}!{self.token_id}={self.token_secret}"
        }


def _env_credentials():
    values = {
        "url": os.environ.get("PVE_URL"),
        "user": os.environ.get("PVE_USER"),
        "token_id": os.environ.get("PVE_TOKEN_ID"),
        "token_secret": os.environ.get("PVE_TOKEN_SECRET"),
    }

    if not all(values.values()):
        return None

    return ProxmoxCredentials(
        source="env",
        verify_tls=False,
        **values,
    )


def resolve_proxmox_credentials(site_config, credential_root=None):
    provider_config = site_config.provider_config(PROXMOX_PROVIDER)
    credential_ref = provider_config.get("credential_ref")

    if provider_config or credential_ref:
        if not credential_ref:
            raise ProxmoxNotConfiguredError(
                "Proxmox credential reference is not configured."
            )

        secret = load_credential_secret(
            credential_ref,
            root=credential_root,
        )
        token_secret = secret.get("token_secret")
        if not token_secret:
            raise MissingCredentialError(
                "Proxmox token secret is not configured."
            )

        credentials = ProxmoxCredentials(
            source="credential_store",
            url=str(provider_config.get("url") or "").strip(),
            user=str(provider_config.get("user") or "").strip(),
            token_id=str(provider_config.get("token_id") or "").strip(),
            token_secret=str(token_secret),
            verify_tls=bool(provider_config.get("verify_tls", False)),
            credential_ref=credential_ref,
        )

        if not credentials.configured:
            raise ProxmoxNotConfiguredError(
                "Proxmox provider configuration is incomplete."
            )

        return credentials

    credentials = _env_credentials()
    if credentials:
        return credentials

    raise ProxmoxNotConfiguredError("Proxmox provider is not configured.")


def public_proxmox_status(site_config, credential_root=None):
    provider_config = site_config.provider_config(PROXMOX_PROVIDER)
    credential_ref = provider_config.get("credential_ref")

    if provider_config or credential_ref:
        credential = None
        configured = False
        if credential_ref:
            try:
                credential = get_public_credential_status(
                    credential_ref,
                    root=credential_root,
                )
                configured = bool(credential.get("configured"))
            except CredentialStoreError:
                credential = {
                    "ref": credential_ref,
                    "configured": False,
                    "error": "invalid_credential_ref",
                }

        return {
            "configured": configured and bool(
                provider_config.get("url")
                and provider_config.get("user")
                and provider_config.get("token_id")
            ),
            "source": "credential_store",
            "url": provider_config.get("url"),
            "user": provider_config.get("user"),
            "token_id": provider_config.get("token_id"),
            "verify_tls": bool(provider_config.get("verify_tls", False)),
            "credential_ref": credential_ref,
            "credential": credential,
        }

    env_credentials = _env_credentials()
    if env_credentials:
        return {
            "configured": True,
            "source": "env",
            "url": env_credentials.url,
            "user": env_credentials.user,
            "token_id": env_credentials.token_id,
            "verify_tls": env_credentials.verify_tls,
            "credential_ref": None,
            "credential": None,
        }

    return {
        "configured": False,
        "source": None,
        "url": None,
        "user": None,
        "token_id": None,
        "verify_tls": False,
        "credential_ref": credential_ref,
        "credential": None,
    }


async def validate_proxmox_credentials(
    *,
    url,
    user,
    token_id,
    token_secret,
    verify_tls=False,
    client_factory=None,
):
    credentials = ProxmoxCredentials(
        source="received",
        url=str(url or "").strip(),
        user=str(user or "").strip(),
        token_id=str(token_id or "").strip(),
        token_secret=str(token_secret or ""),
        verify_tls=bool(verify_tls),
    )

    if not credentials.configured:
        return {
            "valid": False,
            "status": "invalid",
            "error": "Proxmox credential fields are incomplete.",
        }

    client_factory = client_factory or httpx.AsyncClient

    try:
        async with client_factory(
            verify=proxmox_verify(credentials.verify_tls),
            timeout=10,
        ) as client:
            response = await client.get(
                f"{credentials.url.rstrip('/')}/api2/json/version",
                headers=credentials.headers(),
            )
            response.raise_for_status()

        return {
            "valid": True,
            "status": "valid",
            "validated_at": int(time.time()),
        }

    except (httpx.InvalidURL, httpx.UnsupportedProtocol):
        return {
            "valid": False,
            "status": "invalid",
            "error_code": "invalid_url",
            "error": "Proxmox URL is not valid.",
        }
    except httpx.TimeoutException:
        return {
            "valid": False,
            "status": "invalid",
            "error_code": "timeout",
            "error": "Proxmox did not respond before the timeout.",
        }
    except httpx.ConnectError as exc:
        message = str(exc).lower()
        if "certificate" in message or "ssl" in message:
            return {
                "valid": False,
                "status": "invalid",
                "error_code": "tls_certificate",
                "error": "Proxmox TLS certificate could not be verified.",
            }

        return {
            "valid": False,
            "status": "invalid",
            "error_code": "connection_failed",
            "error": "Proxmox host is not reachable.",
        }
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            return {
                "valid": False,
                "status": "invalid",
                "error_code": "authentication_failed",
                "error": "Proxmox rejected the API token.",
            }

        return {
            "valid": False,
            "status": "invalid",
            "error_code": "http_error",
            "error": "Proxmox returned an unexpected HTTP response.",
        }
    except Exception:
        return {
            "valid": False,
            "status": "invalid",
            "error_code": "internal_error",
            "error": "Proxmox credential validation failed.",
        }


def persist_proxmox_credential(
    *,
    token_secret,
    validation,
    root=None,
):
    if not validation.get("valid"):
        raise ProxmoxProviderError(
            "Invalid Proxmox credential cannot be activated."
        )

    return set_credential(
        PROXMOX_CREDENTIAL_REF,
        {"token_secret": token_secret},
        kind="proxmox-api-token",
        label="Proxmox API token",
        validation_status="valid",
        validated_at=validation.get("validated_at") or int(time.time()),
        root=root,
    )
