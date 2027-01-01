from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class JsonStore:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.history_path = data_dir / "published_news.json"
        self.executions_path = data_dir / "execution_history.json"
        self.drafts_path = data_dir / "drafts.json"

    @staticmethod
    def _read(path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        with path.open(encoding="utf-8") as stream:
            return json.load(stream)

    @staticmethod
    def _write(path: Path, value: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(value, stream, indent=2, ensure_ascii=False)
                stream.write("\n")
            os.replace(temporary_name, path)
        except Exception:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
            raise

    def history(self) -> list[dict[str, Any]]:
        return self._read(self.history_path, [])

    def save_history(self, history: list[dict[str, Any]]) -> None:
        self._write(self.history_path, history)

    def drafts(self) -> dict[str, Any]:
        return self._read(self.drafts_path, {})

    def save_drafts(self, drafts: dict[str, Any]) -> None:
        self._write(self.drafts_path, drafts)

    def record_execution(self, entry: dict[str, Any]) -> None:
        executions = self._read(self.executions_path, [])
        executions.append({**entry, "timestamp": datetime.now(timezone.utc).isoformat()})
        self._write(self.executions_path, executions[-500:])
