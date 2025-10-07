import json
import os
import asyncio
import time
import logging
from typing import Dict, Any
import io # Digunakan untuk menangani gambar QR di memori
import qrcode # Pustaka QR Code
from PIL import Image # Pustaka yang dibutuhkan qrcode untuk output image

from fastapi import FastAPI, Request, status
# Tambahkan StreamingResponse untuk mengirim gambar QR
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# Import untuk memantau folder lokal
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# --- KONFIGURASI KEAMANAN LOKAL ---
# Menonaktifkan pemeriksaan HTTPS untuk lingkungan lokal (http://localhost)
os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

# --- KONFIGURASI APLIKASI ---
# File untuk menyimpan token persisten (Refresh Token)
TOKEN_FILE = 'token.json'
# File kredensial (Client ID/Secret) dari Google Cloud Console
CLIENT_SECRETS_FILE = 'client_secrets.json'

# Scope izin yang diperlukan: Akses penuh ke Google Drive
SCOPES = ['https://www.googleapis.com/auth/drive']

# --- KONFIGURASI FOLDER SINKRONISASI ---
# 1. ID Folder Google Drive target tempat file akan diunggah. GANTI ID INI!
TARGET_FOLDER_ID = '1HuWlXTY_DWxEnTC2vHrlfSiTRUHwhcz8' 

# 2. Path Folder Lokal yang akan dipantau. GANTI PATH INI!
# Pastikan folder ini ada. Gunakan path absolut untuk keamanan terbaik.
LOCAL_FOLDER_PATH = './sync_folder' 

# Variabel global untuk menyimpan kredensial yang sudah terotorisasi
CREDENTIALS: Credentials = None
DRIVE_SERVICE = None

# Variabel global untuk menyimpan event loop utama (SOLUSI UNTUK ERROR ASYNCIO)
MAIN_ASYNC_LOOP = None

# --- DATA PUBLIK ---
# Tempat menyimpan metadata file yang sudah diproses (di-upload)
PROCESSED_FILES: Dict[str, Any] = {}
# Set untuk melacak file yang sedang diproses (untuk menghindari duplikasi saat watch event)
FILES_IN_PROGRESS = set()
# Variabel untuk melacak ID file yang terakhir diunggah
LATEST_PROCESSED_FILE_ID: str | None = None

# Inisialisasi FastAPI
app = FastAPI(title="Local Folder Sync to Google Drive")


# --- UTILITY FUNCTIONS (SAMA) ---

def save_credentials(creds: Credentials):
    """Menyimpan kredensial (termasuk Refresh Token) ke token.json"""
    print(f"Token berhasil disimpan ke {TOKEN_FILE}")
    with open(TOKEN_FILE, 'w') as token:
        token.write(creds.to_json())

def load_credentials() -> Credentials | None:
    """Memuat kredensial dari token.json jika ada"""
    if os.path.exists(TOKEN_FILE):
        print(f"Memuat kredensial dari {TOKEN_FILE}")
        with open(TOKEN_FILE, 'r') as token:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
            if creds.refresh_token:
                return creds
    return None

def refresh_or_authorize_credentials():
    """Memastikan CREDENTIALS terisi atau memulai flow OAuth atau merefresh token"""
    global CREDENTIALS, DRIVE_SERVICE
    
    creds = load_credentials()
    if not creds:
        CREDENTIALS = None
        DRIVE_SERVICE = None
        return
    
    if creds.expired and creds.refresh_token:
        print("Access Token kedaluwarsa, mencoba refresh...")
        try:
            creds.refresh(GoogleAuthRequest())
            save_credentials(creds)
            print("Refresh Token berhasil.")
        except Exception as e:
            print(f"ERROR: Gagal merefresh token: {e}")
            return
        
    CREDENTIALS = creds
    DRIVE_SERVICE = build('drive', 'v3', credentials=CREDENTIALS)

def get_drive_service():
    """Mendapatkan Drive Service setelah memastikan kredensial valid"""
    if not DRIVE_SERVICE:
        refresh_or_authorize_credentials()
    return DRIVE_SERVICE


# --- LOGIKA SINKRONISASI LOKAL (WATCHDOG HANDLER) ---

