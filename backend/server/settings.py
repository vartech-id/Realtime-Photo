from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]     # .../backend
ASSET_DIR = APP_ROOT / "asset"
RESULT_DIR = ASSET_DIR / "hasil" / "foto-plus-overlay"
LOG_DIR = APP_ROOT / "logs"

# lokasi build frontend untuk produksi (opsional jika mau 1 origin)
FRONTEND_DIST = APP_ROOT.parent / "frontend" / "dist"

# ensure dirs
RESULT_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
