import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..settings import APP_ROOT


def _candidate_paths() -> List[Path]:
    env_path = os.environ.get("APP_CONFIG", "").strip()
    candidates: List[Optional[Path]] = [
        APP_ROOT / "config" / "app.config.json",
        APP_ROOT / "app.config.json",
        APP_ROOT / "server" / "app.config.json",
        Path(env_path) if env_path else None,
        Path.cwd() / "app.config.json",
    ]
    seen: List[Path] = []
    for path in candidates:
        if not path:
            continue
        if path in seen:
            continue
        seen.append(path)
    return seen


def locate_config() -> Path:
    for path in _candidate_paths():
        if path.exists():
            return path
    raise FileNotFoundError(
        "app.config.json tidak ditemukan. Letakkan di 'backend/app.config.json' atau set ENV APP_CONFIG=path\\ke\\app.config.json"
    )


def read_config(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or locate_config()
    with target.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_config(data: Dict[str, Any], path: Optional[Path] = None) -> Path:
    target = path or locate_config()
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return target
