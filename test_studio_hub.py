"""Crust Bot Hub checks are local; GitHub access is mocked."""
from http.client import HTTPConnection
from http.server import HTTPServer
import json
import os
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error

from studio import hub
from studio.__main__ import LocalHandler

PIN = "41ac10eaec24449a03c206cd5fa4c7205aeb2c7b"
ELF = "3dcd429c04de41885be6747ee3b79aa0c55a5a2dd14e0aae2d3753dea1f20793"


def bot(**over):
    card = {"handle": "crust-bot", "name": "Crust Bot", "git_sha": PIN,
            "lanes": ["litesvm", "python-replay"], "musebook_handle": "crust.bot",
            "description": "Official Crust bot"}
    card.update(over)
    return card


def receipt(**over):
    r = {"handle": "crust-bot", "schema": "crust/ctc1-developer-preview/v1", "git_sha": PIN,
         "dirty": False, "elf_size_bytes": 880, "elf_sha256": ELF, "litesvm_passed": True,
         "cases_total": 6, "cases_rejected": 3, "rejections_balances_unchanged": True,
         "lean_status": "not_run", "deployed": False}
    r.update(over)
    return r


class HubBase(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=False)
        self.env.start()
        for key in ("CRUST_HUB_STATE_PATH", "CRUST_GITHUB_HUB_TOKEN", "CRUST_GITHUB_HUB_ISSUE"):
            os.environ.pop(key, None)
        hub.reset_store()
        hub.clear_github_cache()

    def tearDown(self):
        self.env.stop()
        hub.reset_store()
        hub.clear_github_cache()


