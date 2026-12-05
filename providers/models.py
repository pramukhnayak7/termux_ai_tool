"""Tool definitions (JSON schemas) for the PocketDev agent.

These schemas are sent to the model so it can request tool calls.
"""

from __future__ import annotations

from typing import Any

# Common reusable schema pieces
_PATH_SCHEMA = {
    "type": "string",
    "description": "Path relative to the current project directory.",
}

_COMMAND_SCHEMA = {
    "type": "string",
    "description": "Shell command to execute.",
}

_FILE_CONTENT_SCHEMA = {
    "type": "string",
    "description": "File content to write.",
}

_TOOLS: dict[str, dict[str, Any]] = {}

# =====================================================================
# Filesystem tools
# =====================================================================
_TOOLS["create_file"] = {
    "type": "function",
    "function": {
        "name": "create_file",
        "description": "Create a new file with given content. Fails if the file already exists unless overwrite is true.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": _PATH_SCHEMA,
                "content": _FILE_CONTENT_SCHEMA,
                "overwrite": {
                    "type": "boolean",
                    "description": "Overwrite if file exists (default false).",
                    "default": False,
                },
            },
            "required": ["path", "content"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["read_file"] = {
    "type": "function",
    "function": {
        "name": "read_file",
        "description": "Read and return the contents of a file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": _PATH_SCHEMA,
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["edit_file"] = {
    "type": "function",
    "function": {
        "name": "edit_file",
        "description": "Replace occurrences of old_string with new_string in a file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": _PATH_SCHEMA,
                "old_string": {
                    "type": "string",
                    "description": "Exact text to replace.",
                },
                "new_string": {
                    "type": "string",
                    "description": "Replacement text.",
                },
                "replace_all": {
                    "type": "boolean",
                    "description": "Replace all occurrences (default false).",
                    "default": False,
                },
            },
            "required": ["path", "old_string", "new_string"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["delete_file"] = {
    "type": "function",
    "function": {
        "name": "delete_file",
        "description": "Delete a file.",
        "parameters": {
            "type": "object",
            "properties": {"path": _PATH_SCHEMA},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["list_directory"] = {
    "type": "function",
    "function": {
        "name": "list_directory",
        "description": "List files and directories in a directory (default: project root).",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path relative to project root (default '.').",
                    "default": ".",
                },
            },
            "additionalProperties": False,
        },
    },
}

_TOOLS["search_files"] = {
    "type": "function",
    "function": {
        "name": "search_files",
        "description": "Search for files matching a name pattern under the project.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern (e.g. '**/*.py').",
                },
                "path": _PATH_SCHEMA,
            },
            "required": ["pattern"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["move_file"] = {
    "type": "function",
    "function": {
        "name": "move_file",
        "description": "Move or rename a file/directory within the project.",
        "parameters": {
            "type": "object",
            "properties": {
                "source": _PATH_SCHEMA,
                "destination": _PATH_SCHEMA,
            },
            "required": ["source", "destination"],
            "additionalProperties": False,
        },
    },
}

# =====================================================================
# Terminal tools
# =====================================================================
_TOOLS["run_command"] = {
    "type": "function",
    "function": {
        "name": "run_command",
        "description": "Run a shell command in the project directory. Captures stdout/stderr and exit code.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": _COMMAND_SCHEMA,
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 120).",
                    "default": 120,
                },
            },
            "required": ["command"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["install_package"] = {
    "type": "function",
    "function": {
        "name": "install_package",
        "description": "Install a package using the appropriate package manager (pip/npm/go install).",
        "parameters": {
            "type": "object",
            "properties": {
                "package": {
                    "type": "string",
                    "description": "Package name or requirement spec (e.g. 'flask', 'express@4').",
                },
                "manager": {
                    "type": "string",
                    "description": "Package manager: pip, npm, go (default auto-detect).",
                    "default": "auto",
                },
            },
            "required": ["package"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["execute_python"] = {
    "type": "function",
    "function": {
        "name": "execute_python",
        "description": "Execute a Python snippet in the project directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python source code to execute.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 60).",
                    "default": 60,
                },
            },
            "required": ["code"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["execute_node"] = {
    "type": "function",
    "function": {
        "name": "execute_node",
        "description": "Execute a Node.js snippet in the project directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "JavaScript source code to execute.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 60).",
                    "default": 60,
                },
            },
            "required": ["code"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["execute_go"] = {
    "type": "function",
    "function": {
        "name": "execute_go",
        "description": "Execute a Go snippet (as a temp program) in the project directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Go source code (package main) to execute.",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 60).",
                    "default": 60,
                },
            },
            "required": ["code"],
            "additionalProperties": False,
        },
    },
}

# =====================================================================
# Development tools
# =====================================================================
_TOOLS["create_project"] = {
    "type": "function",
    "function": {
        "name": "create_project",
        "description": "Create a new PocketDev project workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Project name (slug).",
                },
                "description": {
                    "type": "string",
                    "description": "Human-readable description.",
                    "default": "",
                },
                "runtime": {
                    "type": "string",
                    "description": "Primary runtime: python, node, go, mixed.",
                    "default": "python",
                },
            },
            "required": ["name"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["inspect_project"] = {
    "type": "function",
    "function": {
        "name": "inspect_project",
        "description": "Inspect the current project: files, structure, metadata, detected runtime/port.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory to inspect relative to project root (default '.').",
                    "default": ".",
                },
            },
            "additionalProperties": False,
        },
    },
}

_TOOLS["run_tests"] = {
    "type": "function",
    "function": {
        "name": "run_tests",
        "description": "Run the project's test suite (auto-detects pytest/node test/go test).",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Override test command (default auto-detect).",
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default 120).",
                    "default": 120,
                },
            },
            "additionalProperties": False,
        },
    },
}

_TOOLS["start_server"] = {
    "type": "function",
    "function": {
        "name": "start_server",
        "description": "Start a development server for the project (detects framework/port).",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Override start command (default auto-detect).",
                },
                "port": {
                    "type": "integer",
                    "description": "Expected port (default auto-detect).",
                },
            },
            "additionalProperties": False,
        },
    },
}

