"""SQLite schema for PocketDev persistent storage."""

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- Projects (workspaces)
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    path TEXT NOT NULL UNIQUE,
    description TEXT,
    runtime TEXT DEFAULT 'python',   -- python | node | go | mixed
    port INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    metadata TEXT  -- JSON
);

-- Conversation messages per project
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    role TEXT NOT NULL,              -- user | assistant | tool | system
    content TEXT,
    tool_calls TEXT,                 -- JSON
    tool_call_id TEXT,
    token_count INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

-- Agent runs / iterations
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    user_request TEXT NOT NULL,
    status TEXT NOT NULL,            -- planning | running | completed | failed | cancelled
    iterations INTEGER DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    error TEXT,
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

-- Audit log (security)
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT,
    action TEXT NOT NULL,
    actor TEXT DEFAULT 'agent',
    details TEXT,                    -- JSON, redacted
    created_at TEXT NOT NULL
);

-- Tool executions
CREATE TABLE IF NOT EXISTS tool_executions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER,
    project_id TEXT,
    tool_name TEXT NOT NULL,
    arguments TEXT,                  -- JSON, redacted
    result TEXT,                     -- JSON, redacted
    exit_code INTEGER,
    duration_ms INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY(run_id) REFERENCES runs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_project ON messages(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_log(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_tool_exec_project ON tool_executions(project_id, created_at);
"""
