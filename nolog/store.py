import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from nolog.templates import to_template


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db(db_path: Path) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL,
                root TEXT NOT NULL,
                fault TEXT NOT NULL,
                severity TEXT NOT NULL,
                confidence REAL NOT NULL,
                chain_json TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                templates_json TEXT NOT NULL,
                result_json TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                correct_root TEXT NOT NULL,
                correct_fault TEXT NOT NULL,
                note TEXT NOT NULL,
                FOREIGN KEY(incident_id) REFERENCES incidents(id)
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS baseline_templates (
                template TEXT PRIMARY KEY
            );
            """
        )


def save_baseline(db_path: Path, messages: list[str]) -> int:
    init_db(db_path)
    templates = sorted({to_template(m) for m in messages if m.strip()})
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM baseline_templates;")
        conn.executemany(
            "INSERT OR IGNORE INTO baseline_templates(template) VALUES (?);",
            [(t,) for t in templates],
        )
    return len(templates)


def get_new_templates(db_path: Path, messages: list[str]) -> list[str]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT template FROM baseline_templates;").fetchall()
    if not rows:
        return []
    known = {r["template"] for r in rows}
    current = sorted({to_template(m) for m in messages if m.strip()})
    return [t for t in current if t not in known]


def save_incident(db_path: Path, result: dict) -> int:
    init_db(db_path)
    templates = sorted({to_template(l["msg"]) for l in result.get("lines", []) if not l.get("is_unknown")})
    now = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO incidents (
                created_at, status, root, fault, severity, confidence,
                chain_json, evidence_json, templates_json, result_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                now,
                result["status"],
                result["root"],
                result["fault"],
                result["severity"],
                float(result["confidence"]),
                json.dumps(result.get("chain", [])),
                json.dumps(result.get("evidence", [])),
                json.dumps(templates),
                json.dumps(result),
            ),
        )
        return int(cur.lastrowid)


def list_incidents(db_path: Path, limit: int = 50) -> list[dict]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, status, root, fault, severity, confidence FROM incidents ORDER BY id DESC LIMIT ?;",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_incident(db_path: Path, incident_id: int) -> dict | None:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?;", (incident_id,)).fetchone()
        if not row:
            return None
        fb_rows = conn.execute(
            "SELECT id, created_at, correct_root, correct_fault, note FROM feedback WHERE incident_id = ? ORDER BY id DESC;",
            (incident_id,),
        ).fetchall()
    data = json.loads(row["result_json"])
    data["id"] = row["id"]
    data["created_at"] = row["created_at"]
    data["feedback"] = [dict(f) for f in fb_rows]
    return data


def find_similar_incidents(db_path: Path, messages: list[str], exclude_id: int | None = None, limit: int = 3) -> list[dict]:
    init_db(db_path)
    current = {to_template(m) for m in messages if m.strip()}
    if not current:
        return []
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, root, fault, severity, templates_json FROM incidents ORDER BY id DESC LIMIT 100;"
        ).fetchall()
    scored: list[tuple[int, dict]] = []
    for r in rows:
        if exclude_id is not None and r["id"] == exclude_id:
            continue
        past = set(json.loads(r["templates_json"]))
        overlap = len(current & past)
        if overlap > 0:
            scored.append(
                (
                    overlap,
                    {
                        "id": r["id"],
                        "created_at": r["created_at"],
                        "root": r["root"],
                        "fault": r["fault"],
                        "severity": r["severity"],
                        "shared_templates": overlap,
                    },
                )
            )
    scored.sort(key=lambda x: -x[0])
    return [item for _, item in scored[:limit]]


def save_feedback(db_path: Path, incident_id: int, correct_root: str, correct_fault: str, note: str) -> int:
    init_db(db_path)
    now = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO feedback (incident_id, created_at, correct_root, correct_fault, note)
            VALUES (?, ?, ?, ?, ?);
            """,
            (incident_id, now, correct_root, correct_fault, note),
        )
        return int(cur.lastrowid)
