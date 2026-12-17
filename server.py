"""MCP server exposing company account/balance/package lookups from Informix.

Run:
  python server.py                    # stdio (Claude Desktop / local clients)
  MCP_TRANSPORT=http python server.py # Streamable HTTP on :8000/mcp (shared, API-key protected)
"""
from __future__ import annotations

import logging
import os
import re
import secrets
from typing import Any

from dotenv import load_dotenv

load_dotenv()

try:  # MCP Python SDK v2
    from mcp.server.mcpserver import MCPServer as _Server  # noqa: E402
    SDK_V2 = True
except ImportError:  # SDK v1.x
    from mcp.server.fastmcp import FastMCP as _Server  # noqa: E402
    SDK_V2 = False

import db  # noqa: E402

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("informix-mcp")

HOST = os.getenv("MCP_HOST", "0.0.0.0")
PORT = int(os.getenv("MCP_PORT", "8000"))

mcp = _Server(
    "company-billing",
    instructions=(
        "Read-only lookups on the company billing database: subscriber balances, "
        "account balances, active packages, recharges. Mobile numbers are digits only "
        "(e.g. 0771234567 or 94771234567)."
    ),
)

# ---------- input validation ----------
MSISDN_RE = re.compile(os.getenv("MSISDN_REGEX", r"^\d{9,15}$"))
ACCOUNT_RE = re.compile(os.getenv("ACCOUNT_REGEX", r"^[A-Za-z0-9\-]{3,30}$"))


def _msisdn(v: str) -> str:
    v = re.sub(r"[\s+\-]", "", v or "")
    if not MSISDN_RE.match(v):
        raise ValueError("Invalid mobile number. Use digits only, e.g. 0771234567.")
    return v


def _account(v: str) -> str:
    v = (v or "").strip()
    if not ACCOUNT_RE.match(v):
        raise ValueError("Invalid account number format.")
    return v


def _mask(v: str) -> str:
    return v[:3] + "****" + v[-3:] if len(v) > 6 else "****"


def _lookup(tool: str, key: str, value: str) -> Any:
    log.info("tool=%s %s=%s", tool, key, _mask(value))
    try:
        result = db.run_query(tool, value)
    except Exception:
        log.exception("DB error in %s", tool)
        return {"error": "Database lookup failed. Please try again or contact IT."}
    if result is None or result == []:
        return {"found": False, "message": f"No record for {key} {value}."}
    return {"found": True, "data": result}


# ---------- tools ----------
@mcp.tool()
def get_current_balance(msisdn: str) -> dict:
    """Get the current main balance of a subscriber by mobile number (MSISDN)."""
    return _lookup("get_current_balance", "msisdn", _msisdn(msisdn))


@mcp.tool()
def get_acc_balance(account_no: str) -> dict:
    """Get billing account balance: outstanding amount, credit limit, due date, status."""
    return _lookup("get_acc_balance", "account_no", _account(account_no))


@mcp.tool()
def get_active_pkg(msisdn: str) -> dict:
    """List active packages/bundles for a subscriber with expiry and remaining data/voice/SMS."""
    return _lookup("get_active_pkg", "msisdn", _msisdn(msisdn))


@mcp.tool()
def get_last_recharges(msisdn: str) -> dict:
    """Get the 10 most recent recharges/top-ups for a subscriber."""
    return _lookup("get_last_recharges", "msisdn", _msisdn(msisdn))


@mcp.tool()
def get_subscriber_info(msisdn: str) -> dict:
    """Get basic subscriber profile: account number, connection type, status, activation date."""
    return _lookup("get_subscriber_info", "msisdn", _msisdn(msisdn))


@mcp.tool()
def health_check() -> dict:
    """Check that the MCP server can reach the Informix database."""
    try:
        return {"backend": db.DB_BACKEND, "database": "ok" if db.ping() else "driver missing"}
    except Exception as e:  # noqa: BLE001
        log.exception("health check failed")
        return {"database": "error", "detail": type(e).__name__}


# ---------- HTTP mode with API-key auth ----------
class ApiKeyMiddleware:
    """Require 'Authorization: Bearer <key>' or 'X-API-Key: <key>' on every HTTP request."""

    def __init__(self, app, keys: set[str]):
        self.app, self.keys = app, keys

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            token = h.get("x-api-key") or h.get("authorization", "").removeprefix("Bearer ").strip()
            if not any(secrets.compare_digest(token, k) for k in self.keys):
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"application/json")]})
                await send({"type": "http.response.body", "body": b'{"error":"unauthorized"}'})
                return
        await self.app(scope, receive, send)


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()
    if transport == "stdio":
        mcp.run("stdio")
        return

    import uvicorn

    keys = {k.strip() for k in os.getenv("MCP_API_KEYS", "").split(",") if k.strip()}
    json_resp = os.getenv("MCP_JSON_RESPONSE", "false").lower() == "true"
    app = (mcp.streamable_http_app(host=HOST, json_response=json_resp) if SDK_V2
           else mcp.streamable_http_app())
    if keys:
        app = ApiKeyMiddleware(app, keys)
    else:
        log.warning("MCP_API_KEYS not set - HTTP endpoint is UNAUTHENTICATED. Do not expose it.")
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")


log.info("DB backend: %s", db.DB_BACKEND)

if __name__ == "__main__":
    main()
