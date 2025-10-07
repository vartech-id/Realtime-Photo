# Realtime Photo – Backend Notes

## Normal Daily Run
- Backend: activate the virtualenv, then run `uvicorn backend.server.main:app --reload` inside `backend/server/`.
- Frontend: run `npm install` once, then `npm run dev` inside `frontend/`.
- Launch Chrome kiosk mode if needed:
  ```
  "C:\Program Files\Google\Chrome\Application\chrome.exe" --app=http://localhost:5173/ --kiosk --start-fullscreen --disable-infobars
  ```

## Frontend Redesign Mode (temporary helper)
Use this while the UI team redesigns `/result` without DSLRBooth capturing fresh sessions.

1. **Backend** – start FastAPI with the fallback flag (already defaulted to `1` in code, but you can set it explicitly):
   ```bash
   RESULT_FALLBACK_ENABLED=1 uvicorn backend.server.main:app --reload
   ```
2. **Frontend** – `frontend/.env.development` contains `VITE_RESULT_FALLBACK=1`. Start Vite as usual:
   ```bash
   npm run dev
   ```
3. Visit `http://localhost:5173/result`. If no `sessionId` is stored, the page automatically requests `/api/result?fallback=1` and displays the latest JPEG from `backend/asset/hasil/foto-plus-overlay` for styling.

### Code state during redesign
Already committed, but here are the important pieces for reference:

- **Vite proxy (`frontend/vite.config.js`)**
  ```js
  proxy: {
    '/api': {
      target: 'http://127.0.0.1:8000',
      changeOrigin: true,
      rewrite: path => path.replace(/^\/api/, ''),
    },
    '/admin/text-config': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    '/debug':         { target: 'http://127.0.0.1:8000', changeOrigin: true },
    '/static':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
    '/health':        { target: 'http://127.0.0.1:8000', changeOrigin: true },
  }
  ```
- **Form submission (`frontend/src/pages/Form.vue`)** uses `/api/start-session` and polls `/api/result?sessionId=...`.
- **Result page (`frontend/src/pages/Result.vue`)** requests `/api/result`, and when no session exists it automatically falls back to `/api/result?fallback=1`.
- **Backend flag (`backend/server/main.py`)**
  ```python
  try:
      DEV_FALLBACK_ENABLED = bool(int(os.environ.get('RESULT_FALLBACK_ENABLED', '1')))
  except Exception:
      DEV_FALLBACK_ENABLED = False
  ```
- **Result endpoint** still supports real sessions; it only returns the fallback when the flag or `?fallback=1` is present.

## How to return to the normal DSLR flow
When frontend work is done, you only need to toggle the environment variables and restart the servers. No code edits are required.

1. **Disable fallback**
   - Backend: `RESULT_FALLBACK_ENABLED=0 uvicorn backend.server.main:app --reload`
   - Frontend: remove or set `VITE_RESULT_FALLBACK=0` in `.env.development` (remember to restart Vite).
2. After restarting, `/result` once again requires a valid `sessionId` provided by the DSLR pipeline; the Vue page will behave exactly like the original flow.

### Optional (full revert)
If you prefer to return to the original code structure (not necessary for production, but kept for reference), revert these files to their earlier state:
- `frontend/vite.config.js` proxy entries for `/start-session` and `/result`
- `frontend/src/pages/Form.vue` fetch URLs
- `frontend/src/pages/Result.vue` script without fallback logic
- `backend/server/main.py` to make `sessionId` a required parameter

All originals are in git history, so a simple `git checkout <commit>` on those files will restore them.
