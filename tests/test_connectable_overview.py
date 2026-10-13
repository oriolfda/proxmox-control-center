import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_LEAK_CONNECTABLE_OVERVIEW_SECRET"


class ConnectableOverviewTests(unittest.TestCase):
    def _run_script(self, script):
        with tempfile.TemporaryDirectory() as site_dir:
            with tempfile.TemporaryDirectory() as credential_dir:
                env = os.environ.copy()
                for key in (
                    "PVE_URL",
                    "PVE_USER",
                    "PVE_TOKEN_ID",
                    "PVE_TOKEN_SECRET",
                    "PCC_SITE_CONFIG_MODE",
                ):
                    env.pop(key, None)

                env.update({
                    "PCC_SITE_CONFIG_DIR": site_dir,
                    "PCC_FEATURE_CONFIG_DIR": site_dir,
                    "PCC_OVERVIEW_CONFIG_DIR": site_dir,
                    "PCC_CREDENTIAL_STORE_DIR": credential_dir,
                    "PCC_STATIC_ROOT": str(ROOT / "static"),
                    "PCC_ENV_FILE": "/tmp/proxmox-control-center-missing.env",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONPATH": str(ROOT),
                })

                return subprocess.run(
                    [sys.executable, "-c", script],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )

    def test_default_feature_state_and_navigation(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    features = client.get("/api/features").json()

print(json.dumps(features, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        features = data["features"]

        self.assertTrue(features["overview"]["enabled"])
        self.assertTrue(features["containers"]["enabled"])
        self.assertTrue(features["apps"]["enabled"])
        self.assertTrue(features["apps"]["navigation_visible"])
        self.assertEqual(features["apps"]["technical_state"], "not_configured")

    def test_feature_disable_persists_and_hides_navigation(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    client.put("/api/features/apps", json={"enabled": False})
    features = client.get("/api/features").json()["features"]
    reloaded = main.feature_config_store.load_feature_config(
        root=main.feature_config_store.FEATURE_CONFIG_LOAD_RESULT.path.rsplit("/", 1)[0],
        create=False,
    ).config

print(json.dumps({
    "apps": features["apps"],
    "reloaded_enabled": reloaded.enabled("apps"),
}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertFalse(data["apps"]["enabled"])
        self.assertFalse(data["apps"]["navigation_visible"])
        self.assertFalse(data["apps"]["polling_eligible"])
        self.assertFalse(data["reloaded_enabled"])

    def test_default_overview_creation_and_renderer_preference(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    before = client.get("/api/overview").json()
    after = client.put("/api/overview/renderer", json={"renderer": "technical"}).json()

print(json.dumps({
    "before": before,
    "after": after,
}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        before = data["before"]
        after = data["after"]

        self.assertEqual(before["renderer"], "physical")
        self.assertEqual(
            [zone["feature_id"] for zone in before["zones"]],
            ["containers", "disks"],
        )
        self.assertEqual(len(before["connections"]), 1)
        self.assertEqual(after["renderer"], "technical")
        self.assertEqual(
            [zone["id"] for zone in before["zones"]],
            [zone["id"] for zone in after["zones"]],
        )
        self.assertEqual(before["connections"], after["connections"])

    def test_connection_validation_rejects_bad_payloads(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

base = {
    "schema_version": 1,
    "renderer": "physical",
    "sections": [{"id": "main", "title": "Overview", "position": 0}],
    "zones": [
        {"id": "zone-a", "type": "feature", "feature_id": "containers", "section_id": "main", "size": "medium", "visible": True, "config": {}},
        {"id": "zone-b", "type": "feature", "feature_id": "apps", "section_id": "main", "size": "medium", "visible": True, "config": {}}
    ],
}

with TestClient(main.app) as client:
    self_connection = dict(base, connections=[{"zone_a": "zone-a", "side_a": "right", "zone_b": "zone-a", "side_b": "left"}])
    invalid_side = dict(base, connections=[{"zone_a": "zone-a", "side_a": "diagonal", "zone_b": "zone-b", "side_b": "left"}])
    duplicate = dict(base, connections=[
        {"zone_a": "zone-a", "side_a": "right", "zone_b": "zone-b", "side_b": "left"},
        {"zone_a": "zone-b", "side_a": "left", "zone_b": "zone-a", "side_b": "right"},
    ])
    out = {
        "self": client.put("/api/overview", json=self_connection).json(),
        "side": client.put("/api/overview", json=invalid_side).json(),
        "duplicate": client.put("/api/overview", json=duplicate).json(),
    }

print(json.dumps(out, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertFalse(data["self"]["ok"])
        self.assertFalse(data["side"]["ok"])
        self.assertFalse(data["duplicate"]["ok"])

    def test_remove_zone_is_distinct_from_disable_feature(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    overview = client.get("/api/overview").json()
    model = {
        "schema_version": overview["schema_version"],
        "renderer": overview["renderer"],
        "sections": overview["sections"],
        "zones": [
            {key: zone[key] for key in ("id", "type", "feature_id", "section_id", "size", "visible", "config")}
            for zone in overview["zones"]
        ],
        "connections": overview["connections"],
    }
    model["zones"].append({
        "id": "zone-apps",
        "type": "feature",
        "feature_id": "apps",
        "section_id": "main",
        "size": "medium",
        "visible": True,
        "config": {},
    })
    model["connections"].append({
        "zone_a": "zone-containers",
        "side_a": "right",
        "zone_b": "zone-apps",
        "side_b": "left",
    })
    with_apps = client.put("/api/overview", json=model).json()
    model["zones"] = [zone for zone in model["zones"] if zone["id"] != "zone-apps"]
    model["connections"] = [
        connection for connection in model["connections"]
        if connection["zone_a"] != "zone-apps" and connection["zone_b"] != "zone-apps"
    ]
    removed = client.put("/api/overview", json=model).json()
    features = client.get("/api/features").json()["features"]

print(json.dumps({
    "with_apps": [zone["id"] for zone in with_apps["zones"]],
    "removed": [zone["id"] for zone in removed["zones"]],
    "apps_feature": features["apps"],
}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertIn("zone-apps", data["with_apps"])
        self.assertNotIn("zone-apps", data["removed"])
        self.assertTrue(data["apps_feature"]["enabled"])
        self.assertTrue(data["apps_feature"]["navigation_visible"])

    def test_malformed_overview_recovers_with_default_model(self):
        script = """
import json
import os
from fastapi.testclient import TestClient

path = os.path.join(os.environ["PCC_OVERVIEW_CONFIG_DIR"], "overview-config.json")
os.makedirs(os.path.dirname(path), exist_ok=True)
with open(path, "w", encoding="utf-8") as handle:
    handle.write("{bad json")

import app.main as main

with TestClient(main.app) as client:
    overview = client.get("/api/overview").json()

print(json.dumps(overview, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["status"], "invalid")
        self.assertEqual(
            [zone["feature_id"] for zone in data["zones"]],
            ["containers", "disks"],
        )

    def test_proxmox_only_overview_degrades_optional_zones(self):
        script = f"""
import json
from fastapi.testclient import TestClient
import app.main as main

async def fake_validate(**payload):
    return {{
        "valid": payload.get("token_secret") == {SECRET!r},
        "status": "valid",
        "validated_at": 123,
    }}

main.validate_proxmox_credentials = fake_validate

with TestClient(main.app) as client:
    client.put(
        "/api/providers/proxmox/credential",
        json={{
            "url": "https://pve.example.test:8006",
            "user": "pcc@pve",
            "token_id": "setup",
            "token_secret": {SECRET!r},
        }},
    )
    overview = client.get("/api/overview").json()
    setup = client.get("/api/setup/status").json()

print(json.dumps({{
    "setup": setup,
    "overview": overview,
}}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(SECRET, result.stdout)
        data = json.loads(result.stdout)
        self.assertEqual(data["setup"]["status"], "complete")
        self.assertEqual(
            data["overview"]["feature_states"]["apps"]["technical_state"],
            "not_configured",
        )
        self.assertIn(
            "apps",
            [zone["feature_id"] for zone in data["overview"]["available_zones"]],
        )

    def test_static_landing_and_discover_uriester_regression(self):
        html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        css = (ROOT / "static" / "css" / "control-center.css").read_text(
            encoding="utf-8"
        )

        self.assertIn('let currentPage="overview"', js)
        self.assertIn('data-page="overview" class="active"', html)
        self.assertIn("function overviewVisibleLayout", js)
        self.assertIn("--px:", js)
        self.assertIn("left:var(--px)", css)
        self.assertNotIn("(var(--x) + 4)", css)
        self.assertNotIn("(var(--y) + 3)", css)
        self.assertNotIn("discover-v8-uriester", js)
        self.assertNotIn('discover-v7-card-title">URIester', js)
        self.assertNotIn("alert(", js)
        self.assertNotIn("confirm(", js)
        self.assertNotIn("prompt(", js)

    def test_overview_viewport_translation_keeps_origin_cluster_visible(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        viewport = re.search(
            r"const OVERVIEW_VIEWPORT = \{.*?\};",
            js,
            re.S,
        ).group(0)
        function = re.search(
            r"function overviewVisibleLayout\(zones\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)
        script = f"""
{viewport}
{function}
const zones = overviewVisibleLayout([
  {{
    id: "zone-containers",
    visible: true,
    layout: {{ x: 0, y: 0, w: 2, h: 2 }}
  }},
  {{
    id: "zone-disks",
    visible: true,
    layout: {{ x: 0, y: 1, w: 2, h: 1 }}
  }}
]);
process.stdout.write(JSON.stringify(zones.map(zone => {{
  return {{ id: zone.id, viewport: zone.viewport }};
}})));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        zones = {
            item["id"]: item["viewport"]
            for item in json.loads(result.stdout)
        }

        self.assertEqual(zones["zone-containers"]["px"], 48)
        self.assertEqual(zones["zone-containers"]["py"], 42)
        self.assertEqual(zones["zone-disks"]["px"], 48)
        self.assertEqual(zones["zone-disks"]["py"], 196)
        self.assertGreater(zones["zone-containers"]["pw"], 0)
        self.assertGreater(zones["zone-containers"]["ph"], 0)


if __name__ == "__main__":
    unittest.main()