class HubUnitTests(HubBase):
    def test_register_update_and_filter(self):
        store = hub.get_store()
        out = store.register(bot())
        self.assertEqual(out["status"], "registered")
        self.assertEqual(out["bot"]["lanes"], ["python-replay", "litesvm"])
        self.assertEqual(store.register(bot(name="Crust Bot v2"))["status"], "updated")
        store.register(bot(handle="other-bot", name="Other", description="nothing here"))
        self.assertEqual(store.list_bots()["count"], 2)
        self.assertEqual([b["handle"] for b in store.list_bots("V2")["bots"]], ["crust-bot"])
        self.assertEqual([b["handle"] for b in store.list_bots("other")["bots"]], ["other-bot"])
        self.assertEqual(store.list_bots("zzz")["count"], 0)

    def test_bot_rejections(self):
        bad = [
            bot(handle="A"), bot(handle="-abc"), bot(handle="x" * 33), bot(handle="a b"),
            bot(name=""), bot(name="n" * 81), bot(git_sha=PIN.upper()), bot(git_sha="abc"),
            bot(lanes=["mainnet"]), bot(lanes="litesvm"), bot(lanes=["litesvm", "litesvm"]),
            bot(musebook_handle="Bad Handle"), bot(description="d" * 301),
            bot(description="token ghp_abcdefghijklmnop"),
            bot(description="pat github_pat_11ABC"), bot(name="sk-secret-key"),
            bot(description="Authorization: Bearer abc"),
            bot(description="built in /Users/dev/crust"), bot(description="see /home/dev"),
            bot(description="log at /tmp/crust-agent.x"), bot(description="C:\\Users\\dev"),
            bot(name="bad\x00name"), dict(bot(), extra=1),
            {k: v for k, v in bot().items() if k != "lanes"}, ["not", "a", "dict"],
        ]
        for card in bad:
            with self.subTest(card=card):
                with self.assertRaises(ValueError):
                    hub.get_store().register(card)
        self.assertEqual(hub.get_store().list_bots()["count"], 0)

    def test_minimal_bot_card(self):
        out = hub.get_store().register({"handle": "ab", "name": "A", "git_sha": PIN, "lanes": []})
        self.assertEqual(out["bot"]["lanes"], [])

    def test_receipt_baseline_and_filters(self):
        store = hub.get_store()
        out = store.publish(receipt(note="local run"))
        r = out["receipt"]
        self.assertEqual(r["id"], "rcpt-000001")
        self.assertTrue(r["matches_baseline_41ac10e"])
        self.assertEqual(r["evidence_note"], "matching hash is not a proof")
        for change in ({"dirty": True}, {"elf_size_bytes": 881}, {"elf_sha256": "0" * 64},
                       {"git_sha": "b" * 40}):
            with self.subTest(change=change):
                self.assertFalse(store.publish(receipt(**change))["receipt"]["matches_baseline_41ac10e"])
        store.publish(receipt(handle="other-bot"))
        self.assertEqual(store.list_receipts()["count"], 6)
        self.assertEqual(store.list_receipts(handle="other-bot")["count"], 1)
        self.assertEqual(store.list_receipts(git_sha="b" * 40)["count"], 1)
        self.assertEqual(store.list_receipts(git_sha=PIN, handle="crust-bot")["count"], 4)

    def test_receipt_rejections(self):
        bad = [
            receipt(schema="crust/other/v1"), receipt(deployed=True), receipt(deployed=0),
            receipt(git_sha="xyz"), receipt(git_sha=PIN.upper()), receipt(elf_sha256="abc"),
            receipt(elf_sha256=ELF.upper()), receipt(elf_size_bytes=0), receipt(elf_size_bytes=True),
            receipt(dirty="false"), receipt(cases_total=-1), receipt(cases_rejected=7),
            receipt(cases_rejected=True), receipt(lean_status="proved"),
            receipt(handle="Bad"), receipt(note="n" * 281), receipt(note="leaked ghp_123456"),
            receipt(note="from /home/runner/work"), receipt(note="sk-proj-abc"),
            dict(receipt(), log="/tmp/x"), {k: v for k, v in receipt().items() if k != "deployed"},
        ]
        for item in bad:
            with self.subTest(item=item):
                with self.assertRaises(ValueError):
                    hub.get_store().publish(item)
        self.assertEqual(hub.get_store().list_receipts()["count"], 0)

    def test_fifo_caps(self):
        store = hub.get_store()
        for i in range(hub.MAX_BOTS + 3):
            store.register(bot(handle=f"bot{i:03d}"))
        bots = store.list_bots()
        self.assertEqual(bots["count"], hub.MAX_BOTS)
        self.assertEqual(bots["bots"][0]["handle"], "bot003")
        for i in range(hub.MAX_RECEIPTS + 2):
            store.publish(receipt())
        items = store.list_receipts()["receipts"]
        self.assertEqual(len(items), hub.MAX_RECEIPTS)
        self.assertEqual(items[0]["id"], "rcpt-000003")

    def test_state_file_persistence_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "hub-state.json")
            os.environ["CRUST_HUB_STATE_PATH"] = path
            store = hub.reset_store(path)
            store.register(bot())
            store.publish(receipt())
            again = hub.HubStore(path)
            self.assertEqual(again.list_bots()["count"], 1)
            self.assertEqual(again.list_receipts()["receipts"][0]["id"], "rcpt-000001")
            self.assertEqual(again.publish(receipt())["receipt"]["id"], "rcpt-000002")
            with open(path, "w") as fh:
                json.dump({"schema": hub.STATE_SCHEMA, "bots": [bot(name="ghp_leak")], "receipts": []}, fh)
            self.assertEqual(hub.HubStore(path).list_bots()["count"], 0)
            with open(path, "w") as fh:
                fh.write("{not json")
            self.assertEqual(hub.HubStore(path).list_receipts()["count"], 0)

    def test_query_validation(self):
        with self.assertRaises(ValueError):
            hub.hub_get("/api/hub/bots", {"url": ["https://example.com"]})
        with self.assertRaises(ValueError):
            hub.hub_get("/api/hub/receipts", {"git_sha": ["nope"]})
        with self.assertRaises(ValueError):
            hub.hub_get("/api/hub/github", {"repo": ["other/repo"]})
        with self.assertRaises(ValueError):
            hub.hub_get("/api/hub/bots", {"q": ["/tmp/secret"]})