async def upload_file_to_drive(file_path: str):
    """Mengunggah file dari jalur lokal ke Google Drive."""
    global LATEST_PROCESSED_FILE_ID
    service = get_drive_service()
    
    upload_success = False # Flag untuk melacak keberhasilan upload
    
    # Pastikan kredensial sudah dimuat dan service tersedia
    if not service:
        logging.error("[DRIVE] Service unavailable when uploading %s", file_path)
        FILES_IN_PROGRESS.discard(file_path)
        return

    file_name = os.path.basename(file_path)
    absolute_path = os.path.abspath(file_path)
    print(f"-> Mengunggah file: {file_name} dari {absolute_path}")
    logging.info("[DRIVE] Upload start %s -> %s", file_name, absolute_path)

    try:
        # File metadata
        file_metadata = {
            'name': file_name,
            'parents': [TARGET_FOLDER_ID] 
        }

        # Media object untuk upload
        media = MediaFileUpload(absolute_path, resumable=True)

        # Melakukan upload
        # Minta fields webViewLink dan webContentLink
        file = service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, webViewLink, webContentLink'
        ).execute()

        # Menyimpan ke cache yang sudah diproses
        PROCESSED_FILES[file['id']] = {
            'name': file_name,
            'share_link': file.get('webViewLink'),
            'download_link': file.get('webContentLink'),
            'processed_time': time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
        }
        
        # --- LOGIKA BARU: SET ID FILE TERBARU ---
        LATEST_PROCESSED_FILE_ID = file['id']
        
        print(f"   [SUCCESS] File {file_name} berhasil diunggah. Drive ID: {file['id']}")
        logging.info("[DRIVE] Upload success %s id=%s", file_name, file['id'])
        upload_success = True # Set flag berhasil

    except Exception as e:
        if "No such file or directory" in str(e):
             print(f"   [WARNING] File {file_name} tidak ditemukan (mungkin dihapus/dipindahkan). Melewati.")
             logging.warning("[DRIVE] Upload skipped missing file %s: %s", file_name, e)
        else:
            print(f"   [ERROR] Gagal mengunggah file {file_name}: {e}")
            logging.exception("[DRIVE] Upload failed %s", file_name)
    finally:
        # Hapus dari set in progress setelah selesai
        FILES_IN_PROGRESS.discard(file_path)
        
        # --- LOGIKA TAMBAHAN: HAPUS FILE LOKAL SETELAH BERHASIL DIUPLOAD ---
        if upload_success:
            try:
                os.remove(absolute_path)
                print(f"   [CLEANUP] File lokal {file_name} berhasil dihapus.")
            except Exception as e:
                print(f"   [CLEANUP ERROR] Gagal menghapus file lokal {file_path}: {e}")
                logging.warning("[DRIVE] Cleanup failed %s: %s", file_name, e)
        # ------------------------------------------------------------------


class LocalChangeHandler(FileSystemEventHandler):
    """
    Menangani event filesystem lokal (seperti file dibuat).
    Memanggil fungsi async di event loop utama menggunakan run_coroutine_threadsafe.
    """
    def on_created(self, event):
        global MAIN_ASYNC_LOOP
        
        # Abaikan event jika itu direktori atau jika path sudah sedang diproses
        if event.is_directory or event.src_path in FILES_IN_PROGRESS:
            return

        file_path = event.src_path
        
        # Penundaan sedikit (debounce) untuk memastikan file selesai ditulis sebelum di-upload
        time.sleep(1) 
        
        # Pastikan file masih ada dan bukan file temporary
        if os.path.exists(file_path) and not os.path.basename(file_path).startswith('.'):
            print(f"[WATCH] File baru terdeteksi: {file_path}")
            FILES_IN_PROGRESS.add(file_path)
            
            # PENTING: Menggunakan MAIN_ASYNC_LOOP yang sudah disimpan
            if MAIN_ASYNC_LOOP:
                # Menggunakan run_coroutine_threadsafe untuk mengirim tugas ke main loop
                asyncio.run_coroutine_threadsafe(upload_file_to_drive(file_path), MAIN_ASYNC_LOOP)
            else:
                print("ERROR: MAIN_ASYNC_LOOP belum disiapkan. Sinkronisasi gagal.")


# --- SETUP WATCHER (WATCHDOG) ---
observer = None

def start_local_watcher():
    """Memulai pemantauan folder lokal menggunakan Watchdog."""
    global observer
    
    # Pastikan folder lokal ada
    if not os.path.exists(LOCAL_FOLDER_PATH):
        os.makedirs(LOCAL_FOLDER_PATH)
        print(f"[SETUP] Folder lokal dibuat: {LOCAL_FOLDER_PATH}")

    event_handler = LocalChangeHandler()
    observer = Observer()
    observer.schedule(event_handler, LOCAL_FOLDER_PATH, recursive=False)
    observer.start()
    print(f"[WATCHER] Mulai memantau folder lokal: {LOCAL_FOLDER_PATH}")

