"""Audit logging helpers."""

from __future__ import annotations

from typing import Optional

from ..database.storage import Storage


class AuditLogger:
    """Thin wrapper around Storage.audit with redaction support."""

    def __init__(self, storage: Storage, config_redactor=None) -> None:
        self.storage = storage
        self.redactor = config_redactor

    def log(
        self,
        action: str,
        project_id: Optional[str] = None,
        actor: str = "agent",
        details: Optional[dict] = None,
    ) -> None:
        if self.redactor is not None and details is not None:
            details = {
                k: self.redactor.redact(str(v)) if isinstance(v, str) else v
                for k, v in details.items()
            }
        self.storage.audit(action=action, project_id=project_id, actor=actor, details=details)

    def tool(
        self,
        tool_name: str,
        project_id: Optional[str] = None,
        run_id: Optional[int] = None,
        arguments: Optional[dict] = None,
        result: Optional[dict] = None,
        exit_code: Optional[int] = None,
        duration_ms: Optional[int] = None,
        actor: str = "agent",
    ) -> None:
        if self.redactor is not None:
            if arguments is not None:
                arguments = {
                    k: self.redactor.redact(str(v)) if isinstance(v, str) else v
                    for k, v in arguments.items()
                }
            if result is not None:
                result = {
                    k: self.redactor.redact(str(v)) if isinstance(v, str) else v
                    for k, v in result.items()
                }
        self.storage.log_tool_execution(
            tool_name=tool_name,
            arguments=arguments,
            result=result,
            exit_code=exit_code,
            duration_ms=duration_ms,
            run_id=run_id,
            project_id=project_id,
        )
        self.storage.audit(
            action=f"tool:{tool_name}",
            project_id=project_id,
            actor=actor,
            details={
                "arguments": arguments,
                "result": result,
                "exit_code": exit_code,
                "duration_ms": duration_ms,
            },
        )
