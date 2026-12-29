"""Run the production script with an unprivileged deployer and stubbed Compose."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from app.first_production import installation_script


class RendererInstall(unittest.TestCase):
    def test_adopted_renderer_reuses_private_mount_on_deploy_and_rollback(self):
        from app.adopted_deploy import SCRIPT
        functions = SCRIPT[SCRIPT.index("prepare_runtime()"):SCRIPT.index("if dc config --quiet")]
        stub = r"""
set -eu
dc() {
    case "$*" in
        "config --format json") printf '%s' "$CONFIG" ;;
        "config --services") printf 'renderer\ncontrol-center\n' ;;
        *) echo "$*" >> calls ;;
    esac
}
git() { echo "$*" >> calls; }
stat() { echo "$META"; }
chown() { echo chown >> calls; return 1; }
chmod() { echo chmod >> calls; return 1; }
branch=main
old=abc
"""
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime = root / "data/renderer-run"
            runtime.mkdir(parents=True)
            mount = {"source": str(runtime), "target": "/run/renderer", "type": "bind"}
            config = json.dumps({"services": {"control-center": {}, "renderer": {"volumes": [mount]}}})

            def run(meta):
                return subprocess.run(["bash", "-c", stub + functions + "\nprepare_runtime && rollback"],
                                      cwd=root, env={**os.environ, "META": meta, "CONFIG": config},
                                      capture_output=True, text=True)

            for mode in ("700", "750"):
                result = run("65534:65534:" + mode)
                self.assertEqual(result.returncode, 0, result.stderr)
            calls = (root / "calls").read_text()
            self.assertEqual(calls.count("up -d"), 2)
            self.assertEqual(calls.count("exec -T renderer"), 2)
            self.assertNotIn("chown", calls)
            self.assertNotIn("chmod", calls)
            for meta in ("1000:1000:700", "65534:65534:777"):
                self.assertNotEqual(run(meta).returncode, 0)
            runtime.rmdir()
            runtime.symlink_to(root)
            self.assertNotEqual(run("65534:65534:700").returncode, 0)

    def exercise(self, root, project, preflight=False):
        script = installation_script(project)
        # Start immediately after the source checkout and environment setup.
        body = script[:script.index("set -eu")] + 'set -eu; name=demo; compose=compose.yml; commit=abc\n'
        body += script[script.index('docker compose -p'):]
        calls = root / "calls"
        stub = """docker() {
    printf '%s\\n' "${6}" >> calls
    if [ "$6" = run ]; then
        test -d data/renderer-run
        printf '%s' "${!#}" > init.py
    fi
}
"""
        subprocess.run(["bash","-c",stub+body],cwd=root,input="\n",text=True,
                       check=True,capture_output=True,env={**os.environ,"PCC_PREFLIGHT":str(int(preflight))})
        return calls.read_text().splitlines()

    def test_prepare_before_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(self.exercise(root,"proxmox-control-center"),["config","build","run","up"])
            code = (root/"init.py").read_text().replace('"/run/renderer"',repr(str(root/"data/renderer-run")))
            with patch.object(os,"fchown") as owner:
                exec(code,{})
                owner.assert_called_once_with(unittest.mock.ANY,65534,65534)
                self.assertEqual((root/"data/renderer-run").stat().st_mode & 0o777,0o700)
                (root/"data/renderer-run/keep").touch()
                with self.assertRaises(SystemExit):
                    exec(code,{})
                self.assertEqual(owner.call_count,1)

    def test_preflight_and_other_apps(self):
        for project,preflight,expected in [("example",False,["config","up"]),
                                           ("proxmox-control-center",True,["config"])]:
            with tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(self.exercise(Path(tmp),project,preflight),expected)
                self.assertFalse((Path(tmp)/"data").exists())
