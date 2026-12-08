"""Regression coverage for Docker lifecycle without real host mutations."""
import ast
import json
import os
import subprocess
import tempfile
import sys
from types import ModuleType
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]


def backend():
    # Load the actual functions without initializing the application's site.
    tree = ast.parse((ROOT / "app/main.py").read_text())
    names = {"component_health", "make_projects", "find_app",
             "standalone_container_action", "restart_compose_app",
             "docker_project_action", "docker_live_app_status", "docker_component_logs"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    scope = {"DOCKER_HOSTS": [{"ct": 120, "name": "fixture"}],
             "_legacy_docker_remote": Mock(return_value=""), "state": {"apps": []}}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "app/main.py", "exec"), scope)
    return scope


class AppLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.b = backend()
        self.host = self.b["DOCKER_HOSTS"][0]
        self.items = self.b["make_projects"](self.host, [
            {"name": "demo", "state": "running", "ports": "8081->80/tcp"},
            {"name": "demo-web", "state": "running", "labels": {
                "com.docker.compose.project": "demo",
                "com.docker.compose.service": "web",
                "com.docker.compose.project.working_dir": "/opt/demo"}},
        ])
        self.standalone = next(x for x in self.items if x["deployment_type"] == "standalone")
        self.compose = next(x for x in self.items if x["deployment_type"] == "compose")

    def test_collision_does_not_merge_or_resolve_ambiguous_name(self):
        self.assertEqual(len(self.items), 2)
        self.assertEqual(len({x["id"] for x in self.items}), 2)
        self.b["state"]["apps"] = self.items
        self.assertIsNone(self.b["find_app"](120, "demo"))
        for item in self.items:
            self.assertIs(self.b["find_app"](120, item["name"]), item)
            self.assertEqual(item["deployment_name"], "demo")
        self.assertEqual(self.standalone["components"][0]["name"], "demo")

    def test_standalone_actions_use_exact_container(self):
        for action in ("start", "stop", "restart"):
            if action == "restart":
                self.b["restart_compose_app"](self.standalone)
            else:
                self.b["docker_project_action"](self.standalone, action)
            command = self.b["_legacy_docker_remote"].call_args.args[1]
            self.assertIn("target=demo", command)
            self.assertIn("docker " + action + ' "$id"', command)
            self.assertIn("com.docker.compose.project", command)
        with self.assertRaises(RuntimeError):
            self.b["standalone_container_action"]({**self.standalone, "components": []}, "stop")

    def test_managed_actions_keep_original_deployment_name(self):
        self.host["managed_app_host"] = True
        remote_module = ModuleType("app.remote")
        remote = remote_module.run = Mock(return_value="")
        with patch.dict(sys.modules, {"app.remote": remote_module}):
            self.b["restart_compose_app"](self.compose)
            self.assertTrue(remote.call_args.args[1].endswith("compose-restart demo"))
            self.b["docker_project_action"](self.compose, "stop")
            self.assertTrue(remote.call_args.args[1].endswith("project-action demo stop"))
            self.b["restart_compose_app"](self.standalone)
            self.assertTrue(remote.call_args.args[1].endswith("container-action demo restart"))

    def test_logs_check_membership_and_capture_stderr(self):
        with self.assertRaises(RuntimeError):
            self.b["docker_component_logs"](self.standalone, "demo-web")
        self.host["managed_app_host"] = True
        remote_module = ModuleType("app.remote")
        remote = remote_module.run = Mock(return_value="")
        with patch.dict(sys.modules, {"app.remote": remote_module}):
            self.b["docker_component_logs"](self.standalone, "demo", 5000)
            self.assertTrue(remote.call_args.args[1].endswith("logs app demo 1000 2>&1"))

    def test_live_health_and_actual_published_port(self):
        self.b["_legacy_docker_remote"].return_value = json.dumps({
            "Name": "/demo", "State": {"Running": True, "Status": "running", "Health": {"Status": "unhealthy"}},
            "NetworkSettings": {"Ports": {"80/tcp": [{"HostPort": "8088"}], "53/udp": None}}
        })
        live = self.b["docker_live_app_status"](self.standalone)
        self.assertFalse(live["healthy"])
        self.assertEqual(live["components"][0]["ports"], "8088->80/tcp")


class WrapperTests(unittest.TestCase):
    def test_wrapper_only_mutates_verified_standalone(self):
        wrapper = ROOT / "app/assets/controlcenter-install"
        with tempfile.TemporaryDirectory() as tmp:
            docker = Path(tmp) / "docker"
            log = Path(tmp) / "calls"
            docker.write_text("""#!/bin/sh
case "$*" in
  *'{{.Id}}'*) printf '%064d\\n' 1 ;;
  *'{{.Name}}'*) printf '/%s\\n' "${TEST_NAME:-demo}" ;;
  *'com.docker.compose.project'*) printf '%s\\n' "${TEST_PROJECT:-}" ;;
  *) printf '%s\\n' "$*" >> "$TEST_LOG" ;;
esac
""")
            docker.chmod(0o755)
            env = {**os.environ, "PATH": tmp + ":" + os.environ["PATH"], "TEST_LOG": str(log)}
            for action in ("start", "stop", "restart"):
                result = subprocess.run(["sh", str(wrapper), "container-action", "demo", action], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            before = log.read_text()
            for extra, action in (({"TEST_PROJECT": "compose"}, "stop"), ({"TEST_NAME": "other"}, "stop"), ({}, "rm")):
                result = subprocess.run(["sh", str(wrapper), "container-action", "demo", action], env={**env, **extra}, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(log.read_text(), before)
            self.assertEqual(len(before.splitlines()), 3)
