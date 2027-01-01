"""Synthetic-data P0 security regression tests for the public stdio MCP core."""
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


class SecurityP0(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, AI_MEMORY_HOME=tmp.name, PYTHONUTF8="1")
        self.store = Store(self.root)
        self.config = self.root / "Config" / "settings.json"
        self.processes = []

    def config_set(self, read, archive=()):
        # Replace atomically, consistent with CLI's config update semantics.
        tmp = self.config.with_suffix(".security-fixture")
        tmp.write_text(json.dumps({"mcp_allowed_projects": list(read),
                                   "mcp_archive_projects": list(archive)}), encoding="utf-8")
        tmp.replace(self.config)

    def cli(self, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, "-B", str(HERE / "memory_cli.py"), *args],
            env=self.env, timeout=15))

    def start_server(self):
        p = subprocess.Popen([sys.executable, "-B", str(HERE / "server.py")],
                             env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8")
        replies = queue.Queue()
        def pump():
            for line in p.stdout:
                replies.put(line)
            replies.put(None)
        thread = threading.Thread(target=pump, daemon=True)
        thread.start()
        self.addCleanup(self.close_server, p, thread)
        self.proc, self.replies, self.next_id = p, replies, 0
        self.request("initialize", {"protocolVersion": "2025-11-25",
                                    "capabilities": {},
                                    "clientInfo": {"name": "synthetic-security", "version": "1"}})
        self.send_raw(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}), False)
        return p

    @staticmethod
    def close_server(p, thread):
        if p.stdin and not p.stdin.closed:
            p.stdin.close()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
        thread.join(timeout=3)
        p.stdout.close()
        p.stderr.close()

    def send_raw(self, raw, read=True):
        self.proc.stdin.write(raw + "\n")
        self.proc.stdin.flush()
        if read:
            reply = self.replies.get(timeout=10)
            self.assertIsNotNone(reply, "server exited before producing a response")
            return json.loads(reply)

    def request(self, method, params):
        self.next_id += 1
        reply = self.send_raw(json.dumps({"jsonrpc": "2.0", "method": method,
                                          "params": params, "id": self.next_id}))
        self.assertEqual(reply["id"], self.next_id)
        return reply

    def call(self, name, args):
        return self.request("tools/call", {"name": name, "arguments": args})

    def success(self, name, **args):
        reply = self.call(name, args)["result"]
        self.assertFalse(reply.get("isError", False))
        return json.loads(reply["content"][0]["text"])

    def denied(self, name, **args):
        reply = self.call(name, args)["result"]
        self.assertTrue(reply.get("isError", False))
        self.assertNotIn("PRIVATE_FIXTURE", json.dumps(reply))

    def test_default_deny_explicit_allow_is_project_scoped(self):
        private = self.store.save("private", "working", "PRIVATE_FIXTURE", "private marker 391")["id"]
        public = self.store.save("demo", "working", "Public", "public marker 391")["id"]
        self.start_server()
        self.denied("memory_status", project="demo")
        self.config_set(["demo"])
        self.assertEqual(self.success("memory_status", project="demo")["active_records"], 1)
        self.assertEqual([x["id"] for x in self.success("memory_search", project="demo",
                         query="marker")["hits"]], [public])
        self.assertEqual([x["id"] for x in self.success("project_context", project="demo",
                         query="marker")["recent"]], [public])
        # Every method explicitly denied when targeting another project.
        probes = {"memory_read": {"id": private, "version": 1},
                  "memory_search": {"query": "PRIVATE_FIXTURE"},
                  "memory_status": {}, "project_context": {},
                  "memory_save": {"kind": "working", "title": "Synthetic", "body": "added"},
                  "session_summary": {"title": "Synthetic", "summary": "added"},
                  "memory_update": {"id": private, "title": "Synthetic", "body": "changed",
                                    "expected_version": 1},
                  "memory_delete": {"id": private, "expected_version": 1, "confirmed": True}}
        for name, args in probes.items():
            with self.subTest(name=name):
                self.denied(name, project="private", **args)
        # A guessed ID from a different project cannot be used with an allowed project.
        self.config_set(["demo"], ["demo"])
        for name in ("memory_read", "memory_update", "memory_delete"):
            with self.subTest(guessed_id=name):
                self.denied(name, project="demo", **probes[name])
        self.assertEqual(self.store.read("private", private)["version"], 1)
        self.assertEqual(self.store.read("private", private)["title"], "PRIVATE_FIXTURE")

    def test_revocation_reaches_already_initialized_session(self):
        self.cli("allow-mcp", "demo", "--confirm-model-access", "--allow-archive")
        self.start_server()
        id_ = self.success("memory_save", project="demo", kind="working",
                           title="Synthetic", body="visible before revocation")["id"]
        self.assertEqual(self.success("memory_read", project="demo", id=id_)["version"], 1)
        self.cli("deny-mcp", "demo")
        self.denied("memory_read", project="demo", id=id_)
        self.denied("memory_update", project="demo", id=id_, expected_version=1,
                    title="Synthetic", body="must not change")
        self.denied("memory_delete", project="demo", id=id_, expected_version=1, confirmed=True)
        self.assertEqual(self.store.read("demo", id_)["version"], 1)
        self.assertEqual(self.success("memory_status")["service"], "ready")
        self.cli("allow-mcp", "demo", "--confirm-model-access")
        self.assertEqual(self.success("memory_read", project="demo", id=id_)["body"],
                         "visible before revocation")
        self.denied("memory_delete", project="demo", id=id_, expected_version=1, confirmed=True)

    def test_archive_has_additional_gate_and_cannot_modify_documents(self):
        self.config_set(["demo"])
        self.start_server()
        id_ = self.success("memory_save", project="demo", kind="working",
                           title="Synthetic", body="keep")["id"]
        self.denied("memory_delete", project="demo", id=id_, expected_version=1, confirmed=True)
        self.config_set(["demo"], ["demo"])
        self.denied("memory_delete", project="demo", id=id_, expected_version=1, confirmed=False)
        self.assertTrue(self.success("memory_delete", project="demo", id=id_,
                                     expected_version=1, confirmed=True)["archived"])
        self.denied("memory_read", project="demo", id=id_)
        path = self.root / "Documents" / "fixture.txt"
        path.write_text("indexed content for fixture", encoding="utf-8")
        self.store.index("demo", path.name)
        did = self.success("memory_search", project="demo", query="indexed")["hits"][0]["id"]
        self.denied("memory_update", project="demo", id=did, expected_version=1,
                    title="Synthetic", body="must not change")
        self.denied("memory_delete", project="demo", id=did, expected_version=1, confirmed=True)
        self.denied("memory_save", project="demo", kind="document",
                    title="not authorized", body="no")
        self.assertEqual(self.success("memory_read", project="demo", id=did)["body"],
                         "indexed content for fixture")

    def test_source_path_constraints(self):
        docs = self.root / "Documents"
        outside = self.root / "outside.txt"
        outside.write_text("PRIVATE_FIXTURE outside", encoding="utf-8")
        inside = docs / "fixture.txt"
        inside.write_text("inside fixture", encoding="utf-8")
        (docs / ".hidden.txt").write_text("PRIVATE_FIXTURE hidden", encoding="utf-8")
        for invalid in ("../outside.txt", str(outside), ".hidden.txt",
                        "nested/../fixture.txt", str(inside)):
            with self.subTest(path=invalid), self.assertRaises((ValueError, OSError)):
                self.store.index("demo", invalid)
        try:
            (docs / "outside-link.txt").symlink_to(outside)
            (docs / "inside-link.txt").symlink_to(inside)
            (docs / "link-dir").symlink_to(self.root, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("symlink creation unavailable")
        for invalid in ("outside-link.txt", "inside-link.txt", "link-dir/outside.txt"):
            with self.subTest(path=invalid), self.assertRaises((ValueError, OSError)):
                self.store.index("demo", invalid)
        self.assertEqual(self.store.search("demo", "PRIVATE_FIXTURE")["hits"], [])
        self.assertFalse(self.store.index("demo", "fixture.txt")["unchanged"])

    def test_transport_allowlist_unknown_commands_and_type_errors(self):
        self.config_set(["demo"])
        self.start_server()
        offered = self.request("tools/list", {})["result"]["tools"]
        self.assertEqual(set(x["name"] for x in offered),
                         {"memory_save", "memory_search", "memory_read", "memory_update",
                          "memory_delete", "project_context", "session_summary", "memory_status"})
        self.assertTrue(all(x["inputSchema"]["additionalProperties"] is False for x in offered))
        for tool in ("shell", "index", "unindex", "backup", "reembed", "allow_mcp", "read_file"):
            self.assertEqual(self.call(tool, {})["error"]["code"], -32602)
        for method in ("commands/execute", "resources/read", "files/read"):
            self.assertEqual(self.request(method, {})["error"]["code"], -32601)
        self.denied("memory_read", project="demo", id="x", version=True)
        self.denied("memory_search", project="demo", query="x", limit=False)
        self.denied("memory_search", project="demo", query="x", limit=31)
        self.denied("memory_save", project="demo", kind="working", title="x",
                    body="fixture", extra="not allowed")
        self.assertEqual(self.success("memory_status")["service"], "ready")

    def test_default_context_is_bounded_and_search_does_not_expose_body(self):
        self.config_set(["demo"])
        self.start_server()
        body = "start " + ("fixture " * 1600) + "TAIL_FIXTURE"
        id_ = self.success("memory_save", project="demo", kind="working",
                           title="Synthetic", body=body)["id"]
        recent = self.success("project_context", project="demo", limit=1)["recent"][0]
        self.assertEqual(len(recent["summary"]), 1200)
        self.assertNotIn("TAIL_FIXTURE", recent["summary"])
        match = self.success("memory_search", project="demo", query="fixture", limit=1)["hits"][0]
        self.assertNotIn("body", match)
        self.assertNotIn("summary", match)
        # v0.1.0 explicitly provides a complete selected record, not a byte-limited excerpt.
        self.assertEqual(self.success("memory_read", project="demo", id=id_)["body"], body)

    def test_invalid_live_config_fail_closed_and_recovers(self):
        self.config_set(["demo"])
        self.start_server()
        id_ = self.success("memory_save", project="demo", kind="working",
                           title="Synthetic", body="fixture")["id"]
        for malformed in ('{"mcp_allowed_projects":', '{"mcp_allowed_projects":"demo"}', "null"):
            self.config.write_text(malformed, encoding="utf-8")
            self.denied("memory_read", project="demo", id=id_)
        self.config_set(["demo"])
        self.assertEqual(self.success("memory_read", project="demo", id=id_)["body"], "fixture")

    def test_deep_json_frame_rejected_without_aborting_session(self):
        self.start_server()
        # Under transport byte limit, over Python's JSON recursion limit. No real data.
        payload = '{"jsonrpc":"2.0","id":999,"method":"ping","params":' + '['*20000 + '0' + ']'*20000 + '}'
        reply = self.send_raw(payload)
        self.assertIn(reply["error"]["code"], (-32700, -32602))
        self.assertEqual(self.success("memory_status")["service"], "ready")

    def test_deep_live_config_fails_closed_without_aborting_session(self):
        self.config_set(["demo"])
        self.start_server()
        id_ = self.success("memory_save", project="demo", kind="working",
                           title="Synthetic", body="fixture")["id"]
        self.config.write_text('{"mcp_allowed_projects":' + '['*20000 + '0' + ']'*20000 + '}', encoding="utf-8")
        self.denied("memory_read", project="demo", id=id_)
        self.assertEqual(self.success("memory_status")["service"], "ready")
        self.config_set(["demo"])
        self.assertEqual(self.success("memory_read", project="demo", id=id_)["body"], "fixture")


if __name__ == "__main__":
    unittest.main()
