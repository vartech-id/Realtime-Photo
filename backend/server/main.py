import os
import sys
import time, threading, logging, subprocess, re
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

CURRENT_DIR = Path(__file__).resolve().parent
PARENT_DIR = CURRENT_DIR.parent
if str(PARENT_DIR) not in sys.path:
    sys.path.insert(0, str(PARENT_DIR))

from fastapi import FastAPI, APIRouter, Request, Response, Query, HTTPException   # <-- Response ditambahkan
from fastapi.middleware.cors import CORSMiddleware  
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image, ImageDraw, ImageFont

try:
    from server.services.config_store import locate_config, read_config, write_config
    from server.services.config import CONFIG
    from server.services import drive_uploader_service as drive_uploader
    from server.services import participants
except ImportError:  # pragma: no cover - fallback for package-relative execution
    from .services.config_store import locate_config, read_config, write_config
    from .services.config import CONFIG
    from .services import drive_uploader_service as drive_uploader
    from .services import participants
# ==================== Paths & Logging ====================
ROOT = Path(__file__).resolve().parents[1]  # -> backend/
LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    filename=str(LOG_DIR / "app.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logging.getLogger("").addHandler(console)

# ==================== Config Loader ======================
try:
    CFG_PATH = locate_config()
except FileNotFoundError:
    raise FileNotFoundError(
        "app.config.json tidak ditemukan. Letakkan di 'backend/app.config.json' "
        "atau set ENV APP_CONFIG=path\\ke\\app.config.json"
    )

logging.info("[CONFIG] using %s", CFG_PATH)
CFG = read_config(CFG_PATH)

# ==================== App & Static =======================
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # FE jalan di localhost:5173, dll
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
router = APIRouter()

# Serve asset statis umum (jika perlu)
app.mount("/static", StaticFiles(directory=str(ROOT / "asset")), name="static")

# ==================== Global State =======================
STATE: Dict[str, Any] = {
    "active_session_id": None,
    "ui_choice": None,                 # 'A'/'B'
    "ui_name": None,
    "last_unmapped_file": None,
    "last_processed_path": None,       # jejak file hasil terakhir
    "last_unmapped_ts": None,
    "last_session_event": None,
}

RESULT_MAP: Dict[str, Dict[str, Any]] = {}   # sessionId -> {path, ts}
APP_BOOT_TIME = time.time()
LAST_SESSION_START_TS: Optional[float] = None

# ==================== Directories & Config ===============
PRINTS_DIR = Path(CFG["dslr_prints_dir"]).resolve()
RESULT_DIR = (ROOT / CFG["result_dir"]).resolve()
RESULT_DIR.mkdir(parents=True, exist_ok=True)

DRIVE_CFG = CFG.get("drive") or {}
drive_uploader.initialize(ROOT, DRIVE_CFG)

FOCUS = CFG.get("focus", {}) or {}
FOCUS_EXEC = (CFG.get("focus_exec", {}) or {}).get("enabled", False)
NIRCMD = FOCUS.get("nircmd_path", "nircmd.exe")
WEB_TITLE = FOCUS.get("web_title", "CaptureIt Booth App")
BOOTH_TITLE = FOCUS.get("booth_title", "dslrBooth")
BOOTH_PROCESS = FOCUS.get("booth_process", "dslrBooth.exe")

NAMING = CFG.get("naming", {}) or {}
NAME_PATTERN = NAMING.get("pattern", "({NNN})-hasilfoto.jpg")
NAME_PAD = int(NAMING.get("pad", 3))
NAME_START = int(NAMING.get("start", 1))
COUNTER_PATH = RESULT_DIR / ".counter"
COUNTER_LOCK = threading.Lock()

WEBHOOK_TOKEN = (CFG.get("security", {}) or {}).get("webhook_token", "").strip()
try:
    DEV_FALLBACK_ENABLED = bool(int(os.environ.get('RESULT_FALLBACK_ENABLED', '0')))
except Exception:
    DEV_FALLBACK_ENABLED = False

def latest_result_file():
    try:
        candidates = list(RESULT_DIR.glob('*.jp*g'))
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.stat().st_mtime)
    except Exception as exc:
        logging.warning('[RESULT] latest lookup failed: %s', exc)
        return None

