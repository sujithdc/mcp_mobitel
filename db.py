"""Informix access layer (ODBC via pyodbc). Read-only, parameterized queries."""
from __future__ import annotations

import datetime as dt
import decimal
import logging
import os
from pathlib import Path
from typing import Any

import yaml

log = logging.getLogger("informix-mcp.db")

try:
    import pyodbc  # type: ignore

    pyodbc.pooling = True  # reuse connections through the ODBC driver manager
except ImportError:  # allows import/tests without the driver installed
    pyodbc = None  # type: ignore

QUERIES_FILE = Path(os.getenv("QUERIES_FILE", Path(__file__).with_name("queries.yaml")))
QUERY_TIMEOUT = int(os.getenv("DB_QUERY_TIMEOUT", "15"))  # seconds
MAX_ROWS = int(os.getenv("DB_MAX_ROWS", "200"))
DB_BACKEND = os.getenv("DB_BACKEND", "informix").lower()  # informix | mock


def load_queries() -> dict[str, dict[str, Any]]:
    with open(QUERIES_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    for name, q in data.items():
        sql = q.get("sql", "").strip()
        if not sql.upper().startswith("SELECT"):
            raise ValueError(f"Query '{name}' must be a SELECT (read-only server).")
    return data


QUERIES = load_queries()


def _conn_str() -> str:
    """Build ODBC connection string from env. INFORMIX_CONN_STR overrides everything."""
    if os.getenv("INFORMIX_CONN_STR"):
        return os.environ["INFORMIX_CONN_STR"]
    if os.getenv("INFORMIX_DSN"):
        return f"DSN={os.environ['INFORMIX_DSN']};UID={os.getenv('INFORMIX_USER','')};PWD={os.getenv('INFORMIX_PASSWORD','')}"
    parts = {
        "DRIVER": os.getenv("INFORMIX_DRIVER", "{IBM INFORMIX ODBC DRIVER}"),
        "HOST": os.environ["INFORMIX_HOST"],
        "SERVICE": os.getenv("INFORMIX_PORT", "9088"),
        "SERVER": os.environ["INFORMIX_SERVER"],  # INFORMIXSERVER name
        "DATABASE": os.environ["INFORMIX_DATABASE"],
        "PROTOCOL": os.getenv("INFORMIX_PROTOCOL", "onsoctcp"),
        "UID": os.environ["INFORMIX_USER"],
        "PWD": os.environ["INFORMIX_PASSWORD"],
        "CLIENT_LOCALE": os.getenv("INFORMIX_CLIENT_LOCALE", "en_US.utf8"),
        "DB_LOCALE": os.getenv("INFORMIX_DB_LOCALE", "en_US.819"),
    }
    return ";".join(f"{k}={v}" for k, v in parts.items())


def _jsonable(v: Any) -> Any:
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if isinstance(v, str):
        return v.rstrip()  # Informix CHAR columns are space padded
    return v


def run_query(name: str, *params: Any) -> dict[str, Any] | list[dict[str, Any]] | None:
    if DB_BACKEND == "mock":
        from mock_data import run_mock

        return run_mock(name, *params)
    if pyodbc is None:
        raise RuntimeError("pyodbc not installed / Informix ODBC driver missing.")
    q = QUERIES[name]
    conn = pyodbc.connect(_conn_str(), autocommit=True, timeout=QUERY_TIMEOUT)
    try:
        conn.timeout = QUERY_TIMEOUT
        cur = conn.cursor()
        # Dirty-read avoids blocking on billing locks; remove if you need committed reads.
        if os.getenv("INFORMIX_DIRTY_READ", "true").lower() == "true":
            cur.execute("SET ISOLATION TO DIRTY READ")
        cur.execute(q["sql"], params)
        cols = [c[0].lower() for c in cur.description]
        rows = cur.fetchmany(MAX_ROWS)
        result = [{c: _jsonable(v) for c, v in zip(cols, r)} for r in rows]
    finally:
        conn.close()
    if q.get("single_row"):
        return result[0] if result else None
    return result


def ping() -> bool:
    if DB_BACKEND == "mock":
        return True
    if pyodbc is None:
        return False
    conn = pyodbc.connect(_conn_str(), autocommit=True, timeout=5)
    try:
        conn.cursor().execute("SELECT FIRST 1 1 FROM systables").fetchone()
        return True
    finally:
        conn.close()
