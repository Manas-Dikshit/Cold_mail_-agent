"""
logger.py
----------
Permanent SQLite-backed history log. This single file is what powers:
  - Duplicate prevention across ALL campaigns, forever
  - Resuming an interrupted campaign
  - The audit trail / reporting

One local file, zero extra credentials.
"""

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id TEXT PRIMARY KEY,
    name TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS email_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT,
    brand_name TEXT,
    contact_name TEXT,
    email TEXT,
    subject TEXT,
    status TEXT,        -- 'sent' | 'failed' | 'skipped'
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    sent_time TEXT
);

CREATE INDEX IF NOT EXISTS idx_email_status ON email_log(email, status);
"""


class HistoryLog:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_schema()

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def start_campaign(self, name: str) -> str:
        campaign_id = str(uuid.uuid4())[:8]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO campaigns (campaign_id, name, created_at) VALUES (?, ?, ?)",
                (campaign_id, name, datetime.now(timezone.utc).isoformat()),
            )
        return campaign_id

    def get_already_contacted(self) -> set[str]:
        """Every email that has ever been successfully sent to, across all campaigns."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT email FROM email_log WHERE status = 'sent'"
            ).fetchall()
        return {r[0].lower() for r in rows}

    def record(self, campaign_id: str, recipient: dict, status: str,
               subject: str = "", error_message: str = "", retry_count: int = 0):
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO email_log
                   (campaign_id, brand_name, contact_name, email, subject,
                    status, error_message, retry_count, sent_time)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    campaign_id,
                    recipient.get("Brand Name", ""),
                    recipient.get("Contact Name", ""),
                    recipient.get("Email Address", ""),
                    subject,
                    status,
                    error_message,
                    retry_count,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def campaign_stats(self, campaign_id: str) -> dict:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) FROM email_log WHERE campaign_id = ? GROUP BY status",
                (campaign_id,),
            ).fetchall()
        stats = {"sent": 0, "failed": 0, "skipped": 0}
        for status, count in rows:
            stats[status] = count
        return stats

    def sent_today_count(self) -> int:
        """How many emails already sent today (across campaigns) — for the daily cap."""
        today = datetime.now(timezone.utc).date().isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM email_log WHERE status = 'sent' AND sent_time LIKE ?",
                (f"{today}%",),
            ).fetchone()
        return row[0] if row else 0

    def get_campaign_failures(self, campaign_id: str) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM email_log WHERE campaign_id = ? AND status = 'failed'",
                (campaign_id,),
            ).fetchall()
        return [dict(r) for r in rows]
