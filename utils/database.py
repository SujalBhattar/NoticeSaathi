"""SQLite persistence for notices and student action items."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(os.getenv("NOTICE_DB_PATH", "data/noticesaathi.db"))


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
    finally:
        connection.close()


def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS notices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_hash TEXT NOT NULL UNIQUE,
            filename TEXT NOT NULL,
            extracted_text TEXT NOT NULL,
            page_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            notice_id INTEGER NOT NULL REFERENCES notices(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            due_date TEXT,
            evidence TEXT DEFAULT '',
            completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """)
        db.commit()


def save_notice(file_hash: str, filename: str, extracted_text: str, page_count: int) -> int:
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO notices(file_hash,filename,extracted_text,page_count,created_at) VALUES(?,?,?,?,?)",
            (file_hash, filename, extracted_text, page_count, now),
        )
        row = db.execute("SELECT id FROM notices WHERE file_hash=?", (file_hash,)).fetchone()
        db.commit()
        return int(row["id"])


def list_notices():
    with connect() as db:
        return db.execute(
            "SELECT id, filename, page_count, created_at FROM notices ORDER BY id DESC"
        ).fetchall()


def get_notice(notice_id: int):
    with connect() as db:
        return db.execute("SELECT * FROM notices WHERE id=?", (notice_id,)).fetchone()


def add_task(notice_id: int, title: str, due_date: str | None = None, evidence: str = "") -> int:
    now = datetime.now(timezone.utc).isoformat()
    with connect() as db:
        cursor = db.execute(
            "INSERT INTO tasks(notice_id,title,due_date,evidence,created_at) VALUES(?,?,?,?,?)",
            (notice_id, title.strip(), due_date or None, evidence.strip(), now),
        )
        db.commit()
        return int(cursor.lastrowid)


def list_tasks(notice_id: int):
    with connect() as db:
        return db.execute(
            "SELECT * FROM tasks WHERE notice_id=? ORDER BY completed ASC, due_date IS NULL, due_date ASC, id DESC",
            (notice_id,),
        ).fetchall()


def list_all_tasks():
    with connect() as db:
        return db.execute(
            """SELECT tasks.*, notices.filename
               FROM tasks JOIN notices ON notices.id = tasks.notice_id
               ORDER BY completed ASC, due_date IS NULL, due_date ASC, tasks.id DESC"""
        ).fetchall()


def set_task_completed(task_id: int, completed: bool):
    with connect() as db:
        db.execute("UPDATE tasks SET completed=? WHERE id=?", (int(completed), task_id))
        db.commit()


def delete_task(task_id: int):
    with connect() as db:
        db.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        db.commit()