class HubGitHubTests(HubBase):
    RAW = [
        {"number": 121, "title": "Rootbit bridge\x07", "state": "closed",
         "user": {"login": "solizard"}, "pull_request": {"url": "x"}, "updated_at": "2026-12-21T00:00:00Z"},
        {"number": 68, "title": "Issue", "state": "open", "user": {"login": "dev"}},
        {"title": "no number"},
    ]

    def test_online_feed_is_sanitized_and_cached(self):
        calls = []
        def fetcher(url):
            calls.append(url)
            return self.RAW
        feed = hub.github_feed(fetcher)
        self.assertEqual(feed["status"], "ok")
        self.assertEqual(feed["repo"], "Solizardking/Crust")
        self.assertEqual([i["kind"] for i in feed["items"]], ["pull_request", "issue"])
        self.assertEqual(feed["items"][0]["title"], "Rootbit bridge")
        self.assertEqual(feed["items"][0]["html_url"], "https://github.com/Solizardking/Crust/pull/121")
        self.assertEqual(calls, ["https://api.github.com/repos/Solizardking/Crust/issues?state=all&per_page=30"])
        hub.github_feed(lambda url: self.fail("cache should serve"))
        self.assertEqual(len(calls), 1)

    def test_offline_feed_never_raises(self):
        def offline(url):
            raise urllib.error.URLError("offline")
        feed = hub.github_feed(offline)
        self.assertEqual(feed, {"status": "unavailable", "repo": "Solizardking/Crust", "items": [],
                                "reason": "GitHub feed unavailable (URLError)."})
        hub.clear_github_cache()
        self.assertEqual(hub.github_feed(lambda url: {"message": "rate limited"})["status"], "unavailable")

    def test_mirror_disabled_by_default(self):
        rid = hub.get_store().publish(receipt(note="hello | world"))["receipt"]["id"]
        out = hub.github_mirror({"receipt_id": rid}, poster=lambda *a: self.fail("must not post"))
        self.assertFalse(out["mirrored"])
        self.assertEqual(out["repo"], "Solizardking/Crust")
        self.assertIn(rid, out["markdown"])
        self.assertIn("matching hash is not a proof", out["markdown"])
        self.assertIn("hello \\| world", out["markdown"])
        os.environ["CRUST_GITHUB_HUB_TOKEN"] = "test-token"
        out = hub.github_mirror({"receipt": receipt()}, poster=lambda *a: self.fail("must not post"))
        self.assertFalse(out["mirrored"])

    def test_mirror_posts_only_when_configured(self):
        rid = hub.get_store().publish(receipt())["receipt"]["id"]
        os.environ["CRUST_GITHUB_HUB_TOKEN"] = "test-token"
        os.environ["CRUST_GITHUB_HUB_ISSUE"] = "200"
        seen = []
        def poster(token, issue, markdown):
            seen.append((issue, markdown))
            return {"comment_url": "https://github.com/Solizardking/Crust/issues/200#issuecomment-1"}
        out = hub.github_mirror({"receipt_id": rid}, poster=poster)
        self.assertTrue(out["mirrored"])
        self.assertEqual(seen[0][0], 200)
        self.assertNotIn("test-token", json.dumps(out))
        def boom(*a):
            raise OSError("down")
        out = hub.github_mirror({"receipt_id": rid}, poster=boom)
        self.assertFalse(out["mirrored"])
        self.assertIn("markdown", out)

    def test_mirror_rejections(self):
        for body in ({}, {"receipt_id": "rcpt-000001"}, {"receipt_id": "../x"},
                     {"receipt_id": "rcpt-000001", "receipt": receipt()},
                     {"receipt": receipt(deployed=True)}, {"receipt": receipt(), "url": "x"}):
            with self.subTest(body=body):
                with self.assertRaises(ValueError):
                    hub.github_mirror(body)


