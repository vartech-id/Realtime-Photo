
# 📁 Sinkronisasi Folder Lokal ke Google Drive (FastAPI Watcher)

Aplikasi ini menggunakan **FastAPI** dan pustaka **watchdog** untuk memantau folder lokal. Setiap ada file baru, aplikasi otomatis **mengunggah** ke folder **Google Drive** yang Anda tentukan dan menampilkan **status** serta **QR Code** untuk file terakhir (mudah dibagikan).

---

## 🚀 Prasyarat
- Python **3.8+**
- Virtualenv/venv (disarankan)

Install dependensi:
```bash
pip install fastapi uvicorn google-auth-oauthlib google-api-python-client watchdog qrcode[pil]
```

---

## 🛠️ Langkah 1 — Setup Google Cloud Console (Wajib sekali)
Ikuti tahapan berikut untuk mendapatkan `client_secrets.json` dan izin yang benar.

### 1) Buat Proyek & Aktifkan API
- Buka **https://console.cloud.google.com/**
- Buat **Project** baru (mis. *Local Drive Sync App*).
- Menu **APIs & Services → Library** → cari **Google Drive API** → **Enable**.

### 2) Atur OAuth Consent Screen
- **APIs & Services → OAuth consent screen**
- **User type**: **External** (atau **Internal** jika pakai Workspace dan hanya untuk user dalam domain).
- Isi **App name**, **Support email**, **Developer email** → **Save**.
- **Data Access / Scopes**: tambahkan **`https://www.googleapis.com/auth/drive.file`** (*least privilege*; cukup untuk upload & kelola file yang dibuat app).
- **Audience / Test users**: tambahkan alamat **Gmail** Anda (dan rekan tester).

> **Catatan:** Hindari scope `.../auth/drive` (full access) kecuali Anda benar-benar butuh akses ke seluruh Drive.

### 3) Buat Kredensial & Unduh JSON
Pilih salah satu cara sesuai arsitektur aplikasi Anda:

**Opsi A — Desktop App (direkomendasikan untuk quick test / single-user)**  
- **APIs & Services → Credentials → Create credentials → OAuth client ID**  
- **Application type**: **Desktop app** → **Create** → **Download JSON** → simpan sebagai **`client_secrets.json`**.

**Opsi B — Web Application (untuk FastAPI dengan callback)**  
- **APIs & Services → Credentials → Create credentials → OAuth client ID**  
- **Application type**: **Web application**  
- **Authorized redirect URIs**: tambahkan `http://localhost:8000/oauth2callback`  
- **Create** → **Download JSON** → simpan sebagai **`client_secrets.json`**.

---

## ⚙️ Langkah 2 — Konfigurasi Lokal
Edit variabel konfigurasi pada `main.py` (atau file config Anda):

| Variabel            | Deskripsi |
|---------------------|-----------|
| `TARGET_FOLDER_ID`  | **ID folder** Google Drive tujuan upload (salin dari URL folder Drive setelah `folders/`). |
| `LOCAL_FOLDER_PATH` | **Folder lokal** yang dipantau (mis. `./test-upload`). |

> Simpan `client_secrets.json` **bersebelahan** dengan `main.py`. Saat pertama kali berjalan, aplikasi akan memicu login Google dan menyimpan **`token.json`** (refresh token) di mesin tersebut.

---

## ▶️ Langkah 3 — Jalankan & Otorisasi
1. Jalankan server:
   ```bash
   uvicorn main:app --reload
   ```
2. Buka **http://localhost:8000/**  
   - Jika pertama kali, Anda akan diarahkan untuk **authorize**. Klik **Lanjutkan/Izinkan**.  
   - Setelah sukses, halaman utama menampilkan status **“Sudah Terotorisasi (Aktif)”**.
3. Uji sinkronisasi:
   - Aplikasi akan membuat folder lokal sesuai `LOCAL_FOLDER_PATH` bila belum ada.
   - **Salin** file (gambar/dokumen) ke folder tersebut.
   - Periksa terminal: akan muncul log **[SUCCESS]** ketika unggah selesai.
   - **Refresh** halaman **http://localhost:8000/** → QR Code file terakhir tampil.

---

## 💡 Fitur Utama
- **Sinkronisasi Real-time** — Watchdog mendeteksi file baru secara instan.
- **Pembersihan Otomatis (opsional)** — Hapus file lokal setelah upload sukses agar hemat ruang.
- **QR Code Sharing** — Tautan berbagi file terakhir disajikan sebagai **QR** untuk di-scan pengunjung.

---

## 🔒 Catatan Keamanan & Operasional
- Gunakan scope **`drive.file`** (lebih aman & mudah diverifikasi).  
- Batasi **concurrency** upload (mis. 2–4) & pakai **Resumable Upload** dengan retry/backoff.  
- Tambahkan **debounce** & cek **ukuran stabil** sebelum upload untuk menghindari file yang belum selesai ditulis.  
- Simpan `client_secrets.json` & `token.json` di lokasi yang hanya bisa diakses oleh akun sistem yang menjalankan aplikasi.

---

## ❓ FAQ Singkat
- **Apakah ada batas 100?** Itu batas **jumlah user tester** pada mode *Testing*, **bukan** batas upload.
- **Berapa batas ukuran file?** Hingga **5 TB** per file (tergantung kuota Drive).
- **Perlu verifikasi app?** Hanya jika ingin menghapus layar *“unverified app”* & batas 100 tester. Ajukan di **Verification Center**.

---

**Selesai!** Aplikasi FastAPI watcher Anda siap memantau folder lokal dan mengunggah file ke Google Drive dengan aman.
