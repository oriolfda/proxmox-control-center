import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_IMPORT_CONFIG_DIR = tempfile.mkdtemp(prefix="pcc-overview-import-")
os.environ.setdefault("PCC_SITE_CONFIG_DIR", _IMPORT_CONFIG_DIR)
os.environ.setdefault("PCC_FEATURE_CONFIG_DIR", _IMPORT_CONFIG_DIR)
os.environ.setdefault("PCC_OVERVIEW_CONFIG_DIR", _IMPORT_CONFIG_DIR)
os.environ.setdefault("PCC_CREDENTIAL_STORE_DIR", _IMPORT_CONFIG_DIR)

from app.overview_config import (
    OverviewConfig,
    OverviewConnection,
    OverviewSection,
    OverviewZone,
    layout_overview,
)


ROOT = Path(__file__).resolve().parents[1]
SECRET = "DO_NOT_LEAK_CONNECTABLE_OVERVIEW_SECRET"


class ConnectableOverviewTests(unittest.TestCase):
    def _layout_for_connection(
        self,
        side_a,
        side_b,
        *,
        target_size="medium",
        placed_size="medium",
    ):
        config = OverviewConfig(
            renderer="physical",
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(
                OverviewZone(
                    id="zone-target",
                    type="feature",
                    feature_id="containers",
                    section_id="main",
                    size=target_size,
                ),
                OverviewZone(
                    id="zone-placed",
                    type="feature",
                    feature_id="apps",
                    section_id="main",
                    size=placed_size,
                ),
            ),
            connections=(
                OverviewConnection(
                    zone_a="zone-target",
                    side_a=side_a,
                    zone_b="zone-placed",
                    side_b=side_b,
                ),
            ),
        )
        return layout_overview(config)["grid"]

    def _rects_overlap(self, left, right):
        return (
            left["x"] < right["x"] + right["w"]
            and left["x"] + left["w"] > right["x"]
            and left["y"] < right["y"] + right["h"]
            and left["y"] + left["h"] > right["y"]
        )

    def test_layout_places_right_snap_adjacent_to_target(self):
        grid = self._layout_for_connection("right", "left")
        self.assertEqual(grid["zone-target"]["x"], 0)
        self.assertEqual(grid["zone-target"]["w"], 2)
        self.assertEqual(grid["zone-placed"]["x"], 2)
        self.assertEqual(grid["zone-placed"]["y"], 0)
        self.assertFalse(
            self._rects_overlap(grid["zone-target"], grid["zone-placed"])
        )

    def test_layout_places_left_top_and_bottom_snaps_adjacent_to_target(self):
        left = self._layout_for_connection("left", "right")
        self.assertEqual(left["zone-placed"]["x"], -2)
        self.assertEqual(left["zone-placed"]["y"], 0)

        top = self._layout_for_connection("top", "bottom")
        self.assertEqual(top["zone-placed"]["x"], 0)
        self.assertEqual(top["zone-placed"]["y"], -1)

        bottom = self._layout_for_connection(
            "bottom",
            "top",
            target_size="large",
            placed_size="medium",
        )
        self.assertEqual(bottom["zone-target"]["h"], 2)
        self.assertEqual(bottom["zone-placed"]["x"], 0)
        self.assertEqual(bottom["zone-placed"]["y"], 2)
        self.assertFalse(
            self._rects_overlap(bottom["zone-target"], bottom["zone-placed"])
        )

    def test_layout_accounts_for_different_zone_sizes(self):
        grid = self._layout_for_connection(
            "right",
            "left",
            target_size="large",
            placed_size="compact",
        )
        self.assertEqual(grid["zone-target"]["w"], 2)
        self.assertEqual(grid["zone-target"]["h"], 2)
        self.assertEqual(grid["zone-placed"]["x"], 2)
        self.assertEqual(grid["zone-placed"]["y"], 0)
        self.assertFalse(
            self._rects_overlap(grid["zone-target"], grid["zone-placed"])
        )

    def test_sticky_vertical_layout_with_different_heights_is_adjacent(self):
        bottom = self._layout_for_connection(
            "bottom",
            "top",
            target_size="compact",
            placed_size="large",
        )
        self.assertGreaterEqual(
            bottom["zone-placed"]["y"],
            bottom["zone-target"]["y"] + bottom["zone-target"]["h"],
        )
        self.assertFalse(
            self._rects_overlap(bottom["zone-target"], bottom["zone-placed"])
        )

        top = self._layout_for_connection(
            "top",
            "bottom",
            target_size="compact",
            placed_size="large",
        )
        self.assertLessEqual(
            top["zone-placed"]["y"] + top["zone-placed"]["h"],
            top["zone-target"]["y"],
        )
        self.assertFalse(
            self._rects_overlap(top["zone-target"], top["zone-placed"])
        )

    def test_legacy_overview_without_positions_derives_safe_initial_positions(self):
        config = OverviewConfig.from_dict({
            "schema_version": 1,
            "renderer": "physical",
            "sections": [{"id": "main", "title": "Overview", "position": 0}],
            "zones": [
                {
                    "id": "zone-containers",
                    "type": "feature",
                    "feature_id": "containers",
                    "section_id": "main",
                    "size": "large",
                    "visible": True,
                    "config": {},
                },
                {
                    "id": "zone-disks",
                    "type": "feature",
                    "feature_id": "disks",
                    "section_id": "main",
                    "size": "medium",
                    "visible": True,
                    "config": {},
                },
            ],
            "connections": [
                {
                    "zone_a": "zone-containers",
                    "side_a": "bottom",
                    "zone_b": "zone-disks",
                    "side_b": "top",
                }
            ],
        })
        self.assertEqual(config.positioning, "free")
        grid = layout_overview(config)["grid"]
        self.assertEqual(grid["zone-containers"]["x"], 0)
        self.assertEqual(grid["zone-containers"]["y"], 0)
        self.assertEqual(grid["zone-disks"]["x"], 0)
        self.assertEqual(grid["zone-disks"]["y"], 2)

    def test_free_positioning_uses_persistent_coordinates_not_connection_snap(self):
        config = OverviewConfig(
            renderer="physical",
            positioning="free",
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(
                OverviewZone(
                    id="zone-target",
                    type="feature",
                    feature_id="containers",
                    section_id="main",
                    size="medium",
                    x=0,
                    y=0,
                ),
                OverviewZone(
                    id="zone-placed",
                    type="feature",
                    feature_id="apps",
                    section_id="main",
                    size="medium",
                    x=4.5,
                    y=1.25,
                ),
            ),
            connections=(
                OverviewConnection(
                    zone_a="zone-target",
                    side_a="right",
                    zone_b="zone-placed",
                    side_b="left",
                ),
            ),
        )
        grid = layout_overview(config)["grid"]
        self.assertEqual(grid["zone-placed"]["x"], 4.5)
        self.assertEqual(grid["zone-placed"]["y"], 1.25)

    def test_custom_logical_dimensions_are_persisted_and_used_for_layout(self):
        zone = OverviewZone(
            id="zone-wide",
            type="feature",
            feature_id="containers",
            section_id="main",
            size="medium",
            x=1.5,
            y=2,
            w=3.25,
            h=1.5,
        )
        data = zone.to_dict()
        self.assertEqual(data["w"], 3.25)
        self.assertEqual(data["h"], 1.5)

        config = OverviewConfig(
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(OverviewZone.from_dict(data),),
        )
        grid = layout_overview(config)["grid"]["zone-wide"]
        self.assertEqual(grid["x"], 1.5)
        self.assertEqual(grid["y"], 2)
        self.assertEqual(grid["w"], 3.25)
        self.assertEqual(grid["h"], 1.5)

    def test_hidden_connections_round_trip(self):
        from app.overview_config import default_overview_config
        original = default_overview_config()
        hidden = OverviewConfig.from_dict(original.with_renderer("none").to_dict())
        self.assertEqual(hidden.renderer, "none")
        self.assertEqual(hidden.connections, original.connections)
        self.assertEqual(hidden.zones, original.zones)
        self.assertEqual(hidden.with_renderer("physical").connections, original.connections)

    def test_renderer_and_positioning_preferences_preserve_geometry(self):
        config = OverviewConfig(
            renderer="physical",
            positioning="free",
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(
                OverviewZone(
                    id="zone-a",
                    type="feature",
                    feature_id="containers",
                    section_id="main",
                    x=3,
                    y=4,
                ),
            ),
        )
        rendered = config.with_renderer("technical")
        sticky = rendered.with_positioning("sticky")

        self.assertEqual(rendered.positioning, "free")
        self.assertEqual(sticky.renderer, "technical")
        self.assertEqual(sticky.zones[0].x, 3)
        self.assertEqual(sticky.zones[0].y, 4)

    def test_canvas_margin_is_config_preference_not_zone_geometry(self):
        config = OverviewConfig(
            renderer="physical",
            positioning="free",
            canvas_margin=0,
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(
                OverviewZone(
                    id="zone-a",
                    type="feature",
                    feature_id="containers",
                    section_id="main",
                    x=2,
                    y=3,
                ),
            ),
        )
        self.assertEqual(config.canvas_margin, 0)
        data = config.to_dict()
        self.assertEqual(data["canvas_margin"], 0)
        self.assertEqual(data["zones"][0]["x"], 2)
        self.assertEqual(data["zones"][0]["y"], 3)

        changed = OverviewConfig.from_dict({**data, "canvas_margin": 32})
        self.assertEqual(changed.canvas_margin, 32)
        self.assertEqual(changed.zones[0].x, 2)
        self.assertEqual(changed.zones[0].y, 3)

    def test_layout_rejects_area_collisions(self):
        config = OverviewConfig(
            renderer="physical",
            sections=(OverviewSection("main", "Overview", 0),),
            zones=(
                OverviewZone(
                    id="zone-a",
                    type="feature",
                    feature_id="containers",
                    section_id="main",
                    size="large",
                ),
                OverviewZone(
                    id="zone-b",
                    type="feature",
                    feature_id="apps",
                    section_id="main",
                    size="medium",
                ),
                OverviewZone(
                    id="zone-c",
                    type="feature",
                    feature_id="disks",
                    section_id="main",
                    size="medium",
                ),
                OverviewZone(
                    id="zone-d",
                    type="feature",
                    feature_id="disks",
                    section_id="main",
                    size="large",
                ),
            ),
            connections=(
                OverviewConnection(
                    zone_a="zone-a",
                    side_a="right",
                    zone_b="zone-b",
                    side_b="left",
                ),
                OverviewConnection(
                    zone_a="zone-b",
                    side_a="bottom",
                    zone_b="zone-c",
                    side_b="top",
                ),
                OverviewConnection(
                    zone_a="zone-c",
                    side_a="left",
                    zone_b="zone-d",
                    side_b="right",
                ),
            ),
        )
        with self.assertRaisesRegex(ValueError, "Overview layout collision"):
            layout_overview(config)

    def test_invalid_collision_is_not_persisted(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

payload = {
    "schema_version": 1,
    "renderer": "physical",
    "sections": [{"id": "main", "title": "Overview", "position": 0}],
    "zones": [
        {"id": "zone-a", "type": "feature", "feature_id": "containers", "section_id": "main", "size": "large", "visible": True, "config": {}},
        {"id": "zone-b", "type": "feature", "feature_id": "apps", "section_id": "main", "size": "medium", "visible": True, "config": {}},
        {"id": "zone-c", "type": "feature", "feature_id": "disks", "section_id": "main", "size": "medium", "visible": True, "config": {}},
        {"id": "zone-d", "type": "feature", "feature_id": "disks", "section_id": "main", "size": "large", "visible": True, "config": {}}
    ],
    "connections": [
        {"zone_a": "zone-a", "side_a": "right", "zone_b": "zone-b", "side_b": "left"},
        {"zone_a": "zone-b", "side_a": "bottom", "zone_b": "zone-c", "side_b": "top"},
        {"zone_a": "zone-c", "side_a": "left", "zone_b": "zone-d", "side_b": "right"}
    ],
}

with TestClient(main.app) as client:
    before = client.get("/api/overview").json()
    failed = client.put("/api/overview", json=payload).json()
    after = client.get("/api/overview").json()

print(json.dumps({
    "failed": failed,
    "before": [zone["id"] for zone in before["zones"]],
    "after": [zone["id"] for zone in after["zones"]],
}, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertFalse(data["failed"]["ok"])
        self.assertIn("layout collision", data["failed"]["error"])
        self.assertEqual(data["before"], data["after"])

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
        self.assertEqual(before["positioning"], "free")
        self.assertEqual(before["canvas_margin"], 32)
        self.assertEqual(
            [zone["feature_id"] for zone in before["zones"]],
            ["containers", "disks"],
        )
        self.assertEqual(len(before["connections"]), 1)
        self.assertEqual(after["renderer"], "technical")
        self.assertEqual(after["positioning"], "free")
        self.assertEqual(after["canvas_margin"], 32)
        self.assertEqual(
            [zone["id"] for zone in before["zones"]],
            [zone["id"] for zone in after["zones"]],
        )
        self.assertEqual(before["connections"], after["connections"])

    def test_positioning_preference_persists_without_rearranging_zones(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    before = client.get("/api/overview").json()
    after = client.put("/api/overview/positioning", json={"positioning": "sticky"}).json()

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

        self.assertEqual(before["positioning"], "free")
        self.assertEqual(after["positioning"], "sticky")
        self.assertEqual(before["connections"], after["connections"])
        self.assertEqual(
            [(zone["id"], zone.get("x"), zone.get("y")) for zone in before["zones"]],
            [(zone["id"], zone.get("x"), zone.get("y")) for zone in after["zones"]],
        )

    def test_canvas_margin_payload_persists_without_rearranging_zones(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    before = client.get("/api/overview").json()
    payload = {
        "schema_version": before["schema_version"],
        "renderer": before["renderer"],
        "positioning": before["positioning"],
        "canvas_margin": 0,
        "sections": before["sections"],
        "zones": [
            {key: zone[key] for key in zone if key in {"id", "type", "feature_id", "section_id", "size", "visible", "config", "x", "y", "w", "h"}}
            for zone in before["zones"]
        ],
        "connections": before["connections"],
    }
    after = client.put("/api/overview", json=payload).json()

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

        self.assertEqual(after["canvas_margin"], 0)
        self.assertEqual(before["connections"], after["connections"])
        self.assertEqual(
            [(zone["id"], zone.get("x"), zone.get("y")) for zone in before["zones"]],
            [(zone["id"], zone.get("x"), zone.get("y")) for zone in after["zones"]],
        )

    def test_api_persists_free_coordinates_with_connection(self):
        script = """
import json
from fastapi.testclient import TestClient
import app.main as main

with TestClient(main.app) as client:
    overview = client.get("/api/overview").json()
    payload = {
        "schema_version": overview["schema_version"],
        "renderer": overview["renderer"],
        "positioning": "free",
        "sections": overview["sections"],
        "zones": [
            {key: zone[key] for key in zone if key in {"id", "type", "feature_id", "section_id", "size", "visible", "config", "x", "y"}}
            for zone in overview["zones"]
        ],
        "connections": overview["connections"],
    }
    payload["zones"].append({
        "id": "zone-apps",
        "type": "feature",
        "feature_id": "apps",
        "section_id": "main",
        "size": "medium",
        "visible": True,
        "config": {},
        "x": 5.5,
        "y": 0.75,
    })
    payload["connections"].append({
        "zone_a": "zone-containers",
        "side_a": "right",
        "zone_b": "zone-apps",
        "side_b": "left",
    })
    saved = client.put("/api/overview", json=payload).json()

print(json.dumps(saved, sort_keys=True))
"""
        result = self._run_script(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        apps = next(zone for zone in data["zones"] if zone["id"] == "zone-apps")
        self.assertEqual(data["positioning"], "free")
        self.assertEqual(apps["x"], 5.5)
        self.assertEqual(apps["y"], 0.75)
        self.assertEqual(apps["layout"]["x"], 5.5)
        self.assertEqual(apps["layout"]["y"], 0.75)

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
        self.assertIn("function overviewCandidateRect", js)
        self.assertIn("function overviewEdgeProximity", js)
        self.assertIn("function overviewConnectorPoint", js)
        self.assertIn("function overviewRenderConnections", js)
        self.assertIn("function overviewFinalDropRect", js)
        self.assertIn("function overviewLogicalRectFromCanvasRect", js)
        self.assertIn("function persistOverviewDisconnect", js)
        self.assertIn("function cancelOverviewDrag", js)
        self.assertIn('id="overviewPositioning"', js)
        self.assertIn('id="overviewCanvasMargin"', js)
        self.assertIn("function overviewCanvasMargin", js)
        self.assertNotIn("paddingX", js)
        self.assertNotIn("paddingY", js)
        self.assertIn("overview-drag-ghost", css)
        self.assertIn("overview-snap.visible", css)
        self.assertIn("visibility:hidden", css)
        self.assertNotIn("function overviewConnectedComponent", js)
        self.assertIn("--px:", js)
        self.assertIn("left:var(--px)", css)
        self.assertNotIn("(var(--x) + 4)", css)
        self.assertNotIn("(var(--y) + 3)", css)
        self.assertNotIn("discover-v8-uriester", js)
        self.assertNotIn('discover-v7-card-title">URIester', js)
        self.assertNotIn("alert(", js)
        self.assertNotIn("confirm(", js)
        self.assertNotIn("prompt(", js)

        pointermove = re.search(
            r'window\.addEventListener\("pointermove".*?\n\}\);',
            js,
            re.S,
        ).group(0)
        self.assertIn("overviewMoveGhost", pointermove)
        self.assertIn("overviewEvaluateSnap", pointermove)
        self.assertNotIn("saveOverviewModel", pointermove)

    def test_overview_viewport_translation_keeps_origin_cluster_visible(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        viewport = re.search(
            r"const OVERVIEW_VIEWPORT = \{.*?\};",
            js,
            re.S,
        ).group(0)
        margin = re.search(
            r"function overviewCanvasMargin\(\)\{.*?\n\}",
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
let overviewCache = {{ canvas_margin: 32 }};
let overviewCustomize = false;
let overviewDraft = null;
function overviewActiveModel(){{ return overviewCustomize && overviewDraft ? overviewDraft : overviewCache; }}
{margin}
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
    layout: {{ x: 0, y: 2, w: 2, h: 1 }}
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

        self.assertEqual(zones["zone-containers"]["px"], 0)
        self.assertEqual(zones["zone-containers"]["py"], 0)
        self.assertEqual(zones["zone-disks"]["px"], 0)
        self.assertEqual(zones["zone-disks"]["py"], 308)
        self.assertGreater(zones["zone-containers"]["pw"], 0)
        self.assertGreater(zones["zone-containers"]["ph"], 0)

    def test_canvas_margin_zero_removes_hidden_padding(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        viewport = re.search(
            r"const OVERVIEW_VIEWPORT = \{.*?\};",
            js,
            re.S,
        ).group(0)
        margin = re.search(
            r"function overviewCanvasMargin\(\)\{.*?\n\}",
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
let overviewCache = {{ canvas_margin: 0 }};
let overviewCustomize = false;
let overviewDraft = null;
function overviewActiveModel(){{ return overviewCustomize && overviewDraft ? overviewDraft : overviewCache; }}
{margin}
{function}
const zones = overviewVisibleLayout([
  {{ id: "zone-a", visible: true, layout: {{ x: 0, y: 0, w: 2, h: 1 }} }}
]);
process.stdout.write(JSON.stringify(zones[0].viewport));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        viewport_data = json.loads(result.stdout)
        self.assertEqual(viewport_data["px"], 0)
        self.assertEqual(viewport_data["py"], 0)

    def test_canvas_margin_is_boundary_not_coordinate_origin(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        parts = [
            re.search(r"const OVERVIEW_VIEWPORT = \{.*?\};", js, re.S).group(0),
            re.search(r"function overviewCanvasMargin\(\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewViewportForRect\(rect\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewWithinCanvasBounds\(rect\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewLayoutOrigin\(\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewRoundLogical\(value\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewLogicalRectFromCanvasRect\(rect\)\{.*?\n\}", js, re.S).group(0),
        ]
        script = f"""
let overviewCache = {{ canvas_margin: 32 }};
let overviewCustomize = false;
let overviewDraft = null;
function overviewActiveModel(){{ return overviewCustomize && overviewDraft ? overviewDraft : overviewCache; }}
{chr(10).join(parts)}
const atOrigin = overviewViewportForRect({{x:0,y:0,w:2,h:1}});
const fromPointer = overviewLogicalRectFromCanvasRect({{x:0,y:0,w:334,h:136}});
const inside = overviewWithinCanvasBounds({{x:1,y:1,w:2,h:1}});
const nearBoundary = overviewWithinCanvasBounds({{x:0.25,y:0.25,w:2,h:1}});
const leftOutside = overviewWithinCanvasBounds({{x:0,y:0,w:2,h:1}});
process.stdout.write(JSON.stringify({{atOrigin,fromPointer,inside,nearBoundary,leftOutside}}));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["atOrigin"]["px"], 0)
        self.assertEqual(data["atOrigin"]["py"], 0)
        self.assertEqual(data["fromPointer"]["x"], 0)
        self.assertEqual(data["fromPointer"]["y"], 0)
        self.assertTrue(data["inside"])
        self.assertTrue(data["nearBoundary"])
        self.assertFalse(data["leftOutside"])

    def test_canvas_margin_zero_and_right_bottom_bounds(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        parts = [
            re.search(r"const OVERVIEW_VIEWPORT = \{.*?\};", js, re.S).group(0),
            re.search(r"function overviewCanvasMargin\(\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewViewportForRect\(rect\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewWithinCanvasBounds\(rect\)\{.*?\n\}", js, re.S).group(0),
        ]
        script = f"""
let overviewCache = {{ canvas_margin: 0 }};
let overviewCustomize = false;
let overviewDraft = null;
function overviewActiveModel(){{ return overviewCustomize && overviewDraft ? overviewDraft : overviewCache; }}
{chr(10).join(parts)}
const size = {{w:2,h:1}};
const maxX=(OVERVIEW_VIEWPORT.width-(size.w*OVERVIEW_VIEWPORT.unitX-OVERVIEW_VIEWPORT.gap))/OVERVIEW_VIEWPORT.unitX;
const maxY=(OVERVIEW_VIEWPORT.height-(size.h*OVERVIEW_VIEWPORT.unitY-OVERVIEW_VIEWPORT.gap))/OVERVIEW_VIEWPORT.unitY;
const margin0 = {{
  origin: overviewWithinCanvasBounds({{x:0,y:0,...size}}),
  negative: overviewWithinCanvasBounds({{x:-0.25,y:0,...size}}),
  right: overviewWithinCanvasBounds({{x:maxX,y:0,...size}}),
  beyondRight: overviewWithinCanvasBounds({{x:maxX+0.25,y:0,...size}}),
  bottom: overviewWithinCanvasBounds({{x:0,y:maxY,...size}}),
  beyondBottom: overviewWithinCanvasBounds({{x:0,y:maxY+0.25,...size}})
}};
overviewCache = {{ canvas_margin: 32 }};
const maxX32=(OVERVIEW_VIEWPORT.width-32-(size.w*OVERVIEW_VIEWPORT.unitX-OVERVIEW_VIEWPORT.gap))/OVERVIEW_VIEWPORT.unitX;
const maxY32=(OVERVIEW_VIEWPORT.height-32-(size.h*OVERVIEW_VIEWPORT.unitY-OVERVIEW_VIEWPORT.gap))/OVERVIEW_VIEWPORT.unitY;
const margin32 = {{
  inside: overviewWithinCanvasBounds({{x:1,y:1,...size}}),
  right: overviewWithinCanvasBounds({{x:maxX32,y:1,...size}}),
  beyondRight: overviewWithinCanvasBounds({{x:maxX32+0.25,y:1,...size}}),
  bottom: overviewWithinCanvasBounds({{x:1,y:maxY32,...size}}),
  beyondBottom: overviewWithinCanvasBounds({{x:1,y:maxY32+0.25,...size}})
}};
process.stdout.write(JSON.stringify({{margin0,margin32}}));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["margin0"]["origin"])
        self.assertFalse(data["margin0"]["negative"])
        self.assertTrue(data["margin0"]["right"])
        self.assertFalse(data["margin0"]["beyondRight"])
        self.assertTrue(data["margin0"]["bottom"])
        self.assertFalse(data["margin0"]["beyondBottom"])
        self.assertTrue(data["margin32"]["inside"])
        self.assertTrue(data["margin32"]["right"])
        self.assertFalse(data["margin32"]["beyondRight"])
        self.assertTrue(data["margin32"]["bottom"])
        self.assertFalse(data["margin32"]["beyondBottom"])

    def test_resize_geometry_does_not_use_canvas_margin_as_origin(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        parts = [
            re.search(r"function overviewRoundLogical\(value\)\{.*?\n\}", js, re.S).group(0),
            re.search(r"function overviewResizeCandidate\(resize,clientX,clientY\)\{.*?\n\}", js, re.S).group(0),
        ]
        script = f"""
const OVERVIEW_VIEWPORT = {{ unitX:176, unitY:154, gap:18, width:1600, height:900 }};
{chr(10).join(parts)}
const base={{edge:"se",startClientX:100,startClientY:100,startRect:{{x:2,y:3,w:2,h:1}}}};
const east = overviewResizeCandidate({{...base,edge:"e"}},276,100);
const south = overviewResizeCandidate({{...base,edge:"s"}},100,254);
const west = overviewResizeCandidate({{...base,edge:"w"}},-76,100);
const north = overviewResizeCandidate({{...base,edge:"n"}},100,-54);
const corner = overviewResizeCandidate(base,276,254);
process.stdout.write(JSON.stringify({{east,south,west,north,corner}}));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["east"], {"x": 2, "y": 3, "w": 3, "h": 1})
        self.assertEqual(data["south"], {"x": 2, "y": 3, "w": 2, "h": 2})
        self.assertEqual(data["west"], {"x": 1, "y": 3, "w": 3, "h": 1})
        self.assertEqual(data["north"], {"x": 2, "y": 2, "w": 2, "h": 2})
        self.assertEqual(data["corner"], {"x": 2, "y": 3, "w": 3, "h": 2})

    def test_drag_preview_does_not_persist_until_drop(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        pointermove = re.search(
            r'window\.addEventListener\("pointermove".*?\n\}\);',
            js,
            re.S,
        ).group(0)
        pointerup = re.search(
            r'window\.addEventListener\("pointerup".*?\n\}\);',
            js,
            re.S,
        ).group(0)

        self.assertIn("overviewShowSnapPreview", pointermove)
        self.assertIn("overviewMoveGhost", pointermove)
        self.assertIn("overviewEvaluateSnap", pointermove)
        self.assertIn("overviewRenderConnections", pointermove)
        self.assertNotIn("saveOverviewModel", pointermove)
        self.assertIn("persistOverviewDrop", pointerup)
        self.assertNotIn("persistOverviewDisconnect", pointerup)
        self.assertIn("Escape", js)

    def test_drag_moves_single_zone_and_preserves_state_until_drop(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        persist = re.search(
            r"async function persistOverviewDrop\(drag\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)
        cancel = re.search(
            r"function cancelOverviewDrag\(\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)

        self.assertIn("zone.x=finalRect.x", persist)
        self.assertIn("zone.y=finalRect.y", persist)
        self.assertIn("overviewConnectionExists", persist)
        self.assertIn("overviewDraft=overviewApplyDraftLayout(model)", persist)
        self.assertIn("overviewMarkDraftDirty", persist)
        self.assertNotIn("saveOverviewModel", persist)
        self.assertNotIn("overviewCompatibleExistingConnections", persist)
        self.assertNotIn("componentIds", persist)
        self.assertNotIn("overviewConnectedComponent", js)
        self.assertIn("classList.remove(\"drag-source\")", cancel)
        self.assertIn("overviewRenderConnections", cancel)
        self.assertNotIn("saveOverviewModel", cancel)

    def test_free_sticky_drop_logic_is_frontend_separated(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        final_rect = re.search(
            r"function overviewFinalDropRect\(drag\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)
        persist = re.search(
            r"async function persistOverviewDrop\(drag\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)

        self.assertIn('==="sticky"', final_rect)
        self.assertIn("drag.target.candidate", final_rect)
        self.assertIn("drag.currentRect", final_rect)
        self.assertIn("finalRect.x", persist)
        self.assertIn("finalRect.y", persist)
        self.assertIn("/api/overview/positioning", js)
        self.assertIn("overviewDraft.renderer=event.target.value", js)
        self.assertIn("overviewDraft.positioning=event.target.value", js)
        self.assertIn("async function overviewSaveDesignMode", js)
        self.assertIn("function overviewCancelDesignMode", js)
        self.assertIn("overviewConfirmDiscardChanges", js)
        self.assertIn("overviewDraft.canvas_margin", js)

    def test_design_mode_has_transactional_draft_and_palette_drop(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        css = (ROOT / "static" / "css" / "control-center.css").read_text(
            encoding="utf-8"
        )

        self.assertIn("let overviewDraft=null", js)
        self.assertIn("let overviewDraftDirty=false", js)
        self.assertIn("function overviewStartDesignMode", js)
        self.assertIn("function overviewCancelDesignMode", js)
        self.assertIn("async function overviewSaveDesignMode", js)
        self.assertIn("function overviewApplyDraftLayout", js)
        self.assertIn("canvas_margin:Number(source.canvas_margin ?? 32)", js)
        self.assertIn("overviewZoneLibrary", js)
        self.assertIn("drag.dropToLibrary", js)
        self.assertIn("overviewLibraryDropActive", js)
        self.assertIn("zone-library.drop-target", css)
        self.assertIn("connectable-overview.operational", css)

    def test_direct_resize_handles_and_draft_resize_logic(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        css = (ROOT / "static" / "css" / "control-center.css").read_text(
            encoding="utf-8"
        )

        self.assertIn("overview-resize-handle", js)
        self.assertIn("data-resize-edge=\"ne\"", js)
        self.assertIn("function startOverviewResize", js)
        self.assertIn("function overviewResizeCandidate", js)
        self.assertIn("function overviewMoveResize", js)
        self.assertIn("overviewCanPlaceRect(candidate", js)
        self.assertIn("function overviewWithinCanvasBounds", js)
        self.assertIn("if(!overviewWithinCanvasBounds(rect))return false", js)
        self.assertIn("zone.w=rect.w", js)
        self.assertIn("zone.h=rect.h", js)
        self.assertIn("overviewDraft=overviewResize.snapshot", js)
        self.assertNotIn("data-zone-resize", js)
        self.assertNotIn(">Mida</button>", js)
        self.assertIn(".overview-resize-handle.ne", css)
        self.assertIn("cursor:nwse-resize", css)

    def test_normal_mode_uses_scheduled_shared_connection_render(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        css = (ROOT / "static" / "css" / "control-center.css").read_text(
            encoding="utf-8"
        )

        self.assertIn("function overviewScheduleConnectionRender", js)
        self.assertIn("requestAnimationFrame", js)
        self.assertIn('window.addEventListener("resize"', js)
        self.assertIn("overviewScheduleConnectionRender();", js)
        self.assertIn("function overviewConnectorPoint", js)
        self.assertIn("overviewConnectorPoint(connection.zone_a", js)
        self.assertIn(".connectable-overview.operational .zone-connector", css)
        self.assertIn("opacity:0", css)

    def test_renderer_specific_connection_styles_are_distinct(self):
        css = (ROOT / "static" / "css" / "control-center.css").read_text(
            encoding="utf-8"
        )

        self.assertIn(".connectable-overview.physical .overview-connection-line", css)
        self.assertIn(".connectable-overview.magnetic .overview-connection-line", css)
        self.assertIn(".connectable-overview.technical .overview-connection-line", css)
        self.assertIn("stroke-dasharray:0", css)
        self.assertIn("stroke-dasharray:2 8", css)

    def test_edge_proximity_activates_and_clears_outside_threshold(self):
        js = (ROOT / "static" / "js" / "control-center.js").read_text(
            encoding="utf-8"
        )
        rect_gap = re.search(
            r"function overviewRectGap\(a1,a2,b1,b2\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)
        edge_proximity = re.search(
            r"function overviewEdgeProximity\(dragRect,targetRect,side\)\{.*?\n\}",
            js,
            re.S,
        ).group(0)
        script = f"""
{rect_gap}
{edge_proximity}
const target = {{x:300,y:100,w:200,h:120}};
const near = {{x:506,y:112,w:180,h:110}};
const far = {{x:760,y:112,w:180,h:110}};
const above = {{x:310,y:-54,w:180,h:110}};
process.stdout.write(JSON.stringify({{
  rightNear: overviewEdgeProximity(near,target,"right") !== null,
  rightFar: overviewEdgeProximity(far,target,"right") === null,
  topNear: overviewEdgeProximity(above,target,"top") !== null
}}));
"""
        result = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["rightNear"])
        self.assertTrue(data["rightFar"])
        self.assertTrue(data["topNear"])


if __name__ == "__main__":
    unittest.main()


class OverviewRenderedCollisionTests(__import__("unittest").TestCase):
    def test_free_resize_can_use_trailing_gutter(self):
        from app.overview_config import _rects_overlap
        a = dict(x=0, y=0, w=1.75, h=1.3685009448559253)
        self.assertFalse(_rects_overlap(a, dict(x=0, y=1.27, w=1, h=1)))
        self.assertFalse(_rects_overlap(a, dict(x=1.66, y=0, w=1, h=1)))
        self.assertTrue(_rects_overlap(a, dict(x=0, y=1.20, w=1, h=1)))
        self.assertTrue(_rects_overlap(a, dict(x=1.60, y=0, w=1, h=1)))