def current_text_config():
    cfg = CONFIG.get()
    text_cfg = (cfg.get('text') or {})
    overlays = {k: v for k, v in text_cfg.items() if k not in ('defaults', 'font_path')}
    defaults = text_cfg.get('defaults', {}) or {}
    font_path = text_cfg.get('font_path')
    return {
        'font_path': font_path,
        'defaults': defaults,
        'overlays': overlays,
        'text_bake': bool(cfg.get('text_bake', True)),
        'overlay_map': cfg.get('overlays', {}),
    }

def resolve_overlay_slot(key: str):
    cfg = current_text_config()
    overlays = cfg['overlays']
    slot = overlays.get(key) or {}
    defaults = cfg['defaults'] or {}
    return cfg, defaults, slot

# ==================== Helpers ============================
def gen_session_id() -> str:
    return f"s{int(time.time()*1000)}"

def load_counter() -> int:
    try:
        if COUNTER_PATH.exists():
            return int(COUNTER_PATH.read_text().strip())
    except:
        pass
    return NAME_START

def _atomic_write(path: Path, data: str):
    tmp = path.with_suffix(path.suffix + '.tmp') if path.suffix else path.with_name(path.name + '.tmp')
    tmp.write_text(data, encoding='utf-8')
    tmp.replace(path)


def save_counter(n: int):
    with COUNTER_LOCK:
        _atomic_write(COUNTER_PATH, str(n))


def next_filename() -> str:
    with COUNTER_LOCK:
        n = load_counter()
        name = NAME_PATTERN.replace("{NNN}", str(n).zfill(NAME_PAD))
        _atomic_write(COUNTER_PATH, str(n + 1))
    return name

def _run_nircmd(args):
    try:
        subprocess.run([NIRCMD, *args], check=False, creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception as e:
        logging.warning("[FOCUS] NirCmd failed %s: %s", " ".join(args), e)
        return False

def focus_booth_multi():
    if not FOCUS_EXEC:
        return
    ok = False
    ok |= _run_nircmd(["win", "activate", "process", BOOTH_PROCESS])
    if not ok:
        ok |= _run_nircmd(["win", "activate", "title", BOOTH_TITLE])
    if not ok:
        ok |= _run_nircmd(["win", "activate", "ititle", BOOTH_TITLE])
    if ok:
        _run_nircmd(["win", "settopmost", "foreground", "1"]); time.sleep(0.05)
        _run_nircmd(["win", "settopmost", "foreground", "0"])
        logging.info("[FOCUS] dslrBooth activated")
    else:
        logging.warning("[FOCUS] failed to focus dslrBooth (process/title)")

def focus_web_multi():
    if not FOCUS_EXEC:
        return
    ok = False
    ok |= _run_nircmd(["win", "activate", "title", WEB_TITLE])
    if not ok:
        ok |= _run_nircmd(["win", "activate", "ititle", WEB_TITLE])
    if not ok:
        ok |= _run_nircmd(["win", "activate", "process", "chrome.exe"])
    if ok:
        _run_nircmd(["win", "settopmost", "foreground", "1"]); time.sleep(0.05)
        _run_nircmd(["win", "settopmost", "foreground", "0"])
        logging.info("[FOCUS] web app activated")
    else:
        logging.warning("[FOCUS] failed to focus web (title/process)")

def try_focus_to_booth(): focus_booth_multi()
def try_focus_to_web():   focus_web_multi()

def wait_file_stable(path: Path, timeout=6.0, interval=0.25) -> bool:
    end = time.time() + timeout
    last = -1
    while time.time() < end:
        if not path.exists():
            time.sleep(interval); continue
        sz = path.stat().st_size
        if sz == last and sz > 0:
            return True
        last = sz
        time.sleep(interval)
    return path.exists()

def rgba_from_hex(s: str):
    s = (s or "").strip()
    if s.startswith("#"):
        v = s.lstrip("#")
        if len(v) == 6:
            r,g,b = int(v[0:2],16), int(v[2:4],16), int(v[4:6],16)
            return (r,g,b,255)
        if len(v) == 8:
            r,g,b,a = int(v[0:2],16), int(v[2:4],16), int(v[4:6],16), int(v[6:8],16)
            return (r,g,b,a)
    m = re.match(r"rgba?\(([^)]+)\)", s, re.I)
    if m:
        p = [x.strip() for x in m.group(1).split(",")]
        r,g,b = int(p[0]), int(p[1]), int(p[2])
        a = float(p[3]) if len(p) > 3 else 1.0
        return (r,g,b,int(max(0,min(255,round(a*255)))))
    return (255,255,255,255)

def get_font(font_path: Path, size: int):
    try:
        return ImageFont.truetype(str(font_path), size=size)
    except Exception as e:
        logging.warning("[BAKE] fallback font (cannot load %s): %s", font_path, e)
        return ImageFont.load_default()

def _measure_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont):
    # Pillow 10+: gunakan textbbox
    bbox = draw.textbbox((0, 0), text, font=font)
    return (bbox[2] - bbox[0], (bbox[3] - bbox[1]))

