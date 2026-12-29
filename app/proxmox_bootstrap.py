import secrets
import time
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.proxmox_tls import proxmox_verify


PCC_USER = "controlcenter@pve"
PCC_TOKEN_ID = "pcc-token"
PCC_ROLE = "PCCOperator"
PCC_PRIVILEGES = (
    "Datastore.Audit",
    "Sys.Audit",
    "VM.Audit",
    "VM.Config.Options",
    "VM.PowerMgmt",
)


class ProxmoxBootstrapError(RuntimeError):
    def __init__(self, code, message, *, stage=None, http_status=None):
        super().__init__(message)
        self.code = code
        self.stage = stage
        self.http_status = http_status


@dataclass(frozen=True)
class BootstrapResult:
    url: str
    user: str
    token_id: str
    token_secret: str
    verify_tls: bool
    validated_at: int


def _safe_error(exc, *, stage=None):
    if isinstance(exc, httpx.TimeoutException):
        return ProxmoxBootstrapError(
            "timeout",
            "Proxmox did not respond before the timeout.",
        )
    if isinstance(exc, (httpx.InvalidURL, httpx.UnsupportedProtocol)):
        return ProxmoxBootstrapError(
            "invalid_url",
            "Proxmox URL is not valid.",
        )
    if isinstance(exc, httpx.ConnectError):
        message = str(exc).lower()
        if "certificate" in message or "ssl" in message:
            return ProxmoxBootstrapError(
                "tls_certificate",
                "Proxmox TLS certificate could not be verified.",
            )
        return ProxmoxBootstrapError(
            "connection_failed",
            "Proxmox host is not reachable.",
        )
    if isinstance(exc, httpx.HTTPStatusError):
        if exc.response.status_code in (401, 403):
            return ProxmoxBootstrapError(
                "administrator_authentication_failed",
                "Proxmox rejected the administrator credentials.",
                stage=stage,
                http_status=exc.response.status_code,
            )
        if exc.response.status_code == 409:
            return ProxmoxBootstrapError(
                "identity_exists",
                "The dedicated PCC identity already exists. Use manual setup or choose the existing token intentionally.",
                stage=stage,
                http_status=exc.response.status_code,
            )
        return ProxmoxBootstrapError(
            "http_error",
            "Proxmox returned an unexpected HTTP response.",
            stage=stage,
            http_status=exc.response.status_code,
        )
    return ProxmoxBootstrapError(
        "bootstrap_failed",
        "The dedicated PCC identity could not be created.",
    )


