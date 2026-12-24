"""Integration tests for the public bridge, using synthetic disposable data only."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

FILES = ("portable_context_bridge.py", "connector.py", "context.py", "exchange.py", "retrieval.py")
ROOT = Path(__file__).resolve().parent

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        for f in FILES:
            shutil.copy2(ROOT / f, self.d / f)
        self.env = dict(os.environ)
        self.env.pop("PORTABLE_CONTEXT_TOKEN", None)
        self.env["PYTHONIOENCODING"] = "utf-8"
        for project, body, aud in [
            ("demo", "solver boundary verified value 12", "worker-a"),
            ("demo", "solver confidential local record", "local"),
            ("other", "solver other project", "worker-a"),
            ("demo", "solver different audience", "worker-b"),
            ("demo", "solver approved source B", "worker-a")
        ]:
            self.owner("context.py", "add", project, "decision", body, "--audience", aud)
        self.token_a = self.owner("connector.py", "grant", "demo", "worker-a", "--write").stdout.strip()
        self.token_b = self.owner("connector.py", "grant", "demo", "worker-b").stdout.strip()

    def tearDown(self):
        self.tmp.cleanup()

    def owner(self, *args):
        return subprocess.run([sys.executable, *args], cwd=self.d, env=self.env, text=True, encoding="utf-8", capture_output=True, check=True, timeout=15)

    def cli(self, tool, args, token=None):
        env = self.env.copy()
        if token:
            env["PORTABLE_CONTEXT_TOKEN"] = token
        p = subprocess.run([sys.executable, "portable_context_bridge.py", "call", tool], cwd=self.d, env=env, input=json.dumps(args), text=True, encoding="utf-8", capture_output=True, timeout=15)
        r = json.loads(p.stdout)
        self.assertEqual(p.returncode, 0 if r["ok"] else 1)
        return r

    def request(self, project="demo", objective="solver", **kw):
        return {"project": project, "objective": objective, **kw}

    def test_discovery_no_credentials(self):
        info = json.loads(self.owner("portable_context_bridge.py", "describe").stdout)
        self.assertEqual([x["name"] for x in info["tools"]], ["pc_checkout", "pc_propose"])
        config = self.owner("portable_context_bridge.py", "mcp-config").stdout
        self.assertIn("mcpServers", config)
        self.assertNotIn(self.token_a, config)
        self.assertNotIn(self.token_b, config)

    def test_scope_and_relevance(self):
        a = self.cli("pc_checkout", self.request(), self.token_a)["value"]
        self.assertEqual({r["body"] for r in a["records"]}, {"solver boundary verified value 12", "solver approved source B"})
        b = self.cli("pc_checkout", self.request(), self.token_b)["value"]
        self.assertEqual([r["body"] for r in b["records"]], ["solver different audience"])
        self.assertEqual(self.cli("pc_checkout", self.request(objective="furniture"), self.token_a)["value"]["records"], [])
        for token, req in [(None, self.request()), ("bad", self.request()), (self.token_a, self.request(project="other")), (self.token_a, self.request(budget=1)), (self.token_a, self.request(objective="")), (self.token_a, self.request(audience="local"))]:
            self.assertFalse(self.cli("pc_checkout", req, token)["ok"])

    def test_pending_owner_review(self):
        data = {"project": "demo", "kind": "discovery", "body": "solver finding unique 47"}
        self.assertFalse(self.cli("pc_propose", data, self.token_b)["ok"])
        p = self.cli("pc_propose", data, self.token_a)["value"]
        self.assertEqual(p["status"], "pending")
        self.assertFalse(self.cli("pc_checkout", self.request(objective="unique"), self.token_a)["value"]["records"])
        self.owner("exchange.py", "approve", p["id"])
        self.assertFalse(self.cli("pc_checkout", self.request(objective="unique"), self.token_a)["value"]["records"])
        # Owner explicitly shares an approved finding in the receiving audience.
        self.owner("context.py", "add", "demo", "discovery", "solver finding unique 47", "--audience", "worker-b")
        self.assertEqual(self.cli("pc_checkout", self.request(objective="unique"), self.token_b)["value"]["records"][0]["body"], data["body"])

    def test_mcp_wire_and_revocation(self):
        env = {**self.env, "PORTABLE_CONTEXT_TOKEN": self.token_a}
        p = subprocess.Popen([sys.executable, "portable_context_bridge.py", "mcp"], cwd=self.d, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        def ask(i, method, params=None):
            q = {"jsonrpc": "2.0", "method": method}
            if i is not None: q["id"] = i
            if params is not None: q["params"] = params
            p.stdin.write(json.dumps(q)+"\n");p.stdin.flush()
            if i is None: return None
            out = json.loads(p.stdout.readline())
            self.assertEqual(out["id"], i)
            return out
        try:
            self.assertIn("error", ask(1, "tools/list"))
            self.assertEqual(ask(2, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test-harness", "version": "1"}})["result"]["protocolVersion"], "2025-11-25")
            ask(None, "notifications/initialized")
            self.assertEqual(len(ask(3, "tools/list")["result"]["tools"]), 2)
            req = {"name": "pc_checkout", "arguments": self.request()}
            out = ask(4, "tools/call", req)["result"]
            self.assertFalse(out["isError"])
            direct = self.cli("pc_checkout", self.request(), self.token_a)
            self.assertEqual(json.loads(out["content"][0]["text"]), direct["value"])
            self.assertTrue(ask(5, "tools/call", {"name": "pc_checkout", "arguments": self.request(project="other")})["result"]["isError"])
            self.assertTrue(ask(6, "tools/call", {"name": "pc_propose", "arguments": {"project":"demo","kind":"evil","body":"x"}})["result"]["isError"])
            self.owner("connector.py", "revoke", "demo", "worker-a")
            self.assertTrue(ask(7, "tools/call", req)["result"]["isError"])
            self.assertIn("error", ask(8, "unknown"))
        finally:
            p.stdin.close()
            p.wait(timeout=10)
            p.stdout.close();p.stderr.close()
            self.assertEqual(p.returncode, 0)

    def test_supersession_and_budget(self):
        import sqlite3
        c = sqlite3.connect(self.d / "context.db")
        try:
            old, new = [r[0] for r in c.execute("select id from memory where project='demo' and audience='worker-a' order by created")]
            c.execute("create table supersession(old_id text primary key,new_id text not null)")
            c.execute("insert into supersession values(?,?)",(old,new));c.commit()
        finally:c.close()
        result = self.cli("pc_checkout", self.request(budget=512), self.token_a)["value"]
        self.assertNotIn(old, [r["id"] for r in result["records"]])
        self.assertLessEqual(len(json.dumps(result, ensure_ascii=False).encode()),512)

if __name__ == "__main__":
    unittest.main(verbosity=2)