_TOOLS["stop_server"] = {
    "type": "function",
    "function": {
        "name": "stop_server",
        "description": "Stop the running development server for the current project.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

_TOOLS["inspect_server_logs"] = {
    "type": "function",
    "function": {
        "name": "inspect_server_logs",
        "description": "Read recent server logs.",
        "parameters": {
            "type": "object",
            "properties": {
                "lines": {
                    "type": "integer",
                    "description": "Number of recent lines (default 50).",
                    "default": 50,
                },
            },
            "additionalProperties": False,
        },
    },
}

# =====================================================================
# Git tools
# =====================================================================
_TOOLS["git_status"] = {
    "type": "function",
    "function": {
        "name": "git_status",
        "description": "Show git working tree status.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

_TOOLS["git_diff"] = {
    "type": "function",
    "function": {
        "name": "git_diff",
        "description": "Show git diff of tracked changes.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

_TOOLS["git_commit"] = {
    "type": "function",
    "function": {
        "name": "git_commit",
        "description": "Commit all staged changes with a message.",
        "parameters": {
            "type": "object",
            "properties": {
                "message": {
                    "type": "string",
                    "description": "Commit message.",
                },
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["git_log"] = {
    "type": "function",
    "function": {
        "name": "git_log",
        "description": "Show recent git commit history.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Number of commits (default 10).",
                    "default": 10,
                },
            },
            "additionalProperties": False,
        },
    },
}

_TOOLS["git_rollback"] = {
    "type": "function",
    "function": {
        "name": "git_rollback",
        "description": "Rollback to a previous commit (destructive).",
        "parameters": {
            "type": "object",
            "properties": {
                "commit": {
                    "type": "string",
                    "description": "Commit hash to reset to.",
                },
            },
            "required": ["commit"],
            "additionalProperties": False,
        },
    },
}

# =====================================================================
# Deployment tools
# =====================================================================
_TOOLS["expose_port"] = {
    "type": "function",
    "function": {
        "name": "expose_port",
        "description": "Expose a local port to the public internet via Cloudflare Tunnel.",
        "parameters": {
            "type": "object",
            "properties": {
                "port": {
                    "type": "integer",
                    "description": "Local port to expose.",
                },
            },
            "required": ["port"],
            "additionalProperties": False,
        },
    },
}

_TOOLS["stop_tunnel"] = {
    "type": "function",
    "function": {
        "name": "stop_tunnel",
        "description": "Stop the running Cloudflare Tunnel.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

_TOOLS["get_public_url"] = {
    "type": "function",
    "function": {
        "name": "get_public_url",
        "description": "Get the public URL of the active tunnel.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}

_TOOLS["tunnel_status"] = {
    "type": "function",
    "function": {
        "name": "tunnel_status",
        "description": "Check Cloudflare Tunnel status.",
        "parameters": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
}


def get_all_tools() -> list[dict[str, Any]]:
    """Return the full list of tool schemas for the model."""
    return list(_TOOLS.values())


def get_tool_schema(name: str) -> dict[str, Any] | None:
    """Return a single tool schema by name."""
    return _TOOLS.get(name)