def draw_text_with_stroke(
    draw: ImageDraw.ImageDraw,
    xy,
    text,
    font,
    fill,
    stroke_fill,
    stroke_width,
    font_path: Path,
    align="left",
    max_width=None,
    min_font=24
):
    x, y = xy
    if max_width:
        cur = getattr(font, "size", 48)
        fp = font_path
        while cur >= min_font:
            f = get_font(fp, cur)
            w, _ = _measure_text(draw, text, f)
            if w <= max_width:
                font = f
                break
            cur -= 1

    width, _ = _measure_text(draw, text, font)
    norm_align = (align or 'left').lower()
    if norm_align == 'center':
        x = x - width / 2
    elif norm_align == 'right':
        x = x - width

    if stroke_width and stroke_fill:
        draw.text((x, y), text, font=font, fill=fill,
                  stroke_width=stroke_width, stroke_fill=stroke_fill, align=norm_align)
    else:
        draw.text((x, y), text, font=font, fill=fill, align=norm_align)

def bake_image(base_img: Path, overlay_key: str, name_text: Optional[str]) -> Path:
    img = Image.open(base_img).convert("RGBA")
    target = (1080, 1920)
    if img.size != target:
        img = img.resize(target, Image.LANCZOS)

    cfg_data, cfg_defaults, slot = resolve_overlay_slot(overlay_key)
    overlay_rel = cfg_data['overlay_map'].get(overlay_key)
    if not overlay_rel:
        raise FileNotFoundError(f"overlay key '{overlay_key}' tidak ditemukan")
    overlay_path = (ROOT / overlay_rel).resolve()
    ov = Image.open(overlay_path).convert("RGBA")
    if ov.size != target:
        ov = ov.resize(target, Image.LANCZOS)

    comp = Image.alpha_composite(img, ov)

    if cfg_data['text_bake'] and (name_text or '').strip():
        draw = ImageDraw.Draw(comp)
        font_size = int(slot.get('font_size', 48))
        max_width = int(slot.get('max_width', 900))
        x = int(slot.get('x', 60))
        y = int(slot.get('y', 150))
        color = rgba_from_hex(slot.get('color', '#FFFFFF'))
        stroke_color = rgba_from_hex(slot.get('stroke_color', 'rgba(0,0,0,0.7)'))
        stroke_w = int(slot.get('stroke_width', cfg_defaults.get('stroke_width', 3)))
        min_font = int(cfg_defaults.get('min_font_size', 24))
        font_path_raw = cfg_data.get('font_path')
        if font_path_raw:
            raw_path = Path(font_path_raw)
            font_path = raw_path if raw_path.is_absolute() else (ROOT / raw_path).resolve()
        else:
            font_path = (ROOT / 'asset/fonts/Montserrat-SemiBold.ttf').resolve()
        font = get_font(font_path, font_size)
        draw_text_with_stroke(
            draw,
            (x, y),
            name_text.strip(),
            font,
            color,
            stroke_color,
            stroke_w,
            font_path,
            align=slot.get('align', cfg_defaults.get('align', 'left')),
            max_width=max_width,
            min_font=min_font,
        )

    out = RESULT_DIR / next_filename()
    comp.convert("RGB").save(out, "JPEG", quality=95)
    return out

