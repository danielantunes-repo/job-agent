import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Application, Job, LogEntry

DB_PATH = Path("data/jobs.db")


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT,
                remote INTEGER,
                description TEXT NOT NULL,
                stack_mentioned TEXT DEFAULT '[]',
                seniority_hint TEXT,
                source TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                collected_at TEXT NOT NULL,
                score INTEGER,
                score_breakdown TEXT,
                status TEXT NOT NULL DEFAULT 'collected',
                rejection_reason TEXT,
                contact_email TEXT
            );

            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL,
                job_url TEXT NOT NULL,
                job_title TEXT NOT NULL,
                company TEXT NOT NULL,
                cover_letter TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                rejection_reason TEXT,
                created_at TEXT NOT NULL,
                sent_at TEXT,
                email_to TEXT,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            );

            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                level TEXT NOT NULL,
                event TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            );
        """)


def job_url_exists(url: str) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT 1 FROM jobs WHERE url = ?", (url,)).fetchone()
        return row is not None


def insert_job(job: Job) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO jobs
               (title, company, location, remote, description, stack_mentioned,
                seniority_hint, source, url, collected_at, score, score_breakdown,
                status, rejection_reason, contact_email)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                job.title, job.company, job.location,
                int(job.remote) if job.remote is not None else None,
                job.description, json.dumps(job.stack_mentioned),
                job.seniority_hint, job.source, job.url,
                job.collected_at.isoformat(), job.score,
                json.dumps(job.score_breakdown) if job.score_breakdown else None,
                job.status, job.rejection_reason, job.contact_email,
            ),
        )
        return cursor.lastrowid


def update_job(job_id: int, **kwargs) -> None:
    if not kwargs:
        return
    sets = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values())
    if "stack_mentioned" in kwargs:
        idx = list(kwargs.keys()).index("stack_mentioned")
        values[idx] = json.dumps(values[idx])
    if "score_breakdown" in kwargs and kwargs["score_breakdown"] is not None:
        idx = list(kwargs.keys()).index("score_breakdown")
        values[idx] = json.dumps(values[idx])
    with get_conn() as conn:
        conn.execute(f"UPDATE jobs SET {sets} WHERE id = ?", values + [job_id])


def get_pending_jobs() -> list[Job]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE status = 'collected' ORDER BY score DESC"
        ).fetchall()
        return [_row_to_job(r) for r in rows]


def get_rejected_jobs() -> list[Job]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs WHERE status = 'rejected' ORDER BY collected_at DESC"
        ).fetchall()
        return [_row_to_job(r) for r in rows]


def get_all_jobs() -> list[Job]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY collected_at DESC").fetchall()
        return [_row_to_job(r) for r in rows]


def _row_to_job(row: sqlite3.Row) -> Job:
    d = dict(row)
    d["stack_mentioned"] = json.loads(d["stack_mentioned"] or "[]")
    d["score_breakdown"] = json.loads(d["score_breakdown"]) if d["score_breakdown"] else None
    d["remote"] = bool(d["remote"]) if d["remote"] is not None else None
    d["collected_at"] = datetime.fromisoformat(d["collected_at"])
    return Job(**d)


def application_exists_for_url(job_url: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM applications WHERE job_url = ?", (job_url,)
        ).fetchone()
        return row is not None


def insert_application(app: Application) -> int:
    with get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO applications
               (job_id, job_url, job_title, company, cover_letter, status,
                rejection_reason, created_at, sent_at, email_to)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                app.job_id, app.job_url, app.job_title, app.company,
                app.cover_letter, app.status, app.rejection_reason,
                app.created_at.isoformat(),
                app.sent_at.isoformat() if app.sent_at else None,
                app.email_to,
            ),
        )
        return cursor.lastrowid


def update_application_status(
    app_id: int,
    status: str,
    rejection_reason: Optional[str] = None,
    sent_at: Optional[datetime] = None,
    cover_letter: Optional[str] = None,
    email_to: Optional[str] = None,
) -> None:
    fields: dict = {"status": status}
    if rejection_reason is not None:
        fields["rejection_reason"] = rejection_reason
    if sent_at is not None:
        fields["sent_at"] = sent_at.isoformat()
    if cover_letter is not None:
        fields["cover_letter"] = cover_letter
    if email_to is not None:
        fields["email_to"] = email_to
    sets = ", ".join(f"{k} = ?" for k in fields)
    with get_conn() as conn:
        conn.execute(
            f"UPDATE applications SET {sets} WHERE id = ?",
            list(fields.values()) + [app_id],
        )


def get_pending_applications() -> list[Application]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM applications WHERE status = 'pending' ORDER BY created_at ASC"
        ).fetchall()
        return [_row_to_app(r) for r in rows]


def get_approved_applications() -> list[Application]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM applications WHERE status = 'approved' ORDER BY created_at ASC"
        ).fetchall()
        return [_row_to_app(r) for r in rows]


def get_all_applications() -> list[Application]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM applications ORDER BY created_at DESC"
        ).fetchall()
        return [_row_to_app(r) for r in rows]


def _row_to_app(row: sqlite3.Row) -> Application:
    d = dict(row)
    d["created_at"] = datetime.fromisoformat(d["created_at"])
    d["sent_at"] = datetime.fromisoformat(d["sent_at"]) if d["sent_at"] else None
    return Application(**d)


def insert_log(level: str, event: str, details: Optional[str] = None) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO logs (level, event, details, created_at) VALUES (?, ?, ?, ?)",
            (level, event, details, datetime.now().isoformat()),
        )


def get_metrics() -> dict:
    with get_conn() as conn:
        jobs_by_source = dict(
            conn.execute(
                "SELECT source, COUNT(*) FROM jobs GROUP BY source"
            ).fetchall()
        )
        jobs_by_status = dict(
            conn.execute(
                "SELECT status, COUNT(*) FROM jobs GROUP BY status"
            ).fetchall()
        )
        apps_by_status = dict(
            conn.execute(
                "SELECT status, COUNT(*) FROM applications GROUP BY status"
            ).fetchall()
        )
        rejection_reasons = dict(
            conn.execute(
                "SELECT rejection_reason, COUNT(*) FROM jobs WHERE status = 'rejected' "
                "AND rejection_reason IS NOT NULL GROUP BY rejection_reason"
            ).fetchall()
        )
    return {
        "jobs_by_source": jobs_by_source,
        "jobs_by_status": jobs_by_status,
        "apps_by_status": apps_by_status,
        "rejection_reasons": rejection_reasons,
    }
