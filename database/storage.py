"""Persistent storage layer using SQLite."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from ..database.schema import SCHEMA_SQL


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Storage:
    """Thread-safe SQLite storage for projects, messages, runs and audit."""

    def __init__(self, database_path: str = "./pocketdev.db") -> None:
        self.database_path = str(database_path)
        self._local = threading.local()
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.database_path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
            self._local.conn = conn
        return conn

    def _init_db(self) -> None:
        conn = self._conn()
        conn.executescript(SCHEMA_SQL)
        conn.commit()

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # ---- projects ----

    def create_project(
        self,
        project_id: str,
        name: str,
        path: str,
        description: str = "",
        runtime: str = "python",
        metadata: Optional[dict] = None,
    ) -> None:
        now = _now()
        self._conn().execute(
            """
            INSERT INTO projects (id, name, path, description, runtime, created_at, updated_at, metadata)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                name,
                path,
                description,
                runtime,
                now,
                now,
                json.dumps(metadata or {}),
            ),
        )
        self._conn().commit()

    def list_projects(self) -> list[dict]:
        rows = self._conn().execute(
            "SELECT * FROM projects ORDER BY updated_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_project(self, project_id: str) -> Optional[dict]:
        row = self._conn().execute(
            "SELECT * FROM projects WHERE id=?", (project_id,)
        ).fetchone()
        return dict(row) if row else None

    def get_project_by_name(self, name: str) -> Optional[dict]:
        row = self._conn().execute(
            "SELECT * FROM projects WHERE name=?", (name,)
        ).fetchone()
        return dict(row) if row else None

    def update_project(self, project_id: str, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now()
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [project_id]
        self._conn().execute(f"UPDATE projects SET {cols} WHERE id=?", vals)
        self._conn().commit()

    def delete_project(self, project_id: str) -> None:
        self._conn().execute("DELETE FROM projects WHERE id=?", (project_id,))
        self._conn().commit()

    # ---- messages ----

    def add_message(
        self,
        project_id: str,
        role: str,
        content: Optional[str] = None,
        tool_calls: Optional[list] = None,
        tool_call_id: Optional[str] = None,
        token_count: Optional[int] = None,
    ) -> int:
        cur = self._conn().execute(
            """
            INSERT INTO messages (project_id, role, content, tool_calls, tool_call_id, token_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                role,
                content,
                json.dumps(tool_calls) if tool_calls is not None else None,
                tool_call_id,
                token_count,
                _now(),
            ),
        )
        self._conn().commit()
        return cur.lastrowid

    def get_messages(self, project_id: str, limit: Optional[int] = None) -> list[dict]:
        q = "SELECT * FROM messages WHERE project_id=? ORDER BY id ASC"
        params: list = [project_id]
        if limit is not None:
            q += " LIMIT ?"
            params.append(limit)
        rows = self._conn().execute(q, params).fetchall()
        return [dict(r) for r in rows]

    # ---- runs ----

    def create_run(
        self, project_id: str, user_request: str
    ) -> int:
        cur = self._conn().execute(
            """
            INSERT INTO runs (project_id, user_request, status, iterations, started_at)
            VALUES (?, ?, 'running', 0, ?)
            """,
            (project_id, user_request, _now()),
        )
        self._conn().commit()
        return cur.lastrowid

    def update_run(self, run_id: int, **fields: Any) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [run_id]
        self._conn().execute(f"UPDATE runs SET {cols} WHERE id=?", vals)
        self._conn().commit()

    # ---- audit ----

    def audit(
        self,
        action: str,
        project_id: Optional[str] = None,
        actor: str = "agent",
        details: Optional[dict] = None,
    ) -> None:
        self._conn().execute(
            """
            INSERT INTO audit_log (project_id, action, actor, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (project_id, action, actor, json.dumps(details or {}), _now()),
        )
        self._conn().commit()

    # ---- tool executions ----

    def log_tool_execution(
        self,
        tool_name: str,
        arguments: Optional[dict] = None,
        result: Optional[dict] = None,
        exit_code: Optional[int] = None,
        duration_ms: Optional[int] = None,
        run_id: Optional[int] = None,
        project_id: Optional[str] = None,
    ) -> None:
        self._conn().execute(
            """
            INSERT INTO tool_executions
                (run_id, project_id, tool_name, arguments, result, exit_code, duration_ms, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                project_id,
                tool_name,
                json.dumps(arguments or {}),
                json.dumps(result or {}),
                exit_code,
                duration_ms,
                _now(),
            ),
        )
        self._conn().commit()
