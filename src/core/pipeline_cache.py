from __future__ import annotations

from datetime import UTC
from datetime import datetime
from pathlib import Path
from typing import Any

from src.core.config import CACHE_DIR
from src.core.storage import ensure_directory
from src.core.storage import read_json
from src.core.storage import write_json


def path_signature(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"path": path.as_posix(), "exists": False}
    stat = path.stat()
    return {
        "path": path.as_posix(),
        "exists": True,
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
    }


def collection_signature(paths: list[Path]) -> list[dict[str, Any]]:
    return [path_signature(path) for path in sorted(paths, key=lambda item: item.as_posix())]


def stage_is_current(
    stage_name: str,
    inputs: dict[str, Any],
    output_paths: list[Path],
) -> bool:
    state_path = _state_path(stage_name)
    if not state_path.exists() or any(not path.exists() for path in output_paths):
        return False
    payload = read_json(state_path)
    return payload.get("inputs") == inputs


def update_stage_state(
    stage_name: str,
    inputs: dict[str, Any],
    output_paths: list[Path],
    metadata: dict[str, Any] | None = None,
) -> Path:
    ensure_directory(CACHE_DIR)
    payload = {
        "stage_name": stage_name,
        "updated_at": datetime.now(UTC).isoformat(),
        "inputs": inputs,
        "outputs": [path.as_posix() for path in output_paths],
        "metadata": metadata or {},
    }
    return write_json(_state_path(stage_name), payload)


def _state_path(stage_name: str) -> Path:
    return CACHE_DIR / f"{stage_name}.json"
