"""End-to-end smoke test against a running server (HTTP transport).

Usage: python tests/smoke_test.py [url] [api_key]
Works with both SSE and plain-JSON responses.
"""
from __future__ import annotations

import json
import sys

import httpx

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/mcp"
KEY = sys.argv[2] if len(sys.argv) > 2 else "demo-key"
HEADERS = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
           "Authorization": f"Bearer {KEY}"}


def parse(resp: httpx.Response) -> dict:
    if resp.headers.get("content-type", "").startswith("text/event-stream"):
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                return json.loads(line[5:].strip())
        raise AssertionError("no data in SSE stream")
    return resp.json()


def main() -> None:
    failures = 0
    with httpx.Client(timeout=20) as c:
        r = c.post(URL, json={"jsonrpc": "2.0", "id": 0, "method": "tools/list"})
        assert r.status_code == 401, f"expected 401 without key, got {r.status_code}"
        print("✔ unauthenticated request rejected (401)")

        r = c.post(URL, headers=HEADERS, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}}})
        r.raise_for_status()
        info = parse(r)["result"]
        print(f"✔ initialize -> {info['serverInfo']['name']} (protocol {info['protocolVersion']})")
        h = dict(HEADERS)
        if sid := r.headers.get("mcp-session-id"):
            h["Mcp-Session-Id"] = sid
        c.post(URL, headers=h, json={"jsonrpc": "2.0", "method": "notifications/initialized"})

        tools = [t["name"] for t in parse(c.post(URL, headers=h, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/list"}))["result"]["tools"]]
        print(f"✔ tools/list -> {tools}")

        cases = [
            ("get_current_balance", {"msisdn": "0771234567"}, lambda d: d["data"]["current_balance"] == 245.75),
            ("get_acc_balance", {"account_no": "ACC-200045"}, lambda d: d["data"]["outstanding_amount"] == 7845.5),
            ("get_active_pkg", {"msisdn": "0771234567"}, lambda d: len(d["data"]) == 2),
            ("get_last_recharges", {"msisdn": "0771234567"}, lambda d: len(d["data"]) == 3),
            ("get_subscriber_info", {"msisdn": "0765550123"}, lambda d: d["data"]["status"] == "SUSPENDED"),
            ("get_current_balance", {"msisdn": "0700000000"}, lambda d: d["found"] is False),
            ("health_check", {}, lambda d: d["database"] == "ok"),
        ]
        for i, (name, args, check) in enumerate(cases, start=10):
            res = parse(c.post(URL, headers=h, json={"jsonrpc": "2.0", "id": i, "method": "tools/call",
                                                     "params": {"name": name, "arguments": args}}))["result"]
            data = res.get("structuredContent") or json.loads(res["content"][0]["text"])
            ok = not res.get("isError") and check(data)
            failures += not ok
            print(f"{'✔' if ok else '✘'} {name}({args}) -> {json.dumps(data)[:160]}")

        res = parse(c.post(URL, headers=h, json={"jsonrpc": "2.0", "id": 99, "method": "tools/call",
                                                 "params": {"name": "get_active_pkg",
                                                            "arguments": {"msisdn": "abc; DROP TABLE x"}}}))["result"]
        ok = res.get("isError") is True
        failures += not ok
        print(f"{'✔' if ok else '✘'} invalid input rejected")

    if failures:
        sys.exit(f"{failures} check(s) failed")
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