def map_result_to_active_session(file_path: Path):
    drive_uploader.enqueue_upload(file_path, session_id=STATE.get("active_session_id"))
    sid = STATE.get("active_session_id")
    if not sid:
        logging.info("[WATCH] No active_session_id; queueing last_file=%s", file_path)
        STATE["last_unmapped_file"] = str(file_path)
        STATE["last_unmapped_ts"] = time.time()
        return
    RESULT_MAP[sid] = {"path": str(file_path), "ts": time.time()}
    logging.info("[WATCH] MAPPED result to session %s â†’ %s", sid, file_path)
    STATE.pop("last_unmapped_file", None)
    STATE.pop("last_unmapped_ts", None)
    # jejak
    STATE["last_processed_path"] = str(file_path)

# ==================== Watcher ============================
WATCH_STOP = threading.Event()

def watcher_loop():
    logging.info("[WATCH] started on %s", PRINTS_DIR)
    seen: Dict[str, float] = {}
    retention_seconds = 3600
    max_seen_entries = 4000
    while not WATCH_STOP.is_set():
        loop_started = time.time()
        try:
            for p in PRINTS_DIR.glob("*.jp*g"):
                key = str(p)
                if key in seen:
                    continue

                try:
                    mtime = p.stat().st_mtime
                except Exception as stat_err:
                    logging.warning("[WATCH] stat failed for %s: %s", p, stat_err)
                    continue

                cutoff = max(APP_BOOT_TIME, LAST_SESSION_START_TS or 0)
                if mtime < cutoff:
                    continue

                if not wait_file_stable(p, 6.0, 0.25):
                    logging.debug("[WATCH] skip unstable %s", p)
                    continue

                seen[key] = time.time()
                try:
                    overlay_key = (STATE.get("ui_choice") or "A")
                    name_text = (STATE.get("ui_name") or "")
                    out_path = bake_image(p, overlay_key, name_text)
                    logging.info("[WATCH] processed %s -> %s", p.name, out_path.name)
                    map_result_to_active_session(out_path)
                except Exception:
                    logging.exception("[WATCH] error processing %s", p)
        except Exception:
            logging.exception("[WATCH] loop error")

        if seen:
            now = time.time()
            cutoff_ts = now - retention_seconds
            for key, ts in list(seen.items()):
                if ts < cutoff_ts:
                    seen.pop(key, None)
            if len(seen) > max_seen_entries:
                overflow = len(seen) - max_seen_entries
                for key, _ in sorted(seen.items(), key=lambda item: item[1])[:overflow]:
                    seen.pop(key, None)

        elapsed = time.time() - loop_started
        sleep_for = max(0.2, 0.6 - elapsed)
        time.sleep(sleep_for)

watcher_thread: Optional[threading.Thread] = None

@app.on_event("startup")
def on_startup():
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    PRINTS_DIR.mkdir(parents=True, exist_ok=True)
    participants.init_db()
    drive_uploader.on_startup()
    global watcher_thread
    watcher_thread = threading.Thread(target=watcher_loop, daemon=True)
    watcher_thread.start()

@app.on_event("shutdown")
def on_shutdown():
    WATCH_STOP.set()
    if watcher_thread:
        watcher_thread.join(timeout=2)
    drive_uploader.on_shutdown()

# ==================== API Models =========================
class StartSession(BaseModel):
    name: Optional[str] = None
    overlay: Optional[str] = None
    vaccinated: Optional[bool] = None

class OverlayTextConfig(BaseModel):
    x: int
    y: int
    max_width: int
    font_size: int
    color: str
    stroke_color: str
    stroke_width: Optional[int] = None
    align: Optional[str] = None
    fit_mode: Optional[str] = None

    class Config:
        extra = 'allow'


class TextConfigPayload(BaseModel):
    font_path: Optional[str] = None
    defaults: Dict[str, Any] = Field(default_factory=dict)
    overlays: Dict[str, OverlayTextConfig]

    class Config:
        extra = 'allow'