def stop_local_watcher():
    """Menghentikan pemantauan folder lokal."""
    global observer
    if observer:
        observer.stop()
        observer.join()
        print("[WATCHER] Pemantauan folder lokal dihentikan.")


# --- ENDPOINT GENERATOR QR CODE ---

@app.get("/qr/{file_id}", tags=["QR Code"], response_class=StreamingResponse)
async def qr_code_generator(file_id: str):
    """Menghasilkan QR Code untuk link berbagi file Drive."""
    file_data = PROCESSED_FILES.get(file_id)
    if not file_data:
        # Jika file ID tidak ada, kembalikan gambar placeholder atau 404
        return RedirectResponse(url="/", status_code=status.HTTP_404_NOT_FOUND)

    # Link yang akan di-encode adalah link view file di Google Drive
    link = file_data['share_link']
    
    # 1. Buat objek QR Code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(link)
    qr.make(fit=True)

    # 2. Buat gambar QR
    img = qr.make_image(fill_color="black", back_color="white")

    # 3. Simpan ke buffer memori
    buffer = io.BytesIO()
    # Simpan gambar ke buffer dalam format PNG
    img.save(buffer, format="PNG") 
    buffer.seek(0)
    
    # 4. Kembalikan sebagai StreamingResponse dengan media_type yang benar
    return StreamingResponse(buffer, media_type="image/png")


# --- ENDPOINTS OTORISASI & HOME ---

@app.on_event("startup")
async def startup_event():
    """Jalankan saat server startup, coba muat token dan mulai watcher."""
    global MAIN_ASYNC_LOOP
    # Tangkap event loop utama FastAPI/Uvicorn saat startup
    MAIN_ASYNC_LOOP = asyncio.get_running_loop()
    print("Async main loop berhasil ditangkap.")
    
    refresh_or_authorize_credentials()
    start_local_watcher()

@app.on_event("shutdown")
def shutdown_event():
    """Jalankan saat server shutdown, hentikan watcher."""
    stop_local_watcher()
    
