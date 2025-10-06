from typing import Optional, Dict
from dataclasses import dataclass
import time, threading

@dataclass
class SessionState:
    session_id: str
    name: str
    overlay: str
    t0: float
    print_path: Optional[str] = None
    result_file_id: Optional[int] = None

class InMemoryStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._by_id: Dict[str, SessionState] = {}
        self._last_active_id: Optional[str] = None

    def create(self, name: str, overlay: str) -> SessionState:
        with self._lock:
            sid = f"s{int(time.time()*1000)}"
            st = SessionState(session_id=sid, name=name, overlay=overlay, t0=time.time())
            self._by_id[sid] = st
            self._last_active_id = sid
            return st

    def get(self, sid: str) -> Optional[SessionState]:
        return self._by_id.get(sid)

    def last_active(self) -> Optional[SessionState]:
        return self._by_id.get(self._last_active_id) if self._last_active_id else None

    def set_print_path(self, path: str):
        with self._lock:
            if self._last_active_id and self._last_active_id in self._by_id:
                self._by_id[self._last_active_id].print_path = path

    def set_result_id(self, sid: str, file_id: int):
        with self._lock:
            if sid in self._by_id:
                self._by_id[sid].result_file_id = file_id

STORE = InMemoryStore()