class HubMCPTests(HubBase):
    def rpc(self, method, params=None, rid=1):
        msg = {"jsonrpc": "2.0", "method": method}
        if rid is not None:
            msg["id"] = rid
        if params is not None:
            msg["params"] = params
        return hub.mcp_handle(msg)

    def test_initialize_and_tools_list(self):
        status, out = self.rpc("initialize", {"protocolVersion": "2025-03-26"})
        self.assertEqual(status, 200)
        self.assertEqual(out["result"]["protocolVersion"], "2025-03-26")
        self.assertIn("tools", out["result"]["capabilities"])
        self.assertEqual(self.rpc("notifications/initialized", rid=None), (202, None))
        _, out = self.rpc("tools/list")
        names = [t["name"] for t in out["result"]["tools"]]
        self.assertEqual(names, ["crust_hub_bots", "crust_hub_register_bot", "crust_hub_receipts",
                                 "crust_hub_publish_receipt", "crust_hub_github_feed"])

    def test_tools_call_write_and_read(self):
        _, out = self.rpc("tools/call", {"name": "crust_hub_register_bot", "arguments": bot()})
        self.assertFalse(out["result"]["isError"])
        self.assertEqual(out["result"]["structuredContent"]["status"], "registered")
        _, out = self.rpc("tools/call", {"name": "crust_hub_publish_receipt", "arguments": receipt()})
        self.assertTrue(out["result"]["structuredContent"]["receipt"]["matches_baseline_41ac10e"])
        _, out = self.rpc("tools/call", {"name": "crust_hub_bots", "arguments": {"q": "crust"}})
        self.assertEqual(out["result"]["structuredContent"]["count"], 1)
        self.assertEqual(json.loads(out["result"]["content"][0]["text"])["count"], 1)
        _, out = self.rpc("tools/call", {"name": "crust_hub_receipts", "arguments": {"handle": "crust-bot"}})
        self.assertEqual(out["result"]["structuredContent"]["count"], 1)
        _, out = hub.mcp_handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call",
                                 "params": {"name": "crust_hub_github_feed"}},
                                fetcher=lambda url: [])
        self.assertEqual(out["result"]["structuredContent"]["status"], "ok")

    def test_tool_validation_is_error_result(self):
        for name, args in (("crust_hub_publish_receipt", receipt(deployed=True)),
                           ("crust_hub_register_bot", bot(description="/Users/dev")),
                           ("crust_hub_register_bot", dict(bot(), token="x")),
                           ("crust_hub_github_feed", {"url": "https://example.com"})):
            with self.subTest(name=name):
                _, out = self.rpc("tools/call", {"name": name, "arguments": args})
                self.assertTrue(out["result"]["isError"])

    def test_invalid_method_and_params(self):
        _, out = self.rpc("resources/list")
        self.assertEqual(out["error"]["code"], -32601)
        _, out = self.rpc("tools/call", {"name": "nope"})
        self.assertEqual(out["error"]["code"], -32602)
        _, out = self.rpc("tools/call", {"name": "crust_hub_bots", "arguments": []})
        self.assertEqual(out["error"]["code"], -32602)
        _, out = self.rpc("tools/list", [])
        self.assertEqual(out["error"]["code"], -32602)
        status, out = hub.mcp_handle({"id": 1, "method": "ping"})
        self.assertEqual((status, out["error"]["code"]), (400, -32600))
        status, out = hub.mcp_handle([{"jsonrpc": "2.0", "id": 1, "method": "ping"}])
        self.assertEqual(status, 400)


