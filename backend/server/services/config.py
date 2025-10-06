import json
from pathlib import Path
from typing import Any, Dict
from ..settings import APP_ROOT
from .config_store import locate_config

try:
    CONFIG_PATH = locate_config()
except FileNotFoundError:
    CONFIG_PATH = APP_ROOT / "app.config.json"

class HotConfig:
    def __init__(self, path: Path):
        self.path = path
        self._mtime = 0.0
        self._data: Dict[str, Any] = {}
        self.reload(force=True)

    def reload(self, force=False):
        m = self.path.stat().st_mtime if self.path.exists() else 0.0
        if force or m != self._mtime:
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
            self._mtime = m

    def get(self) -> Dict[str, Any]:
        self.reload()
        return self._data

CONFIG = HotConfig(CONFIG_PATH)