def _serialize_text_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    text_cfg = cfg.get("text") or {}
    overlays = {k: v for k, v in text_cfg.items() if k not in ("defaults", "font_path")}
    return {
        "font_path": text_cfg.get("font_path", ""),
        "defaults": text_cfg.get("defaults", {}),
        "overlays": overlays,
        "overlay_files": cfg.get("overlays", {}),
    }


# ==================== Routes =============================
@router.post("/start-session")
def start_session(payload: StartSession):
    global LAST_SESSION_START_TS
    sid = gen_session_id()
    STATE["active_session_id"] = sid
    STATE["ui_choice"] = (payload.overlay or "A").upper()
    STATE["ui_name"] = (payload.name or "").strip()
    STATE["ui_vaccinated"] = bool(payload.vaccinated) if payload.vaccinated is not None else None
    STATE["last_session_event"] = "user_submitted"
    LAST_SESSION_START_TS = time.time()

    logging.info(
        "[SESSION] start-session sid=%s overlay=%s name='%s' cutoff=%.3f",
        sid, STATE["ui_choice"], STATE["ui_name"], LAST_SESSION_START_TS
    )

    participant_name = STATE["ui_name"]
    if not participant_name:
        raise HTTPException(status_code=422, detail="Nama peserta wajib diisi")
    if payload.vaccinated is None:
        raise HTTPException(status_code=422, detail="Status vaksin wajib dipilih")

    vaccinated_flag = bool(payload.vaccinated)

    try:
        participants.add_participant(participant_name, vaccinated_flag)
        STATE["ui_vaccinated"] = vaccinated_flag
    except Exception as exc:
        logging.exception("[SESSION] gagal menyimpan data peserta")
        raise HTTPException(status_code=500, detail="Gagal menyimpan data peserta") from exc

    pending = STATE.pop("last_unmapped_file", None)
    if pending and Path(pending).exists():
        RESULT_MAP[sid] = {"path": pending, "ts": time.time()}
        logging.info("[SESSION] Attached pending file to new session %s â†’ %s", sid, pending)
        drive_uploader.enqueue_upload(Path(pending), session_id=sid)

    try_focus_to_booth()
    return {"ok": True, "sessionId": sid}

@router.get("/participants/export")
def export_participants():
    try:
        buffer = participants.export_to_excel()
    except RuntimeError as exc:
        logging.warning("[PARTICIPANTS] export gagal: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    timestamp = datetime.now().strftime("%d-%m-%Y-%H:%M:%S")
    filename = f"participants-{timestamp}.xlsx"
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"'
    }
    resp = StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp

@router.get("/admin/text-config")
def admin_get_text_config():
    cfg = read_config(CFG_PATH)
    return {"ok": True, "data": _serialize_text_config(cfg)}


@router.post("/admin/text-config")
def admin_update_text_config(payload: TextConfigPayload):
    cfg = read_config(CFG_PATH)
    text_section = dict(cfg.get("text") or {})
    if payload.font_path is not None:
        text_section["font_path"] = payload.font_path
    if payload.defaults is not None:
        text_section["defaults"] = payload.defaults
    for key, overlay in payload.overlays.items():
        text_section[key] = overlay.dict(exclude_none=True)
    cfg["text"] = text_section
    write_config(cfg, CFG_PATH)
    CONFIG.reload(force=True)
    if isinstance(CFG, dict):
        CFG.clear()
        CFG.update(cfg)
    return {"ok": True, "data": _serialize_text_config(cfg)}


