import subprocess, logging, shutil
from pathlib import Path
from .config import CONFIG

log = logging.getLogger("focus")

def _run(cmd:list[str]) -> bool:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, shell=False)
        ok = (p.returncode == 0)
        if not ok:
            log.warning("focus: cmd failed rc=%s cmd=%s stderr=%s", p.returncode, cmd, p.stderr.strip())
        else:
            log.info("focus: cmd ok rc=0 cmd=%s", cmd)
        return ok
    except Exception as e:
        log.exception("focus: exception running %s: %s", cmd, e)
        return False

def _nx() -> str:
    """resolve NirCmd path from config or PATH."""
    cfg = CONFIG.get().get("focus", {})
    p = cfg.get("nircmd_path") or ""
    if p:
        pp = Path(p)
        if pp.exists(): return str(pp)
    found = shutil.which("nircmd.exe")
    if found: return found
    return ""

def _booth_process() -> str:
    return CONFIG.get().get("focus", {}).get("booth_process", "dslrBooth.exe")

def _booth_title() -> str:
    return CONFIG.get().get("focus", {}).get("booth_title", "dslrBooth")

def _web_title() -> str:
    return CONFIG.get().get("focus", {}).get("web_title", "CaptureIt Booth App")

def to_booth():
    nx = _nx()
    proc = _booth_process()
    titl = _booth_title()

    if not nx:
        log.error("focus: nircmd.exe not found; set focus.nircmd_path in config")
        return

    # 1) by process
    if _run([nx, "win", "activate", "process", proc]): return
    # 2) by title (partial match)
    if _run([nx, "win", "activate", "title", titl]): return
    # 3) set topmost then activate (by title)
    if _run([nx, "win", "settopmost", "title", titl, "1"]):
        _run([nx, "win", "activate", "title", titl])
        _run([nx, "win", "settopmost", "title", titl, "0"])

def to_web():
    nx = _nx()
    titl = _web_title()

    if not nx:
        log.error("focus: nircmd.exe not found; set focus.nircmd_path in config")
        return

    # 1) activate by title
    if _run([nx, "win", "activate", "title", titl]): return
    # 2) set topmost then activate
    if _run([nx, "win", "settopmost", "title", titl, "1"]):
        _run([nx, "win", "activate", "title", titl])
        _run([nx, "win", "settopmost", "title", titl, "0"])

def diag() -> dict:
    """Return diagnostics to help debug focus issues."""
    nx = _nx()
    titl_web = _web_title()
    titl_booth = _booth_title()
    proc_booth = _booth_process()

    info = {
        "nircmd_path": nx or "(not found)",
        "web_title": titl_web,
        "booth_title": titl_booth,
        "booth_process": proc_booth,
        "checks": {}
    }
    if nx:
        # try a harmless command to validate nircmd
        ok = _run([nx, "win", "list"])
        info["checks"]["nircmd_win_list"] = ok
    return info
