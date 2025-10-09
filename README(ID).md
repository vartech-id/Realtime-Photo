
SETUP sebelum event (*jika belum)
1. MASUKAN URL http://127.0.0.1:8000/hook di bagian trigger dslrbooth
2. download nircmd https://nircmd.com/
3. unzip kemudian pindahkan ke C:\Windows\" (menjadi seperti ini C:\Windows\nircmd.exe")

--- OPERATOR ---

## 1) Jalan Harian (Normal)

**Backend**
1. Masuk ke `backend/server/`.
2. Aktifkan virtualenv (sesuaikan OS Anda).
3. Jalankan FastAPI:
   ```bash
   uvicorn main:app --uvicorn main:app --host 0.0.0.0 --port 8000
   ```

**Frontend**
1. Masuk ke `frontend/`.
2. Install dependensi (sekali saja):
   ```bash
   npm install
   ```
3. Jalankan dev server:
   ```bash
   npm run dev
   ```

**Mode Kiosk Chrome (opsional)**
```ctrl + run kemudian masukan ini :
"C:\Program Files\Google\Chrome\Application\chrome.exe" --app=http://localhost:5173/ --kiosk --start-fullscreen --disable-infobars
```

---
4. Jalankan dslrbooth dan web page dengan fullscreen


DEVELOPER MODE
## 2) Mode Redesign Frontend (Helper sementara)

Gunakan saat tim UI mendesain ulang `/result` **tanpa** DSLRBooth (tidak ada sesi baru). Saat mode ini aktif, halaman `/result` akan otomatis menampilkan **JPEG terbaru** dari folder hasil untuk keperluan styling.

### Cara Aktifkan
**Backend** – jalankan FastAPI dengan flag fallback (default sudah `1`, tapi bisa dipaksa):
```bash
RESULT_FALLBACK_ENABLED=1 uvicorn backend.server.main:app --reload
```

**Frontend** – pastikan `frontend/.env.development` berisi:
```env
VITE_RESULT_FALLBACK=1
```
Lalu jalankan seperti biasa:
```bash
npm run dev
```

**Akses halaman**
- Buka `http://localhost:5173/result`.
- Jika **tidak ada** `sessionId` di `sessionStorage`, FE akan memanggil:
  ```
  /api/result?fallback=1
  ```
  dan menampilkan JPEG **terbaru** dari:
  ```
  backend/asset/hasil/foto-plus-overlay
  ```

### Potongan Kode Penting (sudah di-commit, ini hanya referensi)

**Vite proxy – `frontend/vite.config.js`**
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

**Form submit – `frontend/src/pages/Form.vue`**
- Menggunakan endpoint `/api`:
```js
const res = await fetch('/api/start-session', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(payload),
})
const r = await fetch(`/api/result?sessionId=${encodeURIComponent(sid)}`)
```

**Halaman hasil – `frontend/src/pages/Result.vue`**
- Jika tidak ada session, otomatis fallback:
```js
const sessionId = ref(sessionStorage.getItem('sessionId'))
const enableFallback = import.meta.env.VITE_RESULT_FALLBACK === '1'

async function loadOnce(){
  if (sessionId.value) {
    const ok = await fetchResult(`/api/result?sessionId=${encodeURIComponent(sessionId.value)}`)
    if (ok) return
  }
  if (enableFallback) {
    const ok = await fetchResult('/api/result?fallback=1')
    if (ok) {
      statusMsg.value = 'Menampilkan contoh hasil untuk desain.'
      return
    }
  }
  statusMsg.value = sessionId.value ? 'Hasil belum siap.' : 'Session tidak ditemukan.'
}
```

**Backend flag – `backend/server/main.py`**
```python
try:
    DEV_FALLBACK_ENABLED = bool(int(os.environ.get('RESULT_FALLBACK_ENABLED', '1')))
except Exception:
    DEV_FALLBACK_ENABLED = False
```
Endpoint `/result` tetap mendukung alur real session; **fallback** hanya dipakai jika flag aktif atau query `?fallback=1` diberikan.

---

## 3) Kembali ke Alur DSLR Normal

Jika pekerjaan frontend sudah selesai, **cukup ubah environment variable** dan **restart**. Tidak perlu ubah kode.

1. **Matikan fallback**
   - Backend:
     ```bash
     RESULT_FALLBACK_ENABLED=0 uvicorn backend.server.main:app --reload
     ```
   - Frontend:
     - Hapus atau set `VITE_RESULT_FALLBACK=0` di `.env.development`
     - **Restart** Vite (`npm run dev`)
2. Setelah restart, `/result` kembali **wajib** `sessionId` dari pipeline DSLR. Perilaku Vue akan sama seperti alur awal.

### Opsional: Revert Penuh (kalau mau kembali ke struktur awal proyek)
- Kembalikan proxy di `frontend/vite.config.js` untuk `/start-session` dan `/result`
- Kembalikan URL fetch di `frontend/src/pages/Form.vue`
- Kembalikan script `frontend/src/pages/Result.vue` **tanpa** fallback
- Jadikan `sessionId` **wajib** di `backend/server/main.py`

Semua versi asli ada di git history, jadi cukup `git checkout <commit>` pada file terkait.

---

## 4) Troubleshooting Singkat

- **Gambar tidak muncul saat redesign**  
  Cek berurutan:
  1) `RESULT_FALLBACK_ENABLED=1` aktif di backend
  2) `VITE_RESULT_FALLBACK=1` di FE `.env.development`
  3) Proxy `/api` aktif di `vite.config.js`
  4) Ada file JPEG terbaru di `backend/asset/hasil/foto-plus-overlay`
  5) Tidak ada error CORS/proxy di browser console

- **`/api/result` balas “Hasil belum siap.”**  
  Pastikan proses capture/overlay selesai & file sudah tersimpan di folder hasil.

- **“Session tidak ditemukan.”**  
  Pastikan FE menyimpan `sessionId` setelah `/api/start-session` berhasil.

- **Kiosk tidak fullscreen**  
  Pastikan argumen Chrome sesuai contoh ( `--kiosk`, `--start-fullscreen`, `--disable-infobars` ).

---

## 5) Catatan
- Contoh perintah di atas untuk development lokal.
- Sesuaikan path/command bila OS/struktur berbeda.
- Untuk produksi: gunakan ASGI server + reverse proxy (Nginx/Caddy), environment yang aman, dan log/monitoring yang memadai.