class HubHTTPTests(HubBase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), LocalHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port
        cls.origin = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()

    def call(self, method, path, body=None, headers=None):
        c = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            if isinstance(body, (dict, list)):
                body = json.dumps(body)
            c.request(method, path, body=body, headers=headers or {})
            response = c.getresponse()
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
        finally:
            c.close()

    def post(self, path, body, origin=None):
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        return self.call("POST", path, body, headers)

    def test_bot_routes(self):
        code, out = self.post("/api/hub/bots", bot())
        self.assertEqual((code, out["status"]), (200, "registered"))
        code, out = self.post("/api/hub/register", bot(name="Renamed"), origin=self.origin)
        self.assertEqual((code, out["status"]), (200, "updated"))
        code, out = self.call("GET", "/api/hub/bots?q=renamed")
        self.assertEqual((code, out["count"]), (200, 1))
        self.assertEqual(self.post("/api/hub/bots", bot(), origin="http://evil.example")[0], 403)
        self.assertEqual(self.post("/api/hub/bots", bot(handle="BAD"))[0], 422)
        self.assertEqual(self.post("/api/hub/bots", bot(extra=1))[0], 422)
        self.assertEqual(self.call("POST", "/api/hub/bots", bot(), {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.call("GET", "/api/hub/bots?x=1")[0], 422)
        self.assertEqual(self.call("GET", "/api/hub/unknown")[0], 404)

    def test_receipt_routes(self):
        code, out = self.post("/api/hub/receipts", receipt())
        self.assertEqual(code, 200)
        self.assertEqual(out["receipt"]["evidence_note"], "matching hash is not a proof")
        code, out = self.call("GET", f"/api/hub/receipts?git_sha={PIN}&handle=crust-bot")
        self.assertEqual((code, out["count"]), (200, 1))
        self.assertEqual(self.call("GET", "/api/hub/receipts?handle=nobody")[1]["count"], 0)
        for bad in (receipt(deployed=True), receipt(schema="x"), receipt(elf_sha256="zz"),
                    receipt(note="/tmp/leak"), receipt(note="github_pat_x")):
            with self.subTest(bad=bad):
                self.assertEqual(self.post("/api/hub/receipts", bad)[0], 422)

    def test_github_routes_offline(self):
        with patch("studio.hub._default_fetcher", side_effect=urllib.error.URLError("offline")):
            code, out = self.call("GET", "/api/hub/github")
        self.assertEqual(code, 200)
        self.assertEqual(out["status"], "unavailable")
        self.assertEqual(out["items"], [])
        hub.clear_github_cache()
        with patch("studio.hub._default_fetcher", return_value=[{"number": 1, "title": "t", "state": "open"}]):
            code, out = self.call("GET", "/api/hub/github")
        self.assertEqual((code, out["status"], len(out["items"])), (200, "ok", 1))
        rid = self.post("/api/hub/receipts", receipt())[1]["receipt"]["id"]
        code, out = self.post("/api/hub/github-mirror", {"receipt_id": rid})
        self.assertEqual(code, 200)
        self.assertFalse(out["mirrored"])
        self.assertIn(ELF, out["markdown"])
        self.assertEqual(self.post("/api/hub/github-mirror", {"receipt_id": "rcpt-999999"})[0], 422)

    def test_mcp_over_http(self):
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                       "params": {"protocolVersion": "2025-06-18"}})
        self.assertEqual((code, out["result"]["serverInfo"]["name"]), (200, "crust-bot-hub"))
        self.assertEqual(self.post("/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"}), (202, None))
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(out["result"]["tools"]), 5)
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                       "params": {"name": "crust_hub_register_bot", "arguments": bot()}})
        self.assertEqual(out["result"]["structuredContent"]["status"], "registered")
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                       "params": {"name": "crust_hub_publish_receipt",
                                                  "arguments": receipt(deployed=True)}})
        self.assertTrue(out["result"]["isError"])
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                                       "params": {"name": "crust_hub_receipts"}})
        self.assertEqual(out["result"]["structuredContent"]["count"], 0)
        code, out = self.post("/mcp", {"jsonrpc": "2.0", "id": 6, "method": "bogus"})
        self.assertEqual(out["error"]["code"], -32601)
        self.assertEqual(self.post("/mcp", "{bad json")[0], 422)
        self.assertEqual(self.post("/mcp", {"jsonrpc": "2.0", "id": 7, "method": "ping"},
                                   origin="http://evil.example")[0], 403)

    def test_existing_routes_unchanged(self):
        self.assertEqual(self.call("GET", "/api/health")[0], 200)
        self.assertEqual(self.post("/api/check", {"source": "x"})[0], 403)


if __name__ == "__main__":
    unittest.main()
