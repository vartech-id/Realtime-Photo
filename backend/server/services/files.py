import time
from pathlib import Path
from typing import Optional, List
from .config import CONFIG
from ..settings import RESULT_DIR

def _list_jpegs(dirpath: Path) -> List[Path]:
    exts = (".jpg", ".jpeg", ".JPG", ".JPEG")
    return sorted([p for p in dirpath.iterdir() if p.suffix in exts], key=lambda p: p.stat().st_mtime)

def pick_latest_after_t0(t0: float, widen_sec: int = 0) -> Optional[Path]:
    src_dir = Path(CONFIG.get()["dslr_prints_dir"])
    if not src_dir.exists(): 
        return None
    cutoff = t0 - max(0, widen_sec)
    candidates = [p for p in _list_jpegs(src_dir) if p.stat().st_mtime >= cutoff]
    return candidates[-1] if candidates else None

def wait_stable_file(path: Path, timeout=12.0, interval=0.35) -> bool:
    end = time.time() + timeout
    last = -1
    stable = 0
    while time.time() < end:
        if not path.exists():
            time.sleep(interval); continue
        size = path.stat().st_size
        if size > 0 and size == last:
            stable += 1
            if stable >= 2: return True
        else:
            stable = 0
        last = size
        time.sleep(interval)
    return False

def next_file_id() -> int:
    files = sorted([p for p in RESULT_DIR.glob("(*).jpg")])
    if files:
        try:
            latest = files[-1].name
            num = int(latest.split(")")[0].lstrip("("))
            return num + 1
        except Exception:
            pass
    return len([p for p in RESULT_DIR.glob("*.jpg")]) + 1

def build_result_name(file_id: int) -> str:
    cfg = CONFIG.get()
    pad = cfg["naming"]["pad"]
    pattern = cfg["naming"]["pattern"]
    token = str(file_id).zfill(pad)
    return pattern.replace("{NNN}", token)
