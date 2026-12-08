"""Read-only multi-node storage regression tests using real collection functions."""
import ast
import asyncio
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, AsyncMock

ROOT = Path(__file__).resolve().parents[1]


def backend():
    tree = ast.parse((ROOT / "app/main.py").read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.AsyncFunctionDef)
             and node.name in {"_storage_nodes", "_storage_for_node"}]
    scope = {"asyncio": asyncio, "json": json}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "app/main.py", "exec"), scope)
    return scope


class StorageMultinodeTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_node_inventory_and_ssh_isolation(self):
        scope = backend()
        calls = []
        def ssh(command, timeout):
            calls.append(command)
            if command == "hostname -s":
                return "lab-a"
            if command.startswith("lsblk"):
                return json.dumps({"blockdevices": [{"path": "/dev/sda", "type": "disk",
                    "mountpoints": ["/"], "size": 100}]})
            raise RuntimeError("Optional command unavailable")
        async def api(path):
            if path == "/nodes":
                return [{"node": "lab-b"}, {"node": "lab-a"}]
            if path.endswith("/disks/list"):
                return [{"devpath": "/dev/sda", "size": 100}]
            if path.endswith("/disks/zfs"):
                return [{"name": "tank", "size": 100, "alloc": 50}]
            if path.endswith("/storage"):
                return [{"storage": "local", "total": 100, "used": 50}]
            if path.endswith("/qemu"):
                return []
            return {}
        scope.update(pve_get=api, _pve_network_command=ssh)
        result = await scope["_storage_nodes"]({"available": True})
        self.assertEqual(result["nodes"], ["lab-a", "lab-b"])
        self.assertIsNone(result["node"])
        self.assertEqual([d["node"] for d in result["disks"]], ["lab-a", "lab-b"])
        self.assertEqual([p["node"] for p in result["pools"]], ["lab-a", "lab-b"])
        self.assertEqual([s["node"] for s in result["storages"]], ["lab-a", "lab-b"])
        self.assertEqual(result["disks"][0]["role"], "Sistema Proxmox")
        self.assertNotIn("role", result["disks"][1])
        self.assertEqual(sum(cmd.startswith("lsblk") for cmd in calls), 1)
        self.assertIn("topology_error", result["node_errors"]["lab-b"])

    async def test_partial_node_failure_and_single_arbitrary_node(self):
        scope = backend()
        async def api(path):
            if path == "/nodes":
                return [{"node": "alpha"}, {"node": "offline"}]
            if path.startswith("/nodes/offline/"):
                raise RuntimeError("offline")
            if path.endswith("/disks/list"):
                return [{"devpath": "/dev/sda"}]
            return []
        scope.update(pve_get=api, _pve_network_command=Mock(side_effect=RuntimeError("SSH disabled")))
        result = await scope["_storage_nodes"]({"available": True})
        self.assertEqual([d["node"] for d in result["disks"]], ["alpha"])
        self.assertIn("disk_error", result["node_errors"]["offline"])
        scope["pve_get"] = AsyncMock(side_effect=lambda path: [{"node": "custom-node"}] if path == "/nodes" else [])
        result = await scope["_storage_nodes"]({"available": True})
        self.assertEqual(result["node"], "custom-node")

    async def test_failed_discovery_never_guesses_a_node(self):
        scope = backend()
        api = AsyncMock(side_effect=RuntimeError("API failed"))
        scope.update(pve_get=api, _pve_network_command=Mock())
        result = await scope["_storage_nodes"]({"available": True})
        self.assertEqual(result["nodes"], [])
        self.assertEqual(result["disk_error"], "API failed")
        api.assert_awaited_once_with("/nodes")


class WidgetMultinodeTests(unittest.TestCase):
    def test_widget_ids_and_legacy_aliases(self):
        from app.overview_widgets import disk_widget_rows, module_widget_rows
        data = {"disks": [{"node": node, "devpath": "/dev/sda", "serial": "same",
                            "temperature": 30, "health": "PASSED"} for node in ("a", "b")],
                "pools": [{"node": node, "name": "tank", "health": "ONLINE", "usage": 50}
                          for node in ("a", "b")]}
        rows = disk_widget_rows({"provider": "disks.temperature", "selection": ["same"]}, data)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({r["id"] for r in rows}), 2)
        selected = disk_widget_rows({"provider": "disks.health", "selection": [rows[0]["id"]]}, data)
        self.assertEqual(len(selected), 1)
        for provider in ("overview.capacity", "overview.zfs"):
            rows = module_widget_rows({"provider": provider, "selection": ["Proxmox/tank"]}, data)
            self.assertEqual(len(rows), 2)
            self.assertEqual(len({r["id"] for r in rows}), 2)

    def test_partial_error_rows(self):
        from app.overview_widgets import disk_widget_rows
        rows = disk_widget_rows({"provider": "disks.health"}, {"node_errors": {"offline": {"disk_error": "failed"}}})
        self.assertEqual(rows[0]["id"], "Proxmox/offline/error")
