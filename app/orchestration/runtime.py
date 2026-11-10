"""Standalone read-only WSGI API for the PCC default orchestrator.

This module never imports the legacy O01 runtime and performs no deployment.
The caller supplies validated Settings, project inventory and an API token.
Use a TLS-terminating reverse proxy; do not expose the WSGI listener publicly.
"""
import hmac
import json
from wsgiref.simple_server import make_server

from app.orchestration.contracts import capabilities, health


def make_app(settings, project_inventory, token):
    if not isinstance(token, str) or len(token) < 32:
        raise ValueError("A strong API token is required")
    if not isinstance(project_inventory, dict) or set(project_inventory) != {"schema_version", "bindings"}:
        raise ValueError("Invalid project inventory")
    if project_inventory["schema_version"] != 1 or not isinstance(project_inventory["bindings"], list):
        raise ValueError("Invalid project inventory")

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
        if environ.get("REQUEST_METHOD") != "GET":
            return respond("405 Method Not Allowed", {"error": "method_not_allowed"})
        route = routes.get(environ.get("PATH_INFO", ""))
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
