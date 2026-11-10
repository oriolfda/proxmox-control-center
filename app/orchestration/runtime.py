"""Standalone read-only WSGI API for the PCC default orchestrator.

This module never imports the legacy O01 runtime and performs no deployment.
The caller supplies validated Settings, project inventory and an API token.
Use a TLS-terminating reverse proxy; do not expose the WSGI listener publicly.
"""
import hmac
import json
import ssl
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
