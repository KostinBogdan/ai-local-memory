import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from store import Store

HERE = Path(__file__).resolve().parent


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, AI_MEMORY_HOME=tmp.name)

    def cli(self, *args):
        return json.loads(subprocess.check_output(
            [sys.executable, "-B", str(HERE / "memory_cli.py"), *args],
            env=self.env, timeout=15))

    def exchange(self, *messages):
        data = "".join(json.dumps(dict(jsonrpc="2.0", **msg)) + "\n" for msg in messages)
        proc = subprocess.run(
            [sys.executable, "-B", str(HERE / "server.py")], env=self.env,
            input=data.encode(), capture_output=True, timeout=15, check=True)
        self.assertEqual(proc.stderr, b"")
        replies = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [m["id"] for m in messages if "id" in m])
        return replies

    @staticmethod
    def client():
        return dict(protocolVersion="2025-11-25", capabilities={},
                    clientInfo=dict(name="fixture", version="1"))

    def test_invalid_initialize_keeps_session_closed(self):
        valid = self.client()
        bad = [{}, None, []]
        for key in valid:
            bad.append({k: v for k, v in valid.items() if k != key})
        bad.extend(dict(valid, protocolVersion=v) for v in (False, "", " ", []))
        bad.extend(dict(valid, capabilities=v) for v in (None, [], "tools"))
        bad.extend(dict(valid, clientInfo=v) for v in (
            None, [], {}, {"name": "test"}, {"version": "1"},
            {"name": 1, "version": "1"}, {"name": "test", "version": False}))
        requests = [dict(id="missing", method="initialize")]
        requests.extend(dict(id=i, method="initialize", params=p) for i, p in enumerate(bad))
        ready = dict(method="notifications/initialized")
        replies = self.exchange(
            *requests, ready, dict(id="closed", method="tools/list"),
            dict(id="retry", method="initialize", params=valid),
            dict(id="waiting", method="tools/list"), ready, dict(id="ready", method="tools/list"))
        for reply in replies[:-4]:
            with self.subTest(request_id=reply["id"]):
                self.assertNotIn("result", reply)
                self.assertEqual(reply["error"]["code"], -32602)
        self.assertEqual(replies[-4]["error"]["code"], -32002)
        self.assertEqual(replies[-3]["result"]["protocolVersion"], valid["protocolVersion"])
        self.assertEqual(replies[-2]["error"]["code"], -32002)
        self.assertEqual(len(replies[-1]["result"]["tools"]), 8)

    def test_version_negotiation(self):
        for offered, expected in [("2099-01-01", "2025-11-25"), ("2025-06-18", "2025-06-18")]:
            with self.subTest(offered=offered):
                reply, = self.exchange(dict(id=1, method="initialize",
                                            params=dict(self.client(), protocolVersion=offered)))
                self.assertEqual(reply["result"]["protocolVersion"], expected)

    def test_tool_protocol_errors_and_execution_errors(self):
        invalid = [{"name": "missing_tool"}, {}, {"name": []},
                   {"name": "memory_status", "arguments": []}]
        replies = self.exchange(
            dict(id=0, method="initialize", params=self.client()),
            dict(method="notifications/initialized"),
            *(dict(id=i, method="tools/call", params=p) for i, p in enumerate(invalid, 1)),
            dict(id="denied", method="tools/call",
                 params=dict(name="memory_status", arguments=dict(project="denied"))),
            dict(id="ok", method="tools/call", params=dict(name="memory_status")))
        for reply in replies[1:-2]:
            with self.subTest(request_id=reply["id"]):
                self.assertNotIn("result", reply)
                self.assertEqual(reply["error"]["code"], -32602)
        self.assertTrue(replies[-2]["result"]["isError"])
        self.assertEqual(json.loads(replies[-1]["result"]["content"][0]["text"])["service"], "ready")

    def test_bad_config_startup_is_private(self):
        config = self.root / "Config" / "settings.json"
        config.parent.mkdir()
        for raw in (b'{"fixture_marker":', b'\xff', b'{"mcp_allowed_projects":"fixture_marker"}'):
            with self.subTest(raw=raw):
                config.write_bytes(raw)
                proc = subprocess.run(
                    [sys.executable, "-B", str(HERE / "server.py")], env=self.env,
                    input=b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n',
                    capture_output=True, timeout=15)
                self.assertNotEqual(proc.returncode, 0)
                self.assertEqual(proc.stdout, b"")
                self.assertEqual(proc.stderr.strip(), b"Cannot start memory server. Check local settings and storage.")
                self.assertFalse((self.root / "Memory" / "memory.sqlite3").exists())

    def test_permissions(self):
        db = Store(self.root)
        for key in ("mcp_allowed_projects", "mcp_archive_projects"):
            (self.root / "Config/settings.json").write_text(
                json.dumps({key: "demo-long"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                db.permissions()

    def test_protocol(self):
        self.assertEqual(self.cli("init")["active_records"], 0)
        self.cli("allow-mcp", "demo", "--confirm-model-access", "--allow-archive")
        proc = subprocess.Popen([sys.executable, "-B", str(HERE / "server.py")],
                                env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                text=True, encoding="utf-8")
        with proc:
            def send(method, params, notify=False):
                req = dict(jsonrpc="2.0", method=method, params=params)
                if not notify:
                    req["id"] = next(ids)
                print(json.dumps(req), file=proc.stdin, flush=True)
                if not notify:
                    reply = json.loads(proc.stdout.readline())
                    self.assertEqual(reply["id"], req["id"])
                    return reply

            ids = iter(range(100))
            def call(name, error=False, **kwargs):
                result = send("tools/call", dict(name=name, arguments=dict(project="demo", **kwargs)))["result"]
                self.assertEqual(result.get("isError", False), error)
                if not error:
                    return json.loads(result["content"][0]["text"])

            self.assertIn("error", send("tools/list", {}))
            send("initialize", dict(protocolVersion="2025-11-25", capabilities={},
                                    clientInfo=dict(name="fixture", version="1")))
            send("notifications/initialized", {}, True)
            item = call("memory_save", kind="working", title="Seed", body="violet")["id"]
            self.assertEqual(call("memory_search", query="violet")["hits"][0]["id"], item)
            call("memory_update", id=item, expected_version=1, title="Seed", body="blue")
            self.assertEqual(call("memory_read", id=item, version=1)["body"], "violet")
            call("memory_delete", True, id=item, expected_version=2)
            self.assertTrue(call("memory_delete", id=item, expected_version=2, confirmed=True)["archived"])
            self.assertEqual(call("memory_status")["active_records"], 0)
            self.cli("deny-mcp", "demo")
            call("memory_status", True)
            proc.stdin.close()
            self.assertEqual(proc.wait(timeout=10), 0)
