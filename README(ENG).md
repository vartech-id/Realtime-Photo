# Event Setup Guide

### Before the Event (if not yet done)

1. Enter this URL in DSLRBooth’s *trigger* section:  
   **http://127.0.0.1:8000/hook**
2. Download **NirCmd** from [https://nircmd.com/](https://nircmd.com/)
3. Unzip it and move the file to `C:\Windows\`  
   (it should look like this: `C:\Windows\nircmd.exe`)

***

## OPERATOR GUIDE

### 1) Daily Use (Normal Mode)

#### Backend
1. Go to the `backend/server/` folder.  
2. Activate your virtual environment (depending on your OS).  
3. Run FastAPI:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000
   ```

#### Frontend
1. Go to the `frontend/` folder.  
2. Install dependencies (only once):
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```

#### Chrome Kiosk Mode (optional)
To open the webpage in fullscreen kiosk mode, run:
```bash
"C:\Program Files\Google\Chrome\Application\chrome.exe" --app=http://localhost:5173/ --kiosk --start-fullscreen --disable-infobars
```

4. Run both DSLRBooth and the web page in fullscreen.

***

## DEVELOPER MODE

### 2) Frontend Redesign Mode (Temporary Helper)

Use this mode when the UI team is redesigning the `/result` page **without using DSLRBooth**.  
In this mode, `/result` automatically displays the **latest JPEG** from the output folder for testing the design.

#### How to Enable It

**Backend**

Run FastAPI with the fallback flag (it’s enabled by default, but you can force it):
```bash
RESULT_FALLBACK_ENABLED=1 uvicorn backend.server.main:app --reload
```

**Frontend**

Make sure your `frontend/.env.development` file has:
```env
VITE_RESULT_FALLBACK=1
```

Then run as usual:
```bash
npm run dev
```

**Access the Result Page**

- Open `http://localhost:5173/result`.
- If there’s **no** `sessionId` in the browser’s `sessionStorage`, the frontend will automatically call:
  ```
  /api/result?fallback=1
  ```
  and display the newest JPEG from:
  ```
  backend/asset/hasil/foto-plus-overlay
  ```

***

### 3) Switch Back to Normal DSLR Mode

When the frontend redesign is done, simply **disable the fallback mode** and **restart**.

1. **Turn off fallback**
   - Backend:
     ```bash
     RESULT_FALLBACK_ENABLED=0 uvicorn backend.server.main:app --reload
     ```
   - Frontend:
     - Remove or set `VITE_RESULT_FALLBACK=0` in `.env.development`
     - Restart Vite:
       ```bash
       npm run dev
       ```

After restarting, `/result` will again require a valid `sessionId` from DSLRBooth.

#### Optional: Fully revert to the original version
- Restore the proxy settings in `frontend/vite.config.js`
- Revert the fetch URLs in `frontend/src/pages/Form.vue`
- Restore `frontend/src/pages/Result.vue` without fallback logic
- Make `sessionId` mandatory again in `backend/server/main.py`

(You can easily restore the original versions using Git history.)

***

## 4) Quick Troubleshooting

- **Image doesn’t appear in redesign mode**  
  Check the following:
  1. `RESULT_FALLBACK_ENABLED=1` in backend  
  2. `VITE_RESULT_FALLBACK=1` in frontend `.env.development`  
  3. Proxy for `/api` is active in `vite.config.js`  
  4. JPEG file exists in `backend/asset/hasil/foto-plus-overlay`  
  5. No CORS or proxy errors in the browser console  

- **`/api/result` says “Result not ready”**  
  Make sure the capture/overlay process is complete and the file is saved correctly.

- **“Session not found”**  
  Ensure the frontend saves `sessionId` after `/api/start-session` succeeds.

- **Kiosk not fullscreen**  
  Check that Chrome’s arguments are correct:  
  `--kiosk`, `--start-fullscreen`, `--disable-infobars`

***

## 5) Notes

- All examples are for local development — adjust commands as needed for your operating system.
- For production, use an ASGI server with a reverse proxy (Nginx/Caddy), secure environment variables, and proper logging and monitoring.

***

Would you like me to make this guide formatted for a printable operator manual (clean layout and table for steps)?

[1](https://nircmd.com)