@router.get("/result")
def get_result(
    request: Request,
    response: Response,
    sessionId: Optional[str] = Query(None),
    fallback: int = Query(0, ge=0, le=1),
):
    """
    Mengembalikan URL ABSOLUT ke file hasil; fallback opsional siap membantu FE saat development.
    """
    allow_fallback = DEV_FALLBACK_ENABLED or bool(fallback)

    if not allow_fallback and not sessionId:
        response.headers["Cache-Control"] = "no-store"
        raise HTTPException(status_code=422, detail="sessionId query parameter diperlukan dalam mode normal")

    def _fallback_payload():
        if not allow_fallback:
            return None
        fallback_path = latest_result_file()
        if not fallback_path or not fallback_path.exists():
            return None
        try:
            public_abs_url = str(request.url_for("files", path=fallback_path.name))
        except Exception:
            public_abs_url = f"http://127.0.0.1:8000/files/{fallback_path.name}"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Result-Source"] = "fallback"
        logging.info("[RESULT] fallback %s for session %s", fallback_path.name, sessionId)
        return {
            "ok": True,
            "ready": True,
            "image_url": public_abs_url,
            "url": public_abs_url,
            "file": public_abs_url,
            "name": fallback_path.stem,
            "overlay": None,
            "sessionId": sessionId,
            "drive": {"status": "fallback"},
            "driveReady": False,
            "driveFileId": None,
            "driveShareLink": None,
            "driveQrUrl": None,
            "driveStatus": "fallback",
        }

    cur = STATE.get("active_session_id")
    if sessionId and sessionId != cur and sessionId not in RESULT_MAP:
        payload = _fallback_payload()
        if payload:
            return payload
        response.headers["Cache-Control"] = "no-store"
        return JSONResponse({"ok": False, "reason": "stale_session"}, status_code=410)

    res = RESULT_MAP.get(sessionId) if sessionId else None
    if not res:
        payload = _fallback_payload()
        if payload:
            return payload
        response.headers["Cache-Control"] = "no-store"
        return JSONResponse({"ok": True, "ready": False, "message": "waiting"}, status_code=202)

    fp = Path(res["path"])
    if not fp.exists():
        payload = _fallback_payload()
        if payload:
            return payload
        response.headers["Cache-Control"] = "no-store"
        return JSONResponse({"ok": True, "ready": False, "message": "processing"}, status_code=202)

    try:
        public_abs_url = str(request.url_for("files", path=fp.name))
    except Exception:
        public_abs_url = f"http://127.0.0.1:8000/files/{fp.name}"

    logging.info("[RESULT] %s -> %s", sessionId, public_abs_url)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Result-Source"] = "session"

    drive_info = drive_uploader.get_status_for_path(fp)
    drive_status = drive_info.get("status")
    drive_ready = drive_status == "ready"
    drive_file_id = drive_info.get("file_id")
    drive_qr_url = None
    if drive_ready and drive_file_id:
        try:
            drive_qr_url = str(request.url_for("drive_qr", file_id=drive_file_id))
        except Exception:
            drive_qr_url = f"http://127.0.0.1:8000/drive/qr/{drive_file_id}"

    return {
        "ok": True,
        "ready": True,
        "image_url": public_abs_url,
        "url": public_abs_url,
        "file": public_abs_url,
        "name": STATE.get("ui_name"),
        "overlay": STATE.get("ui_choice"),
        "sessionId": sessionId,
        "drive": drive_info,
        "driveReady": drive_ready,
        "driveFileId": drive_file_id,
        "driveShareLink": drive_info.get("share_link"),
        "driveQrUrl": drive_qr_url,
        "driveStatus": drive_status,
        "driveStatusMessage": drive_info.get("message"),
    }


@router.get("/drive/qr/{file_id}", name="drive_qr")
def drive_qr(file_id: str):
    buffer = drive_uploader.build_qr_png(file_id)
    if not buffer:
        raise HTTPException(status_code=404, detail="QR belum tersedia")
    resp = StreamingResponse(buffer, media_type="image/png")
    resp.headers["Cache-Control"] = "no-store"
    return resp
