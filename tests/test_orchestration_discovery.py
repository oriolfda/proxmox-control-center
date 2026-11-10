import json
import unittest
from unittest.mock import Mock, patch

from app.orchestration.discovery import fetch_json, SecureDiscoveryError
from app.orchestration.registry import RegisteredOrchestrator


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.entry = RegisteredOrchestrator(
            "o01", "https://example.internal:8788",
            "credential:orchestrator/o01", True,
        )
        self.token = "x" * 40

    def test_verified_read_only_get(self):
        response = Mock(status=200)
        response.getheader.return_value = "application/json"
        response.read.return_value = b'{"protocol_version":"1.0"}'
        connection = Mock()
        connection.getresponse.return_value = response
        factory = Mock(return_value=connection)
        payload = fetch_json(self.entry, "/v1/health",
                             resolve_secret=lambda ref: self.token,
                             connection_factory=factory)
        self.assertEqual(payload["protocol_version"], "1.0")
        args, kwargs = factory.call_args
        self.assertTrue(kwargs["context"].check_hostname)
        self.assertEqual(kwargs["context"].verify_mode, 2)
        self.assertEqual(connection.request.call_args.args[:2], ("GET", "/v1/health"))
        connection.close.assert_called_once()

    @patch("app.orchestration.discovery.ssl.create_default_context")
    def test_custom_ca_keeps_verification(self, make_context):
        context = Mock()
        make_context.return_value = context
        response = Mock(status=200)
        response.getheader.return_value = "application/json"
        response.read.return_value = b"{}"
        connection = Mock()
        connection.getresponse.return_value = response
        fetch_json(self.entry, "/v1/health", resolve_secret=lambda _: self.token,
                   connection_factory=Mock(return_value=connection),
                   ca_file="/app/data/orchestration/tls/ca.crt")
        make_context.assert_called_once_with(cafile="/app/data/orchestration/tls/ca.crt")
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, 2)

    @patch("app.orchestration.discovery.ssl.create_default_context", side_effect=OSError("private path"))
    def test_missing_ca_fails_closed(self, make_context):
        with self.assertRaisesRegex(SecureDiscoveryError, "TLS trust configuration unavailable"):
            fetch_json(self.entry, "/v1/health", resolve_secret=lambda _: self.token,
                       connection_factory=Mock(), ca_file="/missing/ca.crt")

    def test_denies_write_route_without_network(self):
        factory = Mock()
        with self.assertRaises(SecureDiscoveryError):
            fetch_json(self.entry, "/v1/deploy",
                       resolve_secret=lambda ref: self.token,
                       connection_factory=factory)
        factory.assert_not_called()

    def test_disabled_entry_never_resolves_secret(self):
        resolver = Mock()
        with self.assertRaises(SecureDiscoveryError):
            fetch_json(RegisteredOrchestrator(
                "o01", self.entry.endpoint, self.entry.credential_ref, False
            ), "/v1/health", resolve_secret=resolver)
        resolver.assert_not_called()

    def test_http_error_does_not_expose_token(self):
        response = Mock(status=401)
        connection = Mock()
        connection.getresponse.return_value = response
        with self.assertRaises(SecureDiscoveryError) as caught:
            fetch_json(self.entry, "/v1/health",
                       resolve_secret=lambda ref: self.token,
                       connection_factory=Mock(return_value=connection))
        self.assertNotIn(self.token, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