async def bootstrap_proxmox_identity(
    *,
    url,
    admin_user,
    admin_password,
    verify_tls=False,
    client_factory=None,
):
    """Create a least-privilege PCC identity without persisting admin secrets."""
    url = str(url or "").strip().rstrip("/")
    admin_user = str(admin_user or "").strip()
    admin_password = str(admin_password or "")
    if not url or not admin_user or not admin_password:
        raise ProxmoxBootstrapError(
            "incomplete",
            "Proxmox URL and administrator credentials are required.",
        )

    client_factory = client_factory or httpx.AsyncClient
    stage = "connect"
    try:
        async with client_factory(verify=proxmox_verify(bool(verify_tls)), timeout=15) as client:
            stage = "authenticate"
            login = await client.post(
                f"{url}/api2/json/access/ticket",
                data={"username": admin_user, "password": admin_password},
            )
            login.raise_for_status()
            auth = (login.json() or {}).get("data") or {}
            ticket = auth.get("ticket")
            csrf = auth.get("CSRFPreventionToken")
            if not ticket or not csrf:
                raise ProxmoxBootstrapError(
                    "administrator_authentication_failed",
                    "Proxmox did not return an administrator session.",
                )

            headers = {"CSRFPreventionToken": csrf}
            cookies = {"PVEAuthCookie": ticket}

            async def mutate(method, path, data=None, *, operation=None):
                nonlocal stage
                stage = operation or f"{method.lower()}:{path}"
                response = await client.request(
                    method,
                    f"{url}/api2/json{path}",
                    data=data,
                    headers=headers,
                    cookies=cookies,
                )
                response.raise_for_status()
                return (response.json() or {}).get("data")

            user_path = quote(PCC_USER, safe="")
            role_path = f"/access/roles/{quote(PCC_ROLE, safe='')}"
            created_role = False
            created_user = False
            created_token = False
            acl_created = False
            token_id = PCC_TOKEN_ID
            token_path = None
            try:
                # The role and service user are intentionally shared resources.
                # Query collection endpoints rather than deleting/recreating named
                # resources: multiple PCC installations may legitimately share them.
                stage = "inspect_roles"
                roles_response = await client.get(
                    f"{url}/api2/json/access/roles", headers=headers, cookies=cookies
                )
                roles_response.raise_for_status()
                roles = (roles_response.json() or {}).get("data") or []
                role_data = next(
                    (item for item in roles if str(item.get("roleid") or "") == PCC_ROLE),
                    None,
                )
                if role_data is None:
                    await mutate("POST", "/access/roles", {
                        "roleid": PCC_ROLE,
                        "privs": " ".join(PCC_PRIVILEGES),
                    }, operation="create_role")
                    created_role = True
                else:
                    existing_privs = set(str(role_data.get("privs") or "").split())
                    required_privs = set(PCC_PRIVILEGES)
                    if not required_privs.issubset(existing_privs):
                        merged_privs = sorted(existing_privs | required_privs)
                        await mutate(
                            "PUT", role_path,
                            {"privs": " ".join(merged_privs)},
                            operation="extend_role",
                        )

                stage = "inspect_users"
                users_response = await client.get(
                    f"{url}/api2/json/access/users", headers=headers, cookies=cookies
                )
                users_response.raise_for_status()
                users = (users_response.json() or {}).get("data") or []
                user_exists = any(
                    str(item.get("userid") or "") == PCC_USER for item in users
                )
                if not user_exists:
                    await mutate("POST", "/access/users", {
                        "userid": PCC_USER,
                        "enable": 1,
                        "comment": "Proxmox Control Center service identity",
                    }, operation="create_user")
                    created_user = True

                # Token secrets cannot be recovered. If the canonical token already
                # exists, create a new per-installation token instead of replacing it.
                stage = "inspect_tokens"
                tokens_path = f"/access/users/{user_path}/token"
                token_response = await client.get(
                    f"{url}/api2/json{tokens_path}",
                    headers=headers, cookies=cookies,
                )
                token_response.raise_for_status()
                tokens = (token_response.json() or {}).get("data") or []
                existing_token_ids = {
                    str(item.get("tokenid") or "") for item in tokens
                }
                if PCC_TOKEN_ID not in existing_token_ids:
                    token_id = PCC_TOKEN_ID
                else:
                    token_id = f"{PCC_TOKEN_ID}-{secrets.token_hex(3)}"
                    while token_id in existing_token_ids:
                        token_id = f"{PCC_TOKEN_ID}-{secrets.token_hex(3)}"
                token_path = (
                    f"/access/users/{user_path}/token/"
                    f"{quote(token_id, safe='')}"
                )

                token_data = await mutate(
                    "POST", token_path,
                    {
                        "privsep": 1,
                        "comment": "Proxmox Control Center API token",
                    },
                    operation="create_token",
                ) or {}
                created_token = True
                token_secret = str(token_data.get("value") or "")
                if not token_secret:
                    raise ProxmoxBootstrapError(
                        "token_secret_missing",
                        "Proxmox created the token but did not return its one-time secret.",
                    )

                await mutate("PUT", "/access/acl", {
                    "path": "/",
                    "users": PCC_USER,
                    "tokens": f"{PCC_USER}!{token_id}",
                    "roles": PCC_ROLE,
                    "propagate": 1,
                }, operation="assign_acl")
                acl_created = True

                token_headers = {
                    "Authorization":
                    f"PVEAPIToken={PCC_USER}!{token_id}={token_secret}"
                }
                stage = "validate_token"
                check = await client.get(
                    f"{url}/api2/json/version",
                    headers=token_headers,
                )
                check.raise_for_status()

                return BootstrapResult(
                    url=url,
                    user=PCC_USER,
                    token_id=token_id,
                    token_secret=token_secret,
                    verify_tls=bool(verify_tls),
                    validated_at=int(time.time()),
                )
            except Exception:
                failed_stage = stage
                cleanup = []
                if acl_created:
                    cleanup.append(("PUT", "/access/acl", {
                        "path": "/",
                        "tokens": f"{PCC_USER}!{token_id}",
                        "roles": PCC_ROLE,
                        "delete": 1,
                    }))
                if created_token and token_path:
                    cleanup.append(("DELETE", token_path, None))
                if created_user:
                    cleanup.append(("DELETE", f"/access/users/{user_path}", None))
                if created_role:
                    cleanup.append(("DELETE", role_path, None))
                for method, path, data in cleanup:
                    try:
                        await mutate(method, path, data)
                    except Exception:
                        pass
                # Cleanup is best-effort and must never overwrite the stage that
                # actually caused bootstrap to fail.
                stage = failed_stage
                raise
    except ProxmoxBootstrapError:
        raise
    except Exception as exc:
        raise _safe_error(exc, stage=stage) from None
    finally:
        # Explicitly drop the only local reference to the administrator secret.
        admin_password = None
