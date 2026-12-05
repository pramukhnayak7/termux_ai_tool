"""Project-specific memory: summarised context stored persistently."""

from __future__ import annotations

import json
from typing import Optional

from ..database.storage import Storage


class ProjectMemory:
    """Holds long-term project facts: runtime, port, key files, test commands."""

    def __init__(self, storage: Storage, project_id: str) -> None:
        self.storage = storage
        self.project_id = project_id
        self._data: dict = {}

    def load(self) -> dict:
        project = self.storage.get_project(self.project_id)
        if project and project.get("metadata"):
            try:
                self._data = json.loads(project["metadata"])
            except json.JSONDecodeError:
                self._data = {}
        return self._data

    def save(self) -> None:
        if self.storage is not None:
            self.storage.update_project(self.project_id, metadata=self._data)

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value
        self.save()

    def update(self, values: dict) -> None:
        self._data.update(values)
        self.save()
