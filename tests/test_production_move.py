"""No network or real Docker access. Exercise the Git and shell install path."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from contextlib import nullcontext

from app import production_move as pm


class MoveTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root/"config.json"
        self.pid = "example"
        self.repo = "https://example.invalid/team/project"
        self.dest = self.root/"candidate"
        self.old = self.root/"old"
        self.old.mkdir()
        (self.old/".gitignore").write_text(".env\ndata/\n")
        (self.old/"compose.yml").write_text("services: {}\n")
        (self.old/".env").write_text("VALUE=private\n")
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=self.old,text=True).strip()
        git("init","-q","-b","main")
        git("remote","add","origin",self.repo)
        git("add",".")
        git("-c","user.name=PCC","-c","user.email=test@example.invalid","commit","-qm","fixture")
        self.commit=git("rev-parse","HEAD")
        targets, projects = [], []
        for tid,branch in [("test-qa","qa"),("prod-old","main")]:
            targets.append(dict(id=tid,environment="production" if branch=="main" else "test",
                                deployment_root="/deploy",runtime_root="/runtime"))
            projects.append(dict(id=self.pid,target_id=tid,branch=branch,repository=self.repo,
                deployment_path="/deploy/"+tid,runtime_path="/runtime/"+tid,
                compose_file="compose.yml",env_file=".env",persistence=["data"]))
        self.config.write_text(json.dumps(dict(schema_version=1,targets=targets,projects=projects)))
        self.initial=self.config.read_bytes()
        (self.root/"adoptions").mkdir()
        self.record=self.root/"adoptions/example--prod-old.json"
        self.record.write_text(json.dumps(dict(name="example",path=str(self.old),branch="main",
            lock=str(self.root/"old.lock"),compose="compose.yml",persistence=["data"])))
        self.req=dict(id=self.pid,host="next",current="prod-old",commit=self.commit,action="inspect")
        self.patch(patch.dict(os.environ,PCC_NATIVE_COORDINATION="1",PCC_DEPLOYER_CONFIG_FILE=str(self.config),PCC_DEPLOYER_STATE_ROOT=tmp.name))
        self.patch(patch.object(pm,"host_for",side_effect=lambda tid:{"ip":tid[5:]}))
        self.patch(patch.object(pm,"services",return_value={"git":dict(url="https://example.invalid",bindings={"next":"deploy","old":"previous"})}))
        env=dict(os.environ,GIT_CONFIG_COUNT="1",GIT_CONFIG_KEY_0="url."+str(self.old)+".insteadOf",GIT_CONFIG_VALUE_0=self.repo)
        self.patch(patch.object(pm,"git_session",return_value=nullcontext(env)))
        self.patch(patch.object(pm,"run",side_effect=self.remote))
        self.patch(patch.object(pm,"launch_remote_transaction",side_effect=self.launch))
        self.patch(patch.object(pm,"reconcile_adopted_operation",side_effect=lambda p,r,f:r))
        self.healthy=True

    def patch(self, obj):
        obj.start()
        self.addCleanup(obj.stop)

    def remote(self, host, cmd, timeout=15, input_text=None):
        if cmd.startswith("docker compose"):
            if "config --services" in cmd:
                return "web"
            return json.dumps({"Service":"web","State":"running","Health":"healthy" if self.healthy else "unhealthy"})
        if cmd.startswith("set -e; git"):
            return ""
        if cmd.startswith('printf'):
            return str(self.root)
        return self.shell(cmd,input_text)

    def shell(self,cmd,data):
        # Confine the host lock to the fixture and stub the Docker CLI.
        import shlex
        cmd=cmd.replace("/run/lock/",str(self.root)+"/")
        script="docker(){ return 0; }; export -f docker; "+cmd
        return subprocess.run(["bash","-c",script],text=True,input=data,capture_output=True,check=True).stdout.strip()

    def launch(self,host,lock,args,data,before_launch,script):
        import shlex
        before_launch("/var/tmp/pcc-deploy-"+"1"*32)
        result=self.shell(shlex.join(["bash","-c",script,*args]),data.decode())
        self.assertIn("PCC_DEPLOYED="+self.commit,result)
        path=self.root/"adoptions/example--prod-next.json"
        record=json.loads(path.read_text())
        record.pop("pending_operation")
        record["commit"]=self.commit
        path.write_text(json.dumps(record))

    def stage(self):
        return pm.move(dict(self.req,action="stage",confirmed=True,path=str(self.dest),env="VALUE=fresh"),True)

    def test_move_and_return(self):
        info=pm.move(self.req,False)
        self.assertEqual(info["keys"],["VALUE"])
        self.assertNotIn("private",str(info))
        self.assertEqual(self.stage()["state"],"running")
        self.assertEqual((self.dest/".env").read_text(),"VALUE=fresh")
        self.assertEqual(pm.move(self.req,True)["state"],"ready")
        self.assertEqual(self.initial,self.config.read_bytes())
        switch=dict(self.req,action="switch",confirmed=True,path=str(self.dest))
        self.healthy=False
        with self.assertRaises(pm.Blocked):
            pm.move(switch,True)
        self.assertEqual(self.initial,self.config.read_bytes())
        self.healthy=True
        self.assertEqual(pm.move(switch,True)["state"],"active")
        with self.assertRaises(pm.Blocked):
            pm.move(switch,True)
        rollback=dict(switch,current="prod-next",host="old",path=str(self.old))
        self.assertEqual(pm.move(rollback,True)["state"],"active")
        self.assertEqual([x["target_id"] for x in json.loads(self.config.read_text())["projects"]],["test-qa","prod-old"])
        self.assertTrue(self.dest.exists())

    def test_refusals(self):
        for changes in (dict(host="qa"),dict(host="old"),dict(action="switch"),
                        dict(action="switch",confirmed=True),dict(action="stage"),
                        dict(action="stage",confirmed=True,path=str(self.dest),env="VALUE=x")):
            with self.assertRaises(pm.Blocked):
                pm.move(dict(self.req,**changes),False)
        self.assertEqual(self.initial,self.config.read_bytes())
        self.assertFalse(self.dest.exists())

    def test_pending_and_drift(self):
        self.stage()
        dest=self.root/"adoptions/example--prod-next.json"
        record=json.loads(dest.read_text())
        dest.write_text(json.dumps(dict(record,pending_operation={"commit":self.commit})))
        self.assertEqual(pm.move(self.req,True)["state"],"running")
        dest.write_text(json.dumps(record))
        (self.dest/"compose.yml").write_text("modified")
        with self.assertRaises(subprocess.CalledProcessError):
            pm.move(dict(self.req,action="switch",confirmed=True,path=str(self.dest)),True)
        self.assertEqual(self.initial,self.config.read_bytes())

    def test_no_overwrite(self):
        self.dest.mkdir()
        with self.assertRaises(subprocess.CalledProcessError):
            self.stage()
        self.assertEqual(self.initial,self.config.read_bytes())
