"""Local-only, strictly read-only SQLite database live inspector (`127.0.0.1:8085`).

Operational boundary:
  - Runs as a standalone local developer inspection server completely outside the
    production FastAPI application, Lambda package (`scripts/deploy-aws.ps1`), and
    Docker image (`backend/.dockerignore` excludes `scripts/`).
  - Opens `backend/data/santastic_sync.db` strictly in SQLite read-only URI mode
    (`?mode=ro`) so it cannot mutate data or block WAL writes from FastAPI.
  - Binds exclusively to loopback `127.0.0.1` and suppresses HTTP logs.
"""

import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from typing import Any
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "data" / "santastic_sync.db"

LOGICAL_TABLE_ORDER: tuple[str, ...] = (
    "users",
    "events",
    "event_participants",
    "invitations",
    "wishlists",
    "wishlist_images",
    "assignment_versions",
    "assignments",
    "recovery_cases",
    "notifications",
    "prior_year_participant_emails",
)


def _format_cell(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return f"<BLOB: {len(value):,} bytes>"
    return value


def read_database_snapshot(db_path: Path) -> dict[str, Any]:
    if not db_path.is_file():
        return {
            "exists": False,
            "db_path": str(db_path),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "tables": [],
        }

    wal_path = Path(f"{db_path}-wal")
    mtime = max(
        db_path.stat().st_mtime,
        wal_path.stat().st_mtime if wal_path.is_file() else 0.0,
    )
    ro_uri = f"file:{db_path.resolve().as_posix()}?mode=ro"

    conn = sqlite3.connect(ro_uri, uri=True, timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        discovered = [
            str(r["name"])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        ordered = [t for t in LOGICAL_TABLE_ORDER if t in discovered] + [
            t for t in sorted(discovered) if t not in LOGICAL_TABLE_ORDER
        ]

        tables_out: list[dict[str, Any]] = []
        for table_name in ordered:
            # Table name comes strictly from sqlite_master above
            safe_ident = '"' + table_name.replace('"', '""') + '"'
            col_rows = conn.execute(f"PRAGMA table_info({safe_ident})").fetchall()
            columns = [
                {
                    "name": str(c["name"]),
                    "type": str(c["type"] or "ANY"),
                    "pk": int(c["pk"]) > 0,
                }
                for c in col_rows
            ]
            count_row = conn.execute(f"SELECT COUNT(*) AS cnt FROM {safe_ident}").fetchone()
            total_count = int(count_row["cnt"]) if count_row else 0

            data_rows = conn.execute(f"SELECT * FROM {safe_ident} LIMIT 200").fetchall()
            serialized_rows = [
                {col["name"]: _format_cell(row[col["name"]]) for col in columns}
                for row in data_rows
            ]
            tables_out.append(
                {
                    "name": table_name,
                    "row_count": total_count,
                    "columns": columns,
                    "rows": serialized_rows,
                }
            )

        return {
            "exists": True,
            "db_path": str(db_path),
            "file_size_bytes": db_path.stat().st_size,
            "wal_size_bytes": wal_path.stat().st_size if wal_path.is_file() else 0,
            "last_modified_iso": datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "tables": tables_out,
        }
    finally:
        conn.close()


HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Santastic Sync — Local Read-Only SQLite Inspector</title>
  <style>
    :root {
      --bg: #0f1712;
      --panel: #17231b;
      --panel-2: #1e2d23;
      --border: #2c4233;
      --accent: #6a994e;
      --accent-bright: #a7c957;
      --warn: #bc4749;
      --text: #eef3ec;
      --muted: #9fb2a3;
      --flash: rgba(167, 201, 87, 0.24);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      font-size: 13px;
      line-height: 1.45;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(15, 23, 18, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
      padding: 12px 18px;
    }
    .topbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      max-width: 1500px;
      margin: 0 auto;
    }
    .title-group h1 {
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .badge-ro {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(106, 153, 78, 0.22);
      border: 1px solid var(--accent);
      color: var(--accent-bright);
      font-weight: 600;
    }
    .meta {
      color: var(--muted);
      font-size: 11.5px;
      margin-top: 2px;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    button, select {
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    button:hover { border-color: var(--accent-bright); }
    button.primary {
      background: #386641;
      border-color: var(--accent);
    }
    main {
      max-width: 1500px;
      margin: 0 auto;
      padding: 16px 18px 40px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .delta-banner {
      background: var(--panel);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent-bright);
      border-radius: 10px;
      padding: 10px 14px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      padding: 5px 10px;
      border-radius: 8px;
      background: var(--panel);
      border: 1px solid var(--border);
      font-size: 12px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .chip.active {
      background: #386641;
      border-color: var(--accent-bright);
    }
    .chip.changed {
      box-shadow: 0 0 0 2px var(--accent-bright);
    }
    .count {
      padding: 1px 6px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.12);
      font-family: ui-monospace, Consolas, monospace;
      font-size: 11px;
    }
    .table-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      overflow: hidden;
      transition: background-color 0.4s ease, border-color 0.4s ease;
    }
    .table-card.flashed {
      border-color: var(--accent-bright);
      background: var(--flash);
    }
    .card-header {
      padding: 10px 14px;
      background: var(--panel-2);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .card-header h2 {
      margin: 0;
      font-size: 13.5px;
      font-family: ui-monospace, Consolas, monospace;
      color: var(--accent-bright);
    }
    .table-wrap {
      overflow-x: auto;
      max-height: 340px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 11.5px;
    }
    th, td {
      padding: 7px 10px;
      border-bottom: 1px solid rgba(44, 66, 51, 0.65);
      text-align: left;
      vertical-align: top;
      max-width: 340px;
      word-break: break-word;
    }
    th {
      position: sticky;
      top: 0;
      background: #142018;
      color: var(--muted);
      font-weight: 700;
      white-space: nowrap;
    }
    .pk { color: var(--accent-bright); }
    .null-val { color: #687d6d; font-style: italic; }
    .empty-msg {
      padding: 12px 14px;
      color: var(--muted);
      font-size: 12px;
    }
  </style>
</head>
<body>
  <header>
    <div class="topbar">
      <div class="title-group">
        <h1>
          <span>Santastic Sync — Live SQLite Database Inspector</span>
          <span class="badge-ro">READ-ONLY (?mode=ro) · LOCALHOST ONLY</span>
        </h1>
        <div class="meta" id="db-meta">Connecting to local SQLite database…</div>
      </div>
      <div class="controls">
        <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;cursor:pointer;">
          <input type="checkbox" id="show-empty" checked />
          <span>Show empty tables</span>
        </label>
        <label style="display:inline-flex;align-items:center;gap:6px;font-size:12px;cursor:pointer;">
          <input type="checkbox" id="auto-poll" checked />
          <span>Live auto-refresh (1.5s)</span>
        </label>
        <button type="button" class="primary" id="refresh-btn">Refresh Now</button>
      </div>
    </div>
  </header>

  <main>
    <div class="delta-banner">
      <div>
        <strong>Last Operation Delta:</strong>
        <span id="delta-text" style="margin-left:6px;color:var(--accent-bright);">
          Watching all 11 tables for changes… Perform an action in the app to see live updates.
        </span>
      </div>
      <div class="meta" id="total-rows-meta">0 total rows</div>
    </div>

    <div class="chips" id="table-chips"></div>
    <div id="tables-container" style="display:flex;flex-direction:column;gap:14px;"></div>
  </main>

  <script>
    let selectedTable = '__ALL__';
    let prevFingerprints = {};
    let prevCounts = {};
    let changedTables = new Set();
    let latestData = null;

    function rowFingerprint(table) {
      return JSON.stringify(table.rows) + '#' + table.row_count;
    }

    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }

    function formatValue(val) {
      if (val === null || val === undefined) {
        return '<span class="null-val">NULL</span>';
      }
      const s = typeof val === 'object' ? JSON.stringify(val) : String(val);
      return escapeHtml(s);
    }

    function render() {
      if (!latestData) return;
      const showEmpty = document.getElementById('show-empty').checked;
      const metaEl = document.getElementById('db-meta');
      if (!latestData.exists) {
        metaEl.textContent = 'Database file not created yet: ' + latestData.db_path;
        return;
      }

      const sizeKb = ((latestData.file_size_bytes + latestData.wal_size_bytes) / 1024).toFixed(1);
      metaEl.textContent = `${latestData.db_path} · ${sizeKb} KB (DB+WAL) · Checked ${new Date(latestData.checked_at).toLocaleTimeString()}`;

      const totalRows = latestData.tables.reduce((acc, t) => acc + t.row_count, 0);
      document.getElementById('total-rows-meta').textContent = `${totalRows} total rows across ${latestData.tables.length} tables`;

      const chipsEl = document.getElementById('table-chips');
      let chipsHtml = `<button type="button" class="chip ${selectedTable === '__ALL__' ? 'active' : ''}" data-table="__ALL__">All Tables <span class="count">${latestData.tables.length}</span></button>`;
      for (const t of latestData.tables) {
        const isAct = selectedTable === t.name ? 'active' : '';
        const isChg = changedTables.has(t.name) ? 'changed' : '';
        chipsHtml += `<button type="button" class="chip ${isAct} ${isChg}" data-table="${escapeHtml(t.name)}">${escapeHtml(t.name)} <span class="count">${t.row_count}</span></button>`;
      }
      chipsEl.innerHTML = chipsHtml;
      for (const btn of chipsEl.querySelectorAll('.chip')) {
        btn.addEventListener('click', () => {
          selectedTable = btn.getAttribute('data-table');
          render();
        });
      }

      const container = document.getElementById('tables-container');
      const visible = latestData.tables.filter((t) => {
        if (selectedTable !== '__ALL__') return t.name === selectedTable;
        return showEmpty || t.row_count > 0 || changedTables.has(t.name);
      });

      if (visible.length === 0) {
        container.innerHTML = '<div class="table-card"><div class="empty-msg">All tables are currently empty (0 rows). Enable "Show empty tables" or create an account/event in Santastic Sync.</div></div>';
        return;
      }

      container.innerHTML = visible.map((t) => {
        const flashClass = changedTables.has(t.name) ? 'flashed' : '';
        let bodyHtml = '';
        if (t.rows.length === 0) {
          const colsList = t.columns.map((c) => `${c.pk ? '🔑 ' : ''}${escapeHtml(c.name)} (${escapeHtml(c.type)})`).join(' · ');
          bodyHtml = `<div class="empty-msg">0 rows · Columns: ${colsList}</div>`;
        } else {
          const ths = t.columns.map((c) => `<th class="${c.pk ? 'pk' : ''}">${c.pk ? '🔑 ' : ''}${escapeHtml(c.name)}</th>`).join('');
          const trs = t.rows.map((r) => {
            const tds = t.columns.map((c) => `<td>${formatValue(r[c.name])}</td>`).join('');
            return `<tr>${tds}</tr>`;
          }).join('');
          bodyHtml = `<div class="table-wrap"><table><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
        }
        return `
          <section class="table-card ${flashClass}">
            <div class="card-header">
              <h2>${escapeHtml(t.name)}</h2>
              <span class="count">${t.row_count} ${t.row_count === 1 ? 'row' : 'rows'}</span>
            </div>
            ${bodyHtml}
          </section>
        `;
      }).join('');
    }

    async function pollSnapshot() {
      try {
        const resp = await fetch('/api/snapshot', { cache: 'no-store' });
        if (!resp.ok) return;
        const data = await resp.json();
        const hadBaseline = Object.keys(prevFingerprints).length > 0;
        const deltas = [];
        const newlyChanged = new Set();

        for (const t of (data.tables || [])) {
          const fp = rowFingerprint(t);
          if (hadBaseline && prevFingerprints[t.name] !== fp) {
            newlyChanged.add(t.name);
            const diff = t.row_count - (prevCounts[t.name] || 0);
            if (diff > 0) deltas.push(`+${diff} in ${t.name}`);
            else if (diff < 0) deltas.push(`${diff} in ${t.name}`);
            else deltas.push(`updated ${t.name}`);
          }
          prevFingerprints[t.name] = fp;
          prevCounts[t.name] = t.row_count;
        }

        if (deltas.length > 0) {
          changedTables = newlyChanged;
          document.getElementById('delta-text').textContent =
            `${new Date().toLocaleTimeString()} — ${deltas.join(', ')}`;
        }
        latestData = data;
        render();
      } catch (_err) {
        // ignore transient refresh error
      }
    }

    document.getElementById('refresh-btn').addEventListener('click', () => void pollSnapshot());
    document.getElementById('show-empty').addEventListener('change', () => render());
    void pollSnapshot();
    setInterval(() => {
      if (document.getElementById('auto-poll').checked) {
        void pollSnapshot();
      }
    }, 1500);
  </script>
</body>
</html>
"""


class _InspectorHandler(BaseHTTPRequestHandler):
    db_path: Path = DEFAULT_DB_PATH

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Never log inspected rows or queries to stdout/files
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/snapshot":
            payload = json.dumps(read_database_snapshot(self.db_path)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if parsed.path in {"/", "/index.html"}:
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_response(404)
        self.end_headers()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run local-only read-only SQLite live inspector on 127.0.0.1."
    )
    parser.add_argument("--port", type=int, default=8085, help="Localhost port (default: 8085).")
    parser.add_argument(
        "--db",
        type=str,
        default=str(DEFAULT_DB_PATH),
        help="Path to santastic_sync.db.",
    )
    args = parser.parse_args()

    _InspectorHandler.db_path = Path(args.db)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), _InspectorHandler)
    print(
        f"Local Read-Only SQLite Inspector running at http://127.0.0.1:{args.port} "
        f"(watching {_InspectorHandler.db_path})",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
