import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Dict, Iterable, Optional

# Backend root -> backend/
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
DB_PATH = DATA_DIR / "participants.sqlite3"


def init_db() -> None:
    """Ensure the participants database exists with the expected schema."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS participants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                vaccinated INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_participants_created_at
            ON participants (created_at)
            """
        )
        conn.commit()


@contextmanager
def _connection():
    """Get a sqlite connection with Row factory."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        yield conn
    finally:
        conn.close()


def add_participant(name: str, vaccinated: bool, created_at: Optional[datetime] = None) -> int:
    """Insert a participant row and return its id."""
    if not name:
        raise ValueError("name is required")
    created = created_at or datetime.now(timezone.utc)
    normalized = created.isoformat()
    with _connection() as conn:
        cur = conn.execute(
            """
            INSERT INTO participants (name, vaccinated, created_at)
            VALUES (?, ?, ?)
            """,
            (name, 1 if vaccinated else 0, normalized),
        )
        conn.commit()
        return int(cur.lastrowid)


def fetch_all() -> Iterable[Dict[str, Optional[str]]]:
    """Return an iterator of all participants ordered by created_at ascending."""
    with _connection() as conn:
        cursor = conn.execute(
            """
            SELECT id, name, vaccinated, created_at
            FROM participants
            ORDER BY datetime(created_at) ASC, id ASC
            """
        )
        for row in cursor.fetchall():
            yield {
                "id": row["id"],
                "name": row["name"],
                "vaccinated": bool(row["vaccinated"]),
                "created_at": row["created_at"],
            }


def _get_workbook():
    try:
        from openpyxl import Workbook  # type: ignore
    except ModuleNotFoundError as exc:  # pragma: no cover - env specific
        raise RuntimeError(
            "openpyxl belum terpasang. Jalankan `pip install openpyxl` pada backend virtualenv."
        ) from exc
    return Workbook()


MONTH_NAMES_ID = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}


def _format_timestamp(raw: Optional[str]) -> str:
    if not raw:
        return ""
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return raw

    if dt.tzinfo is not None:
        try:
            local_tz = datetime.now().astimezone().tzinfo
            if local_tz is not None:
                dt = dt.astimezone(local_tz)
        except Exception:
            pass

    month_name = MONTH_NAMES_ID.get(dt.month, dt.strftime("%B"))
    return f"{dt.day} {month_name} {dt.year} {dt.strftime('%H:%M:%S')}"


def export_to_excel() -> BytesIO:
    """Build an Excel workbook containing all participants."""
    workbook = _get_workbook()
    sheet = workbook.active
    sheet.title = "Participants"
    sheet.append(["ID", "Nama", "Status Vaksin", "Created At"])

    for row in fetch_all():
        sheet.append(
            [
                row["id"],
                row["name"],
                "Sudah" if row["vaccinated"] else "Belum",
                _format_timestamp(row["created_at"]),
            ]
        )

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return buffer
