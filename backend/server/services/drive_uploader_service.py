import io
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Optional

import qrcode

try:
    from google.auth.transport.requests import Request as GoogleAuthRequest
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
except Exception:  # pragma: no cover - optional dependency
    Credentials = None  # type: ignore
    GoogleAuthRequest = None  # type: ignore
    build = None  # type: ignore
    MediaFileUpload = None  # type: ignore


SCOPES = ["https://www.googleapis.com/auth/drive"]


def _resolve(base_dir: Path, value: Optional[str]) -> Optional[Path]:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = base_dir / path
    return path.resolve()


class _DriveUploaderState:
    def __init__(self, base_dir: Path, cfg: Dict[str, Any]):
        self.base_dir = base_dir
        self.cfg = cfg or {}
        self.lock = threading.Lock()
        self.status_by_path: Dict[str, Dict[str, Any]] = {}
        self.executor: Optional[ThreadPoolExecutor] = None
        self.credentials: Optional[Credentials] = None
        self.drive_service = None
        self.enabled = False

        target = (self.cfg.get("target_folder_id") or os.environ.get("GOOGLE_DRIVE_TARGET_FOLDER_ID") or "").strip()
        self.target_folder_id = target or None

        self.token_path = _resolve(base_dir, self.cfg.get("token_file")) or (
            base_dir / "server" / "services" / "drive-uploader" / "token.json"
        )
        self.credentials_path = _resolve(base_dir, self.cfg.get("credentials_file")) or (
            base_dir / "server" / "services" / "drive-uploader" / "client_secrets.json"
        )
        self.cleanup_local = bool(self.cfg.get("cleanup_local", False))
        self.max_workers = int(self.cfg.get("workers", 1) or 1)

        if not bool(self.cfg.get("enabled", True)):
            logging.info("[DRIVE] uploader disabled via config")
            return

        if Credentials is None or build is None or MediaFileUpload is None:
            logging.warning("[DRIVE] google-api-python-client not installed; Drive upload disabled")
            return

        if not self.target_folder_id:
            logging.warning("[DRIVE] target_folder_id missing; Drive upload disabled")
            return

        if not self.token_path.exists():
            logging.warning("[DRIVE] token file %s not found; Drive upload disabled", self.token_path)
            return

        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
        self.enabled = True
        logging.info("[DRIVE] uploader initialized target=%s token=%s", self.target_folder_id, self.token_path)

    # --- lifecycle -------------------------------------------------

    def on_startup(self):
        if not self.enabled:
            return
        self.executor = self.executor or ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="drive-upload",
        )
        self._ensure_service()

    def on_shutdown(self):
        if self.executor:
            self.executor.shutdown(wait=False, cancel_futures=True)
            self.executor = None

    # --- public api ------------------------------------------------

    def enqueue(self, file_path: Path, session_id: Optional[str] = None) -> Dict[str, Any]:
        if not self.enabled:
            return {"status": "disabled"}

        if not file_path.exists():
            logging.warning("[DRIVE] enqueue ignored missing file %s", file_path)
            return {"status": "error", "message": "file_not_found"}

        key = str(file_path.resolve())
        with self.lock:
            entry = self.status_by_path.get(key)
            if entry:
                entry["session_id"] = session_id or entry.get("session_id")
                # Do not requeue if already uploading or ready
                if entry.get("status") in ("pending", "uploading", "ready"):
                    return dict(entry)
            else:
                entry = {
                    "status": "pending",
                    "path": key,
                    "session_id": session_id,
                    "updated_at": time.time(),
                }
                self.status_by_path[key] = entry

        if not self.executor:
            self.on_startup()

        if not self.executor:
            with self.lock:
                entry["status"] = "error"
                entry["message"] = "executor_unavailable"
            logging.error("[DRIVE] executor unavailable; upload skipped %s", key)
            return dict(entry)

        logging.info("[DRIVE] queue upload %s", key)
        self.executor.submit(self._upload_task, key, file_path.resolve())
        return dict(entry)

    def get_status_for_path(self, file_path: Path) -> Dict[str, Any]:
        key = str(file_path.resolve())
        with self.lock:
            entry = self.status_by_path.get(key)
            if not entry:
                status = "disabled" if not self.enabled else "unknown"
                return {"status": status}
            return dict(entry)

    def get_status_for_file_id(self, file_id: str) -> Optional[Dict[str, Any]]:
        with self.lock:
            for entry in self.status_by_path.values():
                if entry.get("file_id") == file_id:
                    return dict(entry)
        return None

    # --- helpers ---------------------------------------------------

    def _ensure_service(self):
        if not self.enabled:
            return
        if self.drive_service:
            return

        creds = self._load_credentials()
        if not creds:
            logging.error("[DRIVE] credentials unavailable; uploads disabled")
            self.enabled = False
            return

        try:
            self.drive_service = build("drive", "v3", credentials=creds)
            logging.info("[DRIVE] service ready")
        except Exception:
            logging.exception("[DRIVE] failed to build service")
            self.drive_service = None

    def _load_credentials(self) -> Optional[Credentials]:
        if Credentials is None:
            return None

        if self.credentials and not self.credentials.expired:
            return self.credentials

        try:
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)
        except Exception as exc:
            logging.error("[DRIVE] failed to read token %s: %s", self.token_path, exc)
            return None

        if creds.expired and creds.refresh_token and GoogleAuthRequest:
            try:
                creds.refresh(GoogleAuthRequest())
                with open(self.token_path, "w", encoding="utf-8") as fh:
                    fh.write(creds.to_json())
                logging.info("[DRIVE] token refreshed")
            except Exception:
                logging.exception("[DRIVE] failed to refresh token")
                return None

        self.credentials = creds
        return creds

    def _upload_task(self, key: str, file_path: Path):
        with self.lock:
            entry = self.status_by_path.setdefault(
                key,
                {"status": "pending", "path": key, "updated_at": time.time()},
            )
            entry["status"] = "uploading"
            entry["updated_at"] = time.time()

        self._ensure_service()
        if not self.drive_service:
            with self.lock:
                entry = self.status_by_path[key]
                entry["status"] = "error"
                entry["message"] = "service_unavailable"
                entry["updated_at"] = time.time()
            return

        file_name = file_path.name
        logging.info("[DRIVE] upload start %s", file_name)

        try:
            metadata = {"name": file_name, "parents": [self.target_folder_id]}
            media = MediaFileUpload(str(file_path), resumable=True)
            result = (
                self.drive_service.files()
                .create(body=metadata, media_body=media, fields="id, webViewLink, webContentLink")
                .execute()
            )
            share_link = result.get("webViewLink") or result.get("webContentLink")
            now = time.time()
            with self.lock:
                entry = self.status_by_path[key]
                entry.update(
                    {
                        "status": "ready",
                        "file_id": result.get("id"),
                        "share_link": share_link,
                        "download_link": result.get("webContentLink"),
                        "uploaded_at": now,
                        "updated_at": now,
                    }
                )
            logging.info("[DRIVE] upload success %s id=%s", file_name, result.get("id"))

            if self.cleanup_local:
                try:
                    file_path.unlink(missing_ok=True)
                    logging.info("[DRIVE] local file deleted %s", file_path)
                except Exception:
                    logging.exception("[DRIVE] failed to delete %s", file_path)

        except Exception as exc:
            with self.lock:
                entry = self.status_by_path[key]
                entry["status"] = "error"
                entry["message"] = str(exc)
                entry["updated_at"] = time.time()
            logging.exception("[DRIVE] upload failed %s", file_name)

    # --- utils -----------------------------------------------------

    def build_qr_png(self, file_id: str) -> Optional[io.BytesIO]:
        entry = self.get_status_for_file_id(file_id)
        if not entry or entry.get("status") != "ready":
            return None
        share_link = entry.get("share_link")
        if not share_link:
            return None
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(share_link)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        buffer.seek(0)
        return buffer


_STATE: Optional[_DriveUploaderState] = None


def initialize(base_dir: Path, cfg: Optional[Dict[str, Any]] = None):
    global _STATE
    _STATE = _DriveUploaderState(base_dir, cfg or {})


def on_startup():
    if _STATE:
        _STATE.on_startup()


def on_shutdown():
    if _STATE:
        _STATE.on_shutdown()


def enqueue_upload(file_path: Path, session_id: Optional[str] = None) -> Dict[str, Any]:
    if not _STATE:
        return {"status": "disabled"}
    return _STATE.enqueue(file_path, session_id=session_id)


def get_status_for_path(file_path: Path) -> Dict[str, Any]:
    if not _STATE:
        return {"status": "disabled"}
    return _STATE.get_status_for_path(file_path)


def get_status_for_file_id(file_id: str) -> Optional[Dict[str, Any]]:
    if not _STATE:
        return None
    return _STATE.get_status_for_file_id(file_id)


def build_qr_png(file_id: str) -> Optional[io.BytesIO]:
    if not _STATE:
        return None
    return _STATE.build_qr_png(file_id)
