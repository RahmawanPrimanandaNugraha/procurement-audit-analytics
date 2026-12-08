"""Register bukti dan alur verifikasi pengecualian berbasis SQLite lokal.

Database dan berkas bukti dibuat pada direktori user_data saat aplikasi digunakan.
Berkas disimpan berdasarkan SHA-256 untuk mendeteksi duplikasi dan memeriksa integritas.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

STATUSES = (
    "Belum Diverifikasi",
    "Sedang Diverifikasi",
    "Terverifikasi",
    "Tidak Terbukti",
)
MAX_EVIDENCE_BYTES = 50 * 1024 * 1024


def default_store_path(project_root: str | Path) -> Path:
    configured = os.environ.get("PROCUREMENT_AUDIT_STORE")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(project_root) / "user_data" / "evidence_register.sqlite3"


@contextmanager
def _connect(db_path: str | Path) -> Iterator[sqlite3.Connection]:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def initialize_store(db_path: str | Path) -> None:
    with _connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS exception_cases (
                case_id TEXT PRIMARY KEY,
                procedure_id TEXT NOT NULL,
                object_id TEXT NOT NULL,
                object_name TEXT NOT NULL DEFAULT '',
                unit_name TEXT NOT NULL DEFAULT '',
                detail TEXT NOT NULL DEFAULT '',
                risk_level TEXT NOT NULL DEFAULT '',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Belum Diverifikasi',
                auditor_note TEXT NOT NULL DEFAULT '',
                entity_response TEXT NOT NULL DEFAULT '',
                verification_conclusion TEXT NOT NULL DEFAULT '',
                verified_by TEXT NOT NULL DEFAULT '',
                verified_at TEXT
            );

            CREATE TABLE IF NOT EXISTS evidence_items (
                evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                evidence_ref TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                relative_path TEXT NOT NULL,
                content_type TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                collected_by TEXT NOT NULL DEFAULT '',
                collected_at TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                FOREIGN KEY(case_id) REFERENCES exception_cases(case_id)
            );

            CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence_items(case_id);
            CREATE INDEX IF NOT EXISTS idx_cases_status ON exception_cases(status);

            CREATE TABLE IF NOT EXISTS audit_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                actor TEXT NOT NULL DEFAULT '',
                event_at TEXT NOT NULL,
                event_detail TEXT NOT NULL DEFAULT '',
                FOREIGN KEY(case_id) REFERENCES exception_cases(case_id)
            );
            """
        )


def make_case_id(procedure_id: str, object_id: str, object_name: str, detail: str) -> str:
    payload = json.dumps(
        [procedure_id, object_id, object_name, detail],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return "EXC-" + hashlib.sha256(payload).hexdigest()[:16].upper()


def sync_exception_cases(db_path: str | Path, cases: Iterable[dict]) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    initialize_store(db_path)
    with _connect(db_path) as conn:
        for case in cases:
            case_id = case["case_id"]
            conn.execute(
                """
                INSERT INTO exception_cases (
                    case_id, procedure_id, object_id, object_name, unit_name, detail,
                    risk_level, first_seen_at, last_seen_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(case_id) DO UPDATE SET
                    last_seen_at=excluded.last_seen_at,
                    risk_level=excluded.risk_level
                """,
                (
                    case_id,
                    case["procedure_id"],
                    case["object_id"],
                    case.get("object_name", ""),
                    case.get("unit_name", ""),
                    case.get("detail", ""),
                    case.get("risk_level", ""),
                    now,
                    now,
                ),
            )


def list_cases(db_path: str | Path) -> list[dict]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT c.*,
                   (SELECT COUNT(*) FROM evidence_items e WHERE e.case_id=c.case_id) AS evidence_count
            FROM exception_cases c
            ORDER BY
                CASE c.status
                    WHEN 'Belum Diverifikasi' THEN 0
                    WHEN 'Sedang Diverifikasi' THEN 1
                    WHEN 'Terverifikasi' THEN 2
                    ELSE 3
                END,
                c.procedure_id, c.object_id
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_case(db_path: str | Path, case_id: str) -> dict | None:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT c.*,
                   (SELECT COUNT(*) FROM evidence_items e WHERE e.case_id=c.case_id) AS evidence_count
            FROM exception_cases c WHERE c.case_id=?
            """,
            (case_id,),
        ).fetchone()
        return dict(row) if row else None


def update_verification(
    db_path: str | Path,
    case_id: str,
    status: str,
    auditor_note: str,
    entity_response: str,
    conclusion: str,
    verified_by: str,
) -> None:
    if status not in STATUSES:
        raise ValueError(f"Status verifikasi harus salah satu dari: {', '.join(STATUSES)}")
    initialize_store(db_path)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    is_final = status in {"Terverifikasi", "Tidak Terbukti"}
    verified_at = now if is_final else None
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE exception_cases
            SET status=?, auditor_note=?, entity_response=?, verification_conclusion=?,
                verified_by=?, verified_at=?
            WHERE case_id=?
            """,
            (
                status,
                auditor_note.strip(),
                entity_response.strip(),
                conclusion.strip(),
                verified_by.strip(),
                verified_at,
                case_id,
            ),
        )
        if cur.rowcount != 1:
            raise KeyError(f"Kasus pengecualian tidak ditemukan: {case_id}")
        conn.execute(
            """
            INSERT INTO audit_events(case_id, event_type, actor, event_at, event_detail)
            VALUES (?, 'VERIFICATION_UPDATED', ?, ?, ?)
            """,
            (
                case_id,
                verified_by.strip(),
                now,
                json.dumps(
                    {"status": status, "conclusion": conclusion.strip()},
                    ensure_ascii=False,
                ),
            ),
        )