@app.get("/", response_class=HTMLResponse, tags=["Sinkronisasi Status"])
async def home():
    """Halaman Utama: Memulai proses otorisasi atau menampilkan status sinkronisasi."""
    global CREDENTIALS
    
    # 1. Cek status otorisasi
    if CREDENTIALS and CREDENTIALS.valid:
        
        # 2. Logic untuk File Terakhir dan QR Code
        latest_file_html = ""
        if LATEST_PROCESSED_FILE_ID and LATEST_PROCESSED_FILE_ID in PROCESSED_FILES:
            data = PROCESSED_FILES[LATEST_PROCESSED_FILE_ID]
            
            qr_link = f"/qr/{LATEST_PROCESSED_FILE_ID}"
            preview_link = data['share_link'] 
            
            latest_file_html = f"""
            <h3 class="text-xl font-semibold mb-4 text-gray-800">File Terakhir Diunggah:</h3>
            <div class="flex flex-col md:flex-row items-stretch justify-center gap-6 p-6 border border-indigo-200 rounded-xl shadow-lg bg-white">
                
                <!-- Kolom 1: Link dan Nama File -->
                <div class="flex-1 flex flex-col items-center justify-center p-4 bg-indigo-50/50 rounded-lg">
                    <p class="text-2xl font-bold mb-3 text-indigo-700 break-words text-center">{data['name']}</p>
                    <p class="text-sm font-medium mb-1 text-gray-600">Diunggah pada: {data['processed_time']}</p>
                    <p class="text-lg font-medium mt-3 mb-2 text-gray-800">Tautan Drive:</p>
                    <a href="{preview_link}" target="_blank" class="text-blue-600 hover:text-blue-800 underline break-words text-center text-sm p-2 bg-white rounded-md border border-gray-200 w-full max-w-xs">
                        {preview_link.split('//')[1].split('/')[0]}...
                    </a>
                </div>
                
                <!-- Kolom 2: QR Code -->
                <div class="flex-none flex flex-col items-center justify-center p-4 bg-white border border-gray-200 rounded-lg shadow-inner">
                    <p class="text-md font-medium mb-3 text-gray-600">Scan untuk Akses:</p>
                    <img src="{qr_link}" alt="QR Code untuk {data['name']}" class="w-48 h-48 border-4 border-gray-100 rounded-lg shadow-xl">
                </div>
            </div>
            """
        else:
            latest_file_html = "<p class='mt-4 text-red-500'>Belum ada file yang diunggah sejak server dimulai.</p>"


        # 3. Tampilkan riwayat file
        file_list_html = ""
        if PROCESSED_FILES:
            file_list_html = "<ul class='space-y-2'>"
            for file_id, data in PROCESSED_FILES.items():
                file_list_html += f"<li class='flex justify-between items-center text-sm'><span class='font-medium text-gray-700'>**{data['name']}**</span><a href='{data['share_link']}' target='_blank' class='text-xs text-blue-500 hover:text-blue-700 underline'>Link Drive</a></li>"
            file_list_html += "</ul>"
        else:
            file_list_html = "<p class='text-sm text-gray-500'>Riwayat kosong.</p>"

        # 4. Tampilkan status
        return f"""
        <html>
            <head>
                <title>Status Sinkronisasi Lokal -> Drive</title>
                <script src="https://cdn.tailwindcss.com"></script>
                <style>
                    body {{ font-family: 'Inter', sans-serif; }}
                </style>
            </head>
            <body class="bg-gray-50 min-h-screen">
                <div class="max-w-4xl mx-auto p-6 lg:p-12">
                    <h1 class="text-3xl font-bold mb-8 text-gray-900 border-b pb-3">FastAPI Local Drive Sync</h1>
                    
                    <div class="p-6 bg-green-50 border border-green-300 rounded-xl mb-10 shadow-md">
                        <h2 class="text-xl font-semibold text-green-800">Status: Sudah Terotorisasi (Aktif)</h2>
                        <p class="mt-2 text-sm text-green-700">Folder Lokal Diawasi: <code>{LOCAL_FOLDER_PATH}</code></p>
                        <p class="text-sm text-green-700">Folder Drive Target: <code>{TARGET_FOLDER_ID}</code></p>
                        <a href="/test-drive" class="mt-3 inline-block text-blue-600 hover:text-blue-800 text-sm font-medium">[Coba Panggil Drive API (Uji Koneksi)]</a>
                    </div>
                    
                    {latest_file_html}

                    <hr class="my-10 border-gray-300">

                    <h3 class="text-xl font-semibold mb-4 text-gray-800">Riwayat Sinkronisasi (Sejak Server Dimulai):</h3>
                    <div class="bg-white p-4 rounded-lg shadow-md max-h-60 overflow-y-auto border border-gray-100">
                        {file_list_html}
                    </div>
                </div>
            </body>
        </html>
        """
    
    # Jika belum terotorisasi
    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRETS_FILE, SCOPES, redirect_uri='http://localhost:8000/oauth2callback'
    )
    auth_url, _ = flow.authorization_url(prompt='consent')
    
    return f"""
    <html>
        <head>
            <title>Perlu Otorisasi</title>
            <style>body{{font-family: sans-serif; padding: 20px;}}</style>
        </head>
        <body>
            <h2>Perhatian: Aplikasi Perlu Izin Google Drive</h2>
            <p>Klik tombol di bawah ini untuk memulai proses otorisasi. Ini hanya perlu dilakukan sekali.</p>
            <a href="{auth_url}">
                <button style="padding: 10px 20px; font-size: 16px; cursor: pointer;">
                    Berikan Izin ke Google Drive
                </button>
            </a>
            <p>Pastikan <code>client_secrets.json</code> dan folder lokal <code>{LOCAL_FOLDER_PATH}</code> sudah siap.</p>
        </body>
    </html>
    """

@app.get("/oauth2callback", tags=["Sinkronisasi Status"])
async def oauth2callback(request: Request):
    """Endpoint callback otorisasi."""
    global CREDENTIALS
    
    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRETS_FILE, SCOPES, redirect_uri='http://localhost:8000/oauth2callback'
    )
    
    flow.fetch_token(
        authorization_response=str(request.url)
    )
    
    creds = flow.credentials
    save_credentials(creds)
    
    refresh_or_authorize_credentials()

    return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)
    
# --- ENDPOINT UJI COBA (Tetap sama) ---

@app.get("/test-drive", tags=["Test"])
async def test_drive_api():
    """Menguji apakah API sudah bisa dipanggil."""
    if not DRIVE_SERVICE:
        return {"status": "error", "message": "API Service belum terotorisasi atau dimuat."}
    
    try:
        results = DRIVE_SERVICE.files().list(
            pageSize=10, 
            fields="nextPageToken, files(id, name, mimeType)"
        ).execute()
        
        files = results.get('files', [])
        
        return {
            "status": "success",
            "message": "Panggilan Drive API berhasil!",
            "first_10_files": [{"id": f['id'], "name": f['name'], "type": f['mimeType']} for f in files]
        }
    except Exception as e:
        return {"status": "error", "message": f"Gagal memanggil Drive API: {e}"}
    
