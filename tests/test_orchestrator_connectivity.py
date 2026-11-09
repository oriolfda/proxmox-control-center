"""Read-only orchestrator connectivity endpoint tests (no real network)."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from app.main import orchestrator_existing_projects_check


class OrchestratorConnectivityTests(unittest.TestCase):
    def test_valid_existing_inventory(self):
        with patch("app.project_provider.read_project_inventory", new=AsyncMock(
            return_value={"projects": [{"id": "pcc"}, {"id": "botc"}]}
        )):
            response = asyncio.run(orchestrator_existing_projects_check())
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'"project_count":2', response.body)
        self.assertIn(b'"native_v1_compatible":false', response.body)
        self.assertNotIn(b"token", response.body)

    def test_unavailable_provider_fails_closed(self):
        from app.project_sources import ProjectSourceError
        with patch("app.project_provider.read_project_inventory", new=AsyncMock(
            side_effect=ProjectSourceError("sensitive-internal-error")
        )):
            response = asyncio.run(orchestrator_existing_projects_check())
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(b"sensitive-internal-error", response.body)

    def test_malformed_inventory_is_not_success(self):
        with patch("app.project_provider.read_project_inventory", new=AsyncMock(
            return_value={"projects": "invalid"}
        )):
            response = asyncio.run(orchestrator_existing_projects_check())
        self.assertEqual(response.status_code, 503)


if __name__ == "__main__":
    unittest.main()
