"""Standalone read-only WSGI API for the PCC default orchestrator.

This module never imports the legacy O01 runtime and performs no deployment.
The caller supplies validated Settings, project inventory and an API token.
Use a TLS-terminating reverse proxy; do not expose the WSGI listener publicly.
"""
import os
import hmac
import json
import ssl
from wsgiref.simple_server import make_server

from app.orchestration.contracts import capabilities, health, parse_binding, ContractError
from app.orchestration.planning import plan_operation


def make_app(settings, project_inventory, token):
    if not isinstance(token, str) or len(token) < 32:
        raise ValueError("A strong API token is required")
    if not isinstance(project_inventory, dict) or set(project_inventory) != {"schema_version", "bindings"}:
        raise ValueError("Invalid project inventory")
    if project_inventory["schema_version"] != 1 or not isinstance(project_inventory["bindings"], list):
        raise ValueError("Invalid project inventory")

    try:
        validated_bindings = tuple(parse_binding(raw, settings) for raw in project_inventory["bindings"])
    except (ContractError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid project bindings") from exc

    routes = {
        "/v1/health": lambda: health(settings),
        "/v1/capabilities": lambda: capabilities(settings),
        "/v1/projects": lambda: project_inventory,
    }

    def application(environ, start_response):
        def respond(status, payload):
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            start_response(status, [
                ("Content-Type", "application/json"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
            ])
            return [body]

        supplied = environ.get("HTTP_AUTHORIZATION", "")
        if not hmac.compare_digest(supplied, "Bearer " + token):
            return respond("401 Unauthorized", {"error": "unauthorized"})
        method = environ.get("REQUEST_METHOD")
        path = environ.get("PATH_INFO", "")
        config = os.environ.get("PCC_DEPLOYER_CONFIG_FILE")
        if config and path == "/v1/projects" and method == "GET":
            from app.orchestration.lifecycle import inventory
            try:
                return respond("200 OK", {"schema_version": 1, "bindings": inventory(config)})
            except (ValueError, OSError, KeyError, TypeError):
                return respond("503 Service Unavailable", {"error": "inventory_unavailable"})
        if config and path == "/v1/coordinate":
            if method != "POST":
                return respond("405 Method Not Allowed", {"error": "method_not_allowed"})
            from app.orchestration.lifecycle import coordinate
            try:
                length = int(environ.get("CONTENT_LENGTH", "0"))
                if not 1 <= length <= 4096:
                    raise ValueError("Invalid length")
                payload = json.loads(environ["wsgi.input"].read(length))
                return respond("200 OK", coordinate(config, payload))
            except (ValueError, OSError, KeyError, TypeError):
                return respond("409 Conflict", {"error": "coordination_denied"})
        if path == "/v1/plan":
            if method != "POST":
                return respond("405 Method Not Allowed", {"error": "method_not_allowed"})
            if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
                return respond("415 Unsupported Media Type", {"error": "unsupported_media_type"})
            try:
                raw_length = environ.get("CONTENT_LENGTH", "")
                if not raw_length.isascii() or not raw_length.isdecimal():
                    raise ValueError("Missing length")
                length = int(raw_length)
                if not 1 <= length <= 4096:
                    return respond("413 Content Too Large", {"error": "invalid_body_size"})
                stream = environ.get("wsgi.input")
                if stream is None:
                    raise ValueError("Missing request body")
                body = stream.read(length)
                if len(body) != length:
                    raise ValueError("Truncated body")
                payload = json.loads(body)
                if not isinstance(payload, dict) or set(payload) != {
                    "project_id", "environment_id", "action", "expected_commit"
                }:
                    raise ValueError("Invalid plan request")
                plan = plan_operation(
                    validated_bindings, project_id=payload["project_id"],
                    environment_id=payload["environment_id"],
                    action=payload["action"],
                    expected_commit=payload["expected_commit"],
                )
            except (ValueError, UnicodeError, TypeError, ContractError):
                return respond("400 Bad Request", {"error": "invalid_plan_request"})
            return respond("200 OK", plan.public_dict())
        if method != "GET":
            return respond("405 Method Not Allowed", {"error": "method_not_allowed"})
        route = routes.get(path)
        if route is None:
            return respond("404 Not Found", {"error": "not_found"})
        return respond("200 OK", route())

    return application


def serve_loopback(app, port):
    """Local development only. Production requires authenticated HTTPS ingress."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    with make_server("127.0.0.1", port, app) as server:
        server.serve_forever()


def serve_https(app, host, port, certificate, private_key):
    """Serve authenticated HTTPS; deployment must supply trusted certificates.

    This does not configure client trust, certificate issuance or firewall rules.
    Never expose the listener to the internet without an explicit deployment review.
    """
    if not isinstance(host, str) or not host or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid HTTPS listener")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=certificate, keyfile=private_key)
    with make_server(host, port, app) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever()
