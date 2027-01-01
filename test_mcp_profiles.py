"""Synthetic local MCP access profile tests (no external services or real files)."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import unittest

from store import Store

HERE = Path(__file__).resolve().parent


class Session:
    def __init__(self, owner, profile=None, client_name="untrusted", init_extra=None):
        args=[sys.executable, "-B", str(HERE/"server.py")]
        if profile is not None:
            args+=["--profile",profile]
        self.proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,text=True,encoding="utf-8",env=owner.env)
        self.replies=queue.Queue()
        self.id=0
        self.reader=threading.Thread(target=self.pump,daemon=True)
        self.reader.start()
        owner.addCleanup(self.close)
        params={"protocolVersion":"2025-11-25","capabilities":{},
                "clientInfo":{"name":client_name,"version":"1"}}
        params.update(init_extra or {})
        response=self.request("initialize",params)
        owner.assertIn("result",response)
        self.send({"method":"notifications/initialized"},False)

    def pump(self):
        for line in self.proc.stdout:
            self.replies.put(line)
        self.replies.put(None)

    def send(self,message,reply=True):
        self.proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**message))+"\n")
        self.proc.stdin.flush()
        if reply:
            line=self.replies.get(timeout=10)
            if line is None:
                raise RuntimeError("MCP exited before replying")
            return json.loads(line)

    def request(self,method,params):
        self.id+=1
        response=self.send({"id":self.id,"method":method,"params":params})
        if response["id"]!=self.id:
            raise RuntimeError("unexpected response ID")
        return response

    def call(self,name,**arguments):
        return self.request("tools/call",{"name":name,"arguments":arguments})["result"]

    def close(self):
        p=self.proc
        if p.stdin and not p.stdin.closed:
            p.stdin.close()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
        self.reader.join(timeout=3)
        p.stdout.close()
        p.stderr.close()


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=Store(self.root)
        self.config=self.root/"Config"/"settings.json"
        self.env=dict(os.environ,AI_MEMORY_HOME=tmp.name,AI_MEMORY_PROFILE="writer",PYTHONUTF8="1")

    def cli(self,*args,ok=True):
        p=subprocess.run([sys.executable,"-B",str(HERE/"memory_cli.py"),*args],
            env=self.env,text=True,encoding="utf-8",capture_output=True,timeout=10)
        if ok:
            self.assertEqual(p.returncode,0,p.stderr)
            return json.loads(p.stdout)
        self.assertNotEqual(p.returncode,0,p.stdout)
        return p

    def profile(self,name,*args):
        return self.cli("profile-set",name,*args,"--confirm-model-access")

    def allow(self,name,read=(),write=(),archive=()):
        args=[]
        for option,values in (("--read",read),("--write",write),("--archive",archive)):
            for val in values:
                args.extend((option,val))
        return self.profile(name,*args)

    def obj(self,result):
        self.assertFalse(result.get("isError",False),result)
        return json.loads(result["content"][0]["text"])

    def denied(self,result):
        self.assertTrue(result.get("isError",False),result)
        self.assertNotIn("PRIVATE_FIXTURE",json.dumps(result))

    def status(self,session,project):
        return session.call("memory_status",project=project)

    def startup_fails(self,profile):
        command=[sys.executable,"-B",str(HERE/"server.py"),"--profile",profile]
        p=subprocess.run(command,input="",env=self.env,text=True,encoding="utf-8",
                         capture_output=True,timeout=10)
        self.assertNotEqual(p.returncode,0)
        self.assertEqual(p.stdout,"")
        self.assertNotIn("PRIVATE_FIXTURE",p.stderr)

    def test_default_deny_missing_profile(self):
        s=Session(self)
        self.denied(self.status(s,"demo"))
        self.startup_fails("not-approved")
        self.startup_fails("invalid/name")

    def test_distinct_capabilities_and_projects(self):
        id_=self.db.save("demo","working","Seed","initial demo")["id"]
        private=self.db.save("private","working","PRIVATE_FIXTURE","private")["id"]
        self.allow("reader",read=["demo"])
        self.allow("writer",read=["demo"],write=["demo"])
        self.allow("archivist",read=["demo"],archive=["demo"])
        reader=Session(self,"reader",client_name="writer")
        writer=Session(self,"writer")
        archivist=Session(self,"archivist")
        for s in (reader,writer,archivist):
            self.assertEqual(self.obj(s.call("memory_read",project="demo",id=id_))["body"],"initial demo")
            self.assertEqual(len(self.obj(s.call("memory_search",project="demo",query="initial",
                semantic=False))["hits"]),1)
            self.obj(s.call("project_context",project="demo"))
            self.denied(self.status(s,"private"))
            self.denied(s.call("memory_read",project="demo",id=private))
        for s in (reader,archivist):
            self.denied(s.call("memory_save",project="demo",kind="working",title="x",body="no"))
            self.denied(s.call("memory_update",project="demo",id=id_,expected_version=1,title="x",body="no"))
            self.denied(s.call("session_summary",project="demo",title="x",summary="no"))
        self.obj(writer.call("session_summary",project="demo",title="x",summary="write ok"))
        self.obj(writer.call("memory_save",project="demo",kind="working",title="x",body="new note"))
        self.assertEqual(self.obj(writer.call("memory_update",project="demo",id=id_,expected_version=1,
            title="Seed",body="updated"))["version"],2)
        for s in (reader,writer):
            self.denied(s.call("memory_delete",project="demo",id=id_,expected_version=2,confirmed=True))
        self.denied(archivist.call("memory_delete",project="demo",id=id_,expected_version=2,confirmed=False))
        self.assertTrue(self.obj(archivist.call("memory_delete",project="demo",id=id_,
                                               expected_version=2,confirmed=True))["archived"])

    def test_no_profile_no_fallback_and_model_identity_cannot_select(self):
        self.allow("writer",read=["demo"],write=["demo"])
        self.allow("reader",read=["demo"])
        no_profile=Session(self,client_name="writer",init_extra={"profile":"writer"})
        self.denied(self.status(no_profile,"demo"))
        reader=Session(self,"reader",client_name="writer",init_extra={"profile":"writer"})
        # Also try injecting profile into a tool's arguments or the call envelope.
        self.denied(reader.call("memory_save",project="demo",kind="working",title="x",body="no",
                                profile="writer"))
        r=reader.request("tools/call",{"name":"memory_save","profile":"writer",
            "arguments":{"project":"demo","kind":"working","title":"x","body":"no"}})["result"]
        self.denied(r)
        self.assertEqual(self.obj(self.status(reader,"demo"))["active_records"],0)
        self.startup_fails("missing")

    def test_profile_live_reconfiguration_and_revoke_no_legacy_fallback(self):
        self.allow("writer",read=["demo"],write=["demo"])
        s=Session(self,"writer")
        id_=self.obj(s.call("memory_save",project="demo",kind="working",title="Seed",body="ok"))["id"]
        self.allow("writer",read=["demo"])
        self.obj(s.call("memory_read",project="demo",id=id_))
        self.denied(s.call("memory_update",project="demo",id=id_,expected_version=1,title="x",body="no"))
        self.cli("profile-revoke","writer")
        self.denied(s.call("memory_read",project="demo",id=id_))
        self.startup_fails("writer")
        listed=self.cli("profile-list")
        self.assertEqual(listed["mode"],"profiles")
        self.assertEqual(listed["profiles"],{})
        # Even if the owner subsequently restores a legacy config, selected profile
        # must not inherit broader grants.
        self.config.write_text('{"mcp_allowed_projects":["demo"]}',encoding="utf-8")
        self.denied(s.call("memory_read",project="demo",id=id_))
        self.assertEqual(self.obj(s.call("memory_status"))["service"],"ready")

    def test_explicit_migration_keeps_legacy_until_confirmed(self):
        self.cli("allow-mcp","demo","--confirm-model-access","--allow-archive")
        old=Session(self)
        self.obj(old.call("memory_save",project="demo",kind="working",title="Seed",body="legacy permitted"))
        before=self.config.read_bytes()
        self.cli("profile-set","reader","--read","demo","--confirm-model-access",ok=False)
        self.assertEqual(self.config.read_bytes(),before)
        self.cli("profile-set","reader","--read","demo","--migrate-legacy",ok=False)
        self.assertEqual(self.config.read_bytes(),before)
        self.cli("profile-set","reader","--read","demo","--migrate-legacy","--confirm-model-access")
        cfg=json.loads(self.config.read_text(encoding="utf-8"))
        self.assertFalse(cfg.get("mcp_allowed_projects"))
        self.assertFalse(cfg.get("mcp_archive_projects"))
        self.denied(self.status(old,"demo"))
        new=Session(self,"reader")
        self.assertEqual(self.obj(self.status(new,"demo"))["active_records"],1)
        self.cli("allow-mcp","demo","--confirm-model-access",ok=False)
        self.cli("deny-mcp","demo",ok=False)
        self.obj(self.status(new,"demo"))

    def test_validation_invalid_live_and_startup_fails_closed(self):
        self.allow("reader",read=["demo"])
        s=Session(self,"reader")
        self.obj(self.status(s,"demo"))
        good=self.config.read_text(encoding="utf-8")
        profile={"read_projects":["demo"],"write_projects":[],"archive_projects":[]}
        bad=[
            {"mcp_profiles":None},
            {"mcp_profiles":{"reader":"PRIVATE_FIXTURE"}},
            {"mcp_profiles":{"invalid/name":profile}},
            {"mcp_profiles":{"reader":{"read_projects":["demo"]}}},
            {"mcp_profiles":{"reader":dict(profile,unknown="PRIVATE_FIXTURE")}},
            {"mcp_profiles":{"reader":dict(profile,read_projects="demo")}},
            {"mcp_profiles":{"reader":dict(profile,read_projects=["demo","demo"])}},
            {"mcp_profiles":{"reader":dict(profile,write_projects=["private"])}},
            {"mcp_profiles":{"reader":dict(profile,archive_projects=["private"])}},
            {"mcp_profiles":{"reader":profile},"mcp_allowed_projects":["demo"]},
            {"mcp_profiles":{"reader":profile},"mcp_archive_projects":["demo"]},
        ]
        for malformed in bad:
            self.config.write_text(json.dumps(malformed),encoding="utf-8")
            self.denied(self.status(s,"demo"))
            self.startup_fails("reader")
        # Duplicate keys must not silently overwrite an earlier restriction.
        self.config.write_text('{"mcp_profiles":{"reader":'+json.dumps(profile)+
                               ',"reader":'+json.dumps(profile)+'}}',encoding="utf-8")
        self.denied(self.status(s,"demo"))
        self.startup_fails("reader")
        self.config.write_text(good,encoding="utf-8")
        self.obj(self.status(s,"demo"))

    def test_failed_profile_set_leaves_permissions_unchanged(self):
        self.allow("reader",read=["demo"])
        before=self.config.read_bytes()
        self.cli("profile-set","reader","--read","demo","--write","private",
                 "--confirm-model-access",ok=False)
        self.cli("profile-set","new","--archive","demo","--confirm-model-access",ok=False)
        self.cli("profile-set","invalid/name","--read","demo","--confirm-model-access",ok=False)
        self.cli("profile-revoke","not-found",ok=False)
        self.assertEqual(self.config.read_bytes(),before)
        self.assertFalse(self.config.with_suffix(".new").exists())
        self.obj(self.status(Session(self,"reader"),"demo"))


    def test_per_project_write_and_archive_subsets_do_not_cross(self):
        demo=self.db.save("demo","working","Demo","demo fixture")["id"]
        other=self.db.save("other","working","Other","other fixture")["id"]
        self.allow("matrix",read=["demo","other"],write=["demo"],archive=["other"])
        s=Session(self,"matrix")
        self.obj(s.call("memory_read",project="demo",id=demo))
        self.obj(s.call("memory_read",project="other",id=other))
        self.obj(s.call("memory_save",project="demo",kind="working",title="x",body="yes"))
        self.denied(s.call("memory_save",project="other",kind="working",title="x",body="no"))
        self.denied(s.call("memory_delete",project="demo",id=demo,expected_version=1,confirmed=True))
        self.assertTrue(self.obj(s.call("memory_delete",project="other",id=other,
                                         expected_version=1,confirmed=True))["archived"])
        self.assertEqual(self.db.read("demo",demo)["body"],"demo fixture")
        for cmd in ("profile-set","profile-revoke","profile-list","allow-mcp"):
            self.assertEqual(s.request("tools/call",{"name":cmd,"arguments":{}})["error"]["code"], -32602)

    def test_settings_writer_uses_latest_config_and_respects_exclusive_lock(self):
        from argparse import Namespace
        from memory_cli import change_settings, change_profile
        self.allow("writer",read=["demo"],write=["demo"])
        stale=Store(self.root)
        self.cli("profile-revoke","writer")
        args=Namespace(cmd="profile-set",profile="reader",migrate_legacy=False,
                        read=["demo"],write=[],archive=[])
        change_settings(stale,lambda cfg:change_profile(cfg,args))
        self.assertEqual(set(self.cli("profile-list")["profiles"]),{"reader"})
        self.startup_fails("writer")
        previous=self.config.read_bytes()
        lock=self.config.with_suffix(".new")
        lock.write_text("synthetic busy owner",encoding="utf-8")
        self.cli("profile-set","reader","--read","demo","--write","demo",
                 "--confirm-model-access",ok=False)
        self.assertEqual(self.config.read_bytes(),previous)
        self.assertEqual(lock.read_text(encoding="utf-8"),"synthetic busy owner")


if __name__=="__main__":
    unittest.main()