@router.get("/hook")
async def hook(request: Request):
    """
    Konfig di dslrBooth: http://127.0.0.1:8000/hook
    Fokus hanya pada: session_start, session_end. Lainnya diabaikan (200).
    Token opsional via query ?token=... atau header X-Webhook-Token.
    """
    q = dict(request.query_params)
    headers = request.headers
    etype = (q.get("event_type") or "").lower()

    got_token = (q.get("token") or headers.get("X-Webhook-Token") or "").strip()
    if WEBHOOK_TOKEN and got_token != WEBHOOK_TOKEN:
        logging.warning("HOOK rejected: bad token; got='%s'", got_token)
        return JSONResponse({"ok": False, "reason": "bad_token"}, status_code=401)

    if etype == "session_start":
        STATE["last_session_event"] = "start"
        logging.info("HOOK event=session_start")
        return {"ok": True}

    if etype == "session_end":
        STATE["last_session_event"] = "end"
        logging.info("HOOK event=session_end")

        sid = STATE.get("active_session_id")
        if sid and sid not in RESULT_MAP:
            lp = STATE.get("last_processed_path")
            if lp and Path(lp).exists():
                RESULT_MAP[sid] = {"path": lp, "ts": time.time()}
                logging.info("[HOOK] Mapped last_processed_path to session %s â†’ %s", sid, lp)
                drive_uploader.enqueue_upload(Path(lp), session_id=sid)

        # pindah fokus balik ke web (setelah dslrBooth Done)
        time.sleep(0.4)
        try_focus_to_web()

        # opsional: kosongkan active_session_id supaya sesi berikutnya bersih
        # (FE tetap bisa ambil hasil karena RESULT_MAP pakai sessionId)
        STATE["active_session_id"] = None

        return {"ok": True}

    # event lain diabaikan (tetap 200 agar dslrBooth tidak error)
    return {"ok": True, "ignored": etype}

# ---------------- Debug ----------------
@router.get("/debug/focus/toBooth")
def debug_focus_booth():
    try_focus_to_booth(); return {"ok": True}

@router.get("/debug/focus/toWeb")
def debug_focus_web():
    try_focus_to_web(); return {"ok": True}

@router.get("/debug/state")
def debug_state():
    return {
        "state": STATE,
        "active_session_id": STATE.get("active_session_id"),
        "mapped_keys": list(RESULT_MAP.keys()),
        "last_session_start_ts": LAST_SESSION_START_TS,
        "boot_time": APP_BOOT_TIME,
        "result_dir": str(RESULT_DIR),
        "prints_dir": str(PRINTS_DIR),
    }

@router.get("/photos")
def get_realtime_photos():
    """
    Get list of recent photos for realtime display from asset/hasil/foto-plus-overlay
    """
    try:
        # Use the same RESULT_DIR that's already configured in the app
        photo_dir = RESULT_DIR  # This points to backend/asset/hasil/foto-plus-overlay
        
        if not photo_dir.exists():
            logging.warning(f"Photo directory does not exist: {photo_dir}")
            return {"ok": True, "photos": [], "total": 0}
        
        photo_files = list(photo_dir.glob('*.jp*g'))
        
        # Sort by modification time (newest first)
        photo_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        
        # Limit to last 30 photos for realtime display
        photo_files = photo_files[:30]
        
        photos = []
        for photo_file in photo_files:
            try:
                stat_info = photo_file.stat()
                
                # Try to get name from session data or extract from filename
                photo_name = "Anonymous"
                
                # First try to get from RESULT_MAP
                for session_id, result_data in RESULT_MAP.items():
                    if result_data.get("path") == str(photo_file):
                        photo_name = STATE.get("ui_name", f"Guest {session_id[-4:]}")
                        break
                
                # If not found in RESULT_MAP, try to extract from filename pattern
                if photo_name == "Anonymous":
                    # Extract number from filename like (001)-hasilfoto.jpg
                    import re
                    match = re.search(r'\((\d+)\)', photo_file.name)
                    if match:
                        photo_name = f"Photo #{match.group(1)}"
                    else:
                        photo_name = f"Photo {len(photos) + 1}"
                
                photos.append({
                    "id": photo_file.name,
                    "name": photo_name,
                    "url": f"/files/{photo_file.name}",
                    "timestamp": int(stat_info.st_mtime * 1000),
                    "size": stat_info.st_size,
                    "filename": photo_file.name
                })
            except Exception as e:
                logging.warning(f"Error processing photo {photo_file}: {e}")
                continue
        
        logging.info(f"[PHOTOS] Found {len(photos)} photos in {photo_dir}")
        
        return {
            "ok": True,
            "photos": photos,
            "total": len(photos),
            "directory": str(photo_dir)
        }
        
    except Exception as e:
        logging.error(f"Error getting photos: {e}")
        return {"ok": False, "error": str(e), "photos": []}

# =============== Mount result files & Health =============
app.include_router(router)
app.mount("/files", StaticFiles(directory=str(RESULT_DIR)), name="files")

@app.get("/health")
def health():
    return {"ok": True}