def _safe_filename(filename: str) -> str:
    name = Path(filename or "evidence.bin").name
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return safe[:120] or "evidence.bin"


def add_evidence(
    db_path: str | Path,
    evidence_root: str | Path,
    case_id: str,
    filename: str,
    content: bytes,
    content_type: str = "",
    description: str = "",
    collected_by: str = "",
    evidence_ref: str = "",
) -> dict:
    if not content:
        raise ValueError("Berkas bukti kosong.")
    if len(content) > MAX_EVIDENCE_BYTES:
        raise ValueError(f"Ukuran berkas melebihi batas {MAX_EVIDENCE_BYTES // (1024 * 1024)} MB.")
    digest = hashlib.sha256(content).hexdigest()
    safe_name = _safe_filename(filename)
    stored_name = f"{digest}_{safe_name}"
    root = Path(evidence_root).resolve()
    folder = root / digest[:2]
    folder.mkdir(parents=True, exist_ok=True)
    destination = (folder / stored_name).resolve()
    if root not in destination.parents:
        raise ValueError("Nama berkas tidak valid.")
    if not destination.exists():
        destination.write_bytes(content)

    initialize_store(db_path)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    relative_path = destination.relative_to(root).as_posix()
    try:
        with _connect(db_path) as conn:
            case = conn.execute(
                "SELECT case_id FROM exception_cases WHERE case_id=?",
                (case_id,),
            ).fetchone()
            if not case:
                raise KeyError(f"Kasus pengecualian tidak ditemukan: {case_id}")
            existing = conn.execute(
                """
                SELECT * FROM evidence_items
                WHERE case_id=? AND sha256=? AND evidence_ref=?
                """,
                (case_id, digest, evidence_ref.strip()),
            ).fetchone()
            if existing:
                return dict(existing)
            cur = conn.execute(
                """
                INSERT INTO evidence_items (
                    case_id, evidence_ref, original_filename, stored_filename,
                    relative_path, content_type, description, collected_by,
                    collected_at, size_bytes, sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    evidence_ref.strip(),
                    safe_name,
                    stored_name,
                    relative_path,
                    content_type,
                    description.strip(),
                    collected_by.strip(),
                    now,
                    len(content),
                    digest,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events(case_id, event_type, actor, event_at, event_detail)
                VALUES (?, 'EVIDENCE_ADDED', ?, ?, ?)
                """,
                (
                    case_id,
                    collected_by.strip(),
                    now,
                    json.dumps(
                        {"evidence_ref": evidence_ref.strip(), "filename": safe_name, "sha256": digest},
                        ensure_ascii=False,
                    ),
                ),
            )
            row = conn.execute(
                "SELECT * FROM evidence_items WHERE evidence_id=?",
                (cur.lastrowid,),
            ).fetchone()
            return dict(row)
    except Exception:
        # Keep the content-addressed file only if it is referenced by the DB.
        with _connect(db_path) as conn:
            referenced = conn.execute(
                "SELECT 1 FROM evidence_items WHERE sha256=? LIMIT 1",
                (digest,),
            ).fetchone()
        if not referenced and destination.exists():
            destination.unlink()
        raise


def list_evidence(db_path: str | Path, case_id: str) -> list[dict]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM evidence_items WHERE case_id=? ORDER BY evidence_id DESC",
            (case_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def verify_evidence_integrity(evidence_root: str | Path, item: dict) -> dict:
    root = Path(evidence_root).resolve()
    path = (root / item["relative_path"]).resolve()
    if root not in path.parents or not path.is_file():
        return {
            "valid": False,
            "actual_sha256": None,
            "message": "File bukti tidak ditemukan atau path tidak valid.",
        }
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    valid = digest == item["sha256"]
    return {
        "valid": valid,
        "actual_sha256": digest,
        "message": "Hash cocok." if valid else "Hash tidak cocok. File mungkin berubah atau rusak.",
    }


def list_events(db_path: str | Path, case_id: str) -> list[dict]:
    initialize_store(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE case_id=? ORDER BY event_id DESC",
            (case_id,),
        ).fetchall()
        return [dict(row) for row in rows]
