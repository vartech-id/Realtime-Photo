# backend/server/services/watch.py
import threading
import time
from pathlib import Path
from typing import Optional
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from ..services.config import CONFIG
from ..services.files import wait_stable_file
from ..services.overlay import bake_result
from ..services.focus import to_web
from ..models import STORE

IMG_EXTS = (".jpg", ".jpeg")

def _is_image(p: Path) -> bool:
    try:
        return p.suffix.lower() in IMG_EXTS
    except Exception:
        return False

class _WatchHandler(FileSystemEventHandler):
    def __init__(self, prints_dir: Path, interval_ms: int, timeout_sec: int, match_window_sec: int, focus_back_on_detect: bool):
        super().__init__()
        self.prints_dir = Path(prints_dir)
        self.interval_ms = interval_ms
        self.timeout_sec = timeout_sec
        self.match_window_sec = match_window_sec
        self.focus_back_on_detect = focus_back_on_detect
        self._lock = threading.Lock()
        self._pending = {}  # path -> last_event_time

        # single worker thread
        self._stop = False
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()

    def on_created(self, event):
        if event.is_directory: 
            return
        p = Path(event.src_path)
        if _is_image(p):
            with self._lock:
                self._pending[str(p)] = time.time()

    def on_modified(self, event):
        if event.is_directory:
            return
        p = Path(event.src_path)
        if _is_image(p):
            with self._lock:
                self._pending[str(p)] = time.time()

    def stop(self):
        self._stop = True
        try:
            self._worker.join(timeout=2.0)
        except Exception:
            pass

    def _loop(self):
        # simple “debounce” + stabilization worker
        while not self._stop:
            work: Optional[str] = None
            with self._lock:
                # ambil satu path yang “cukup lama” (>= 0.3s sejak event terakhir)
                now = time.time()
                for k, ts in list(self._pending.items()):
                    if (now - ts) >= 0.3:
                        work = k
                        del self._pending[k]
                        break
            if not work:
                time.sleep(0.1)
                continue
            try:
                self._process(Path(work))
            except Exception as e:
                # jangan biarkan exception mematikan thread
                print(f"[WATCH] ERROR processing {work}: {e}")

    # --- core: pilih sesi & bake ---
    def _process(self, img_path: Path):
        if not img_path.exists():
            return
        cfg = CONFIG.get()
        # tunggu stabil
        if not wait_stable_file(img_path, timeout=self.timeout_sec, interval=self.interval_ms/1000.0):
            print(f"[WATCH] skip unstable {img_path}")
            return

        # pilih sesi target: aktif & belum punya result, match mtime terhadap t0
        st = STORE.last_active()
        if not st:
            print(f"[WATCH] no active session for {img_path.name}")
            return
        if getattr(st, "result_file_id", None):
            print(f"[WATCH] active session already has result, ignore {img_path.name}")
            return

        try:
            mtime = img_path.stat().st_mtime
        except Exception:
            mtime = time.time()

        # heuristik waktu
        t0 = getattr(st, "t0", 0)
        if t0 and mtime < (t0 - 1):
            print(f"[WATCH] file older than session t0, ignore {img_path.name}")
            return
        if t0 and (mtime - t0) > self.match_window_sec:
            print(f"[WATCH] file too far from session t0 (> {self.match_window_sec}s), ignore {img_path.name}")
            return

        # cocok → bake
        file_id, out_path = bake_result(img_path, st.overlay, st.name)
        STORE.set_result_id(st.session_id, file_id)
        print(f"[WATCH] BAKED sid={st.session_id} file_id={file_id} -> {out_path}")

        # opsional: kembalikan web ke depan jika diminta (fallback kalau webhook tidak datang)
        if self.focus_back_on_detect:
            try:
                to_web()
            except Exception:
                pass


class PrintsWatcher:
    def __init__(self):
        self._observer: Optional[Observer] = None
        self._handler: Optional[_WatchHandler] = None

    def start(self):
        cfg = CONFIG.get()
        watch_cfg = cfg.get("watch", {})
        if not watch_cfg.get("enabled", True):
            print("[WATCH] disabled via config")
            return

        prints_dir = Path(cfg["dslr_prints_dir"])
        prints_dir.mkdir(parents=True, exist_ok=True)

        self._handler = _WatchHandler(
            prints_dir=prints_dir,
            interval_ms=int(watch_cfg.get("interval_ms", 350)),
            timeout_sec=int(watch_cfg.get("timeout_sec", 20)),
            match_window_sec=int(watch_cfg.get("match_window_sec", 300)),
            focus_back_on_detect=bool(watch_cfg.get("focus_back_on_detect", True)),
        )
        self._observer = Observer()
        self._observer.schedule(self._handler, str(prints_dir), recursive=False)
        self._observer.start()
        print(f"[WATCH] started on {prints_dir}")

    def stop(self):
        if self._observer:
            try:
                self._observer.stop()
                self._observer.join(timeout=2.0)
            except Exception:
                pass
            self._observer = None
        if self._handler:
            try:
                self._handler.stop()
            except Exception:
                pass
            self._handler = None

WATCHER = PrintsWatcher()
