# MCP Billing Server (Informix) — mcp_mobitel

Read-only MCP server exposing billing lookups from an Informix database.

| Tool | Input | Returns |
|---|---|---|
| `get_current_balance` | msisdn | main balance, currency, expiry |
| `get_acc_balance` | account_no | outstanding, credit limit, due date, status |
| `get_active_pkg` | msisdn | active packages with remaining data/voice/SMS |
| `get_last_recharges` | msisdn | last 10 recharges |
| `get_subscriber_info` | msisdn | profile & status |
| `health_check` | – | DB connectivity |

## Quick start with dummy data (no Informix needed)
```bash
pip install mcp PyYAML python-dotenv uvicorn
DB_BACKEND=mock python server.py                                   # stdio
DB_BACKEND=mock MCP_TRANSPORT=http MCP_API_KEYS=demo-key python server.py   # http://localhost:8000/mcp
```
Dummy records (see `mock_data.py`, all fictional):

| MSISDN | Account | Type | Notes |
|---|---|---|---|
| 0771234567 | ACC-100001 | Prepaid | LKR 245.75, 2 packages, 3 recharges |
| 0719876543 | ACC-200045 | Postpaid | LKR 7,845.50 outstanding |
| 0765550123 | ACC-100078 | Prepaid | Suspended, overdue account |

Example call:
```bash
curl -s -X POST http://localhost:8000/mcp -H "Authorization: Bearer demo-key" \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}' -i
```

## Run on GitHub
**GitHub Actions** – every push starts the server with dummy data and calls every tool
(`.github/workflows/run-mcp.yml`). See results under the repo's **Actions** tab, or run it
manually with *Run workflow*.

**GitHub Codespaces** – live server with a URL:
1. Repo page → **Code** → **Codespaces** → **Create codespace on main**
2. The server starts automatically on port 8000 (dummy data, API key `demo-key`)
3. **Ports** tab → right-click 8000 → *Port visibility* → *Public* to call it from outside
4. Endpoint: `https://<codespace-name>-8000.app.github.dev/mcp`
5. Test it: `python tests/smoke_test.py http://localhost:8000/mcp demo-key`

Codespaces stop after ~30 min idle; for a permanent server, host it on a VM or a service like Render.

## 1. Prerequisites (real Informix)
- Python 3.10+
- unixODBC + **Informix Client SDK (CSDK)** ODBC driver (`iclit09b.so`)
- `INFORMIXDIR` and `LD_LIBRARY_PATH` set to the CSDK paths
- A **read-only** DB user, e.g.
  ```sql
  GRANT CONNECT TO mcp_readonly;
  GRANT SELECT ON subscriber TO mcp_readonly;  -- repeat per table
  ```

## 2. Configure
```bash
pip install -r requirements.txt
cp .env.example .env          # fill in DB details + API keys
```
**Edit `queries.yaml`** – the table/column names are placeholders. Replace them with your real schema. Keep `?` placeholders.

## 3. Run
```bash
python server.py                       # stdio (local Claude Desktop)
MCP_TRANSPORT=http python server.py    # http://host:8000/mcp
```

## 4. Connect clients
**Shared HTTP server** (recommended for the company) – clients send `Authorization: Bearer <key>`:
```json
{ "mcpServers": { "billing": {
    "type": "http", "url": "https://mcp.yourcompany.lk/mcp",
    "headers": { "Authorization": "Bearer <key>" } } } }
```
**Local stdio** (Claude Desktop `claude_desktop_config.json`):
```json
{ "mcpServers": { "billing": {
    "command": "python", "args": ["/path/to/server.py"],
    "env": { "MCP_TRANSPORT": "stdio" } } } }
```
Test with the inspector: `npx @modelcontextprotocol/inspector python server.py`

## 5. Adding a new tool
1. Add a query block to `queries.yaml` (SELECT only).
2. Add a function in `server.py`:
   ```python
   @mcp.tool()
   def get_bill_history(account_no: str) -> dict:
       """Last 6 bills for an account."""
       return _lookup("get_bill_history", "account_no", _account(account_no))
   ```

## Security notes
- SELECT-only is enforced at startup; all queries are parameterized.
- Use a read-only DB user, put HTTPS (nginx/Traefik) in front, and set `MCP_API_KEYS`.
- Phone numbers are masked in logs. Customer data still goes to whichever AI client calls the tool — check this against your data-protection policy (e.g. Sri Lanka PDPA).
- `INFORMIX_DIRTY_READ=true` avoids lock waits on busy billing tables; set `false` if you need committed reads.
