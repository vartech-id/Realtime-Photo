<script setup>
import { computed, onMounted, ref } from "vue"

const imgUrl = ref(null)
const baseImgUrl = ref(null)
const fileId = ref(null)
const statusMsg = ref('Memuat hasil...')
const sessionId = ref(sessionStorage.getItem('sessionId'))
const enableFallback = import.meta.env.VITE_RESULT_FALLBACK === '1'
const drive = ref(null)
const showQr = ref(false)
const qrUrl = ref(null)
const backendOrigin = (() => {
  const configured = import.meta.env.VITE_BACKEND_BASE_URL?.trim()
  if (configured) {
    try {
      return new URL(configured).origin
    } catch {
      console.warn('VITE_BACKEND_BASE_URL invalid, falling back to inferred origin')
    }
  }
  const port = import.meta.env.VITE_BACKEND_PORT || '8000'
  const { protocol, hostname } = window.location
  return `${protocol}//${hostname}:${port}`
})()

const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
const driveReady = computed(() => drive.value?.status === 'ready')
const driveStatusMsg = computed(() => {
  const info = drive.value
  if (!info || !info.status) return null
  if (info.status === 'ready') return 'Tautan Google Drive siap.'
  if (info.status === 'uploading' || info.status === 'pending') return 'Mengunggah ke Google Drive...'
  if (info.status === 'error') return info.message ? `Upload gagal: ${info.message}` : 'Upload ke Google Drive gagal.'
  return null
})
const driveShareLink = computed(() => drive.value?.share_link ?? null)

async function loadOnce() {
    if (enableFallback) {
        if (sessionId.value) {
            const result = await fetchResult(`/api/result?sessionId=${encodeURIComponent(sessionId.value)}`)
        if (result === 'ready') return
        }
        const fallbackResult = await fetchResult('/api/result?fallback=1', 'fallback')
        if (fallbackResult !== 'ready') statusMsg.value = 'Hasil belum tersedia.'
        return
    }

  if (!sessionId.value) {
    statusMsg.value = 'Session tidak ditemukan.'
    return
  }
  statusMsg.value = 'Menunggu hasil dari booth...'
  while (true) {
    const currentSession = sessionId.value
    if (!currentSession) {
      statusMsg.value = 'Session tidak ditemukan.'
      return
    }
    const result = await fetchResult(`/api/result?sessionId=${encodeURIComponent(currentSession)}`, 'session')
    if (result === 'ready') {
      const activeSession = sessionId.value
      if (activeSession && !driveReady.value) {
        await pollDriveUntilReady(activeSession)
      }
      return
    }
    if (result === 'expired' || result === 'error') return
    await delay(800)
  }
}

async function pollDriveUntilReady(activeSession) {
  let attempts = 0
  while (sessionId.value === activeSession && !driveReady.value) {
    await delay(1500)
    attempts += 1
    const outcome = await fetchResult(
      `/api/result?sessionId=${encodeURIComponent(activeSession)}`,
      'session',
      { skipImageUpdate: true }
    )
    if (outcome === 'expired' || outcome === 'error') {
      return
    }
    if (attempts >= 120) {
      console.warn('Drive status polling timed out')
      return
    }
  }
}

async function fetchResult(url, forcedSource, options = {}) {
  try {
    const res = await fetch(url)
    if (res.status === 410) {
      statusMsg.value = 'Session kedaluwarsa.'
      return 'expired'
    }
    if (res.status !== 200) {
      return 'pending'
    }
    const data = await res.json()
    if (!data.ready) {
      return 'pending'
    }
    const source = forcedSource ?? res.headers.get('X-Result-Source') ?? undefined
    apply(data, source, options)
    return 'ready'
  } catch (err) {
    console.error(err)
    statusMsg.value = 'Gagal memuat hasil.'
    return 'error'
  }
}

function normalizeResultUrl(rawUrl) {
  if (!rawUrl) return null
  try {
    const parsed = new URL(rawUrl, backendOrigin)
    if (import.meta.env.DEV) {
      return `${parsed.pathname}${parsed.search}${parsed.hash}`
    }
    const isLoopback = ['127.0.0.1', 'localhost'].includes(parsed.hostname)
    if (isLoopback) {
      return new URL(`${parsed.pathname}${parsed.search}${parsed.hash}`, backendOrigin).href
    }
    return parsed.href
  } catch (err) {
    console.warn('Gagal menormalkan URL hasil, memakai nilai asli', err)
    return rawUrl
  }
}

function apply(d, source, options = {}) {
  const url = normalizeResultUrl(d.image_url || d.imgUrl || d.url || d.file)
  if (!url) {
    statusMsg.value = 'URL hasil tidak ditemukan.'
    return
  }
  const sep = url.includes('?') ? '&' : '?'
  const skipImageUpdate = options.skipImageUpdate
  if (!skipImageUpdate || !imgUrl.value || baseImgUrl.value !== url) {
    baseImgUrl.value = url
    imgUrl.value = `${url}${sep}v=${Date.now()}`
  }
  if (!skipImageUpdate) {
    showQr.value = false
  }
  const id = d.fileId ?? d.sessionId ?? d.name ?? null
  if (id) fileId.value = id
  if (d.sessionId && !sessionId.value) {
    sessionId.value = d.sessionId
    sessionStorage.setItem('sessionId', d.sessionId)
  }
  if (source === 'fallback') {
    statusMsg.value = 'Menampilkan contoh hasil untuk desain.'
  } else {
    statusMsg.value = fileId.value ? `File ${fileId.value} siap.` : 'Hasil siap.'
  }

  const normalizedDrive = d.drive ? { ...d.drive } : {}
  if (d.driveStatus && !normalizedDrive.status) normalizedDrive.status = d.driveStatus
  if (d.driveReady) normalizedDrive.status = 'ready'
  if (d.driveFileId && !normalizedDrive.file_id) normalizedDrive.file_id = d.driveFileId
  if (d.driveShareLink && !normalizedDrive.share_link) normalizedDrive.share_link = d.driveShareLink
  if (d.driveStatusMessage && !normalizedDrive.message) normalizedDrive.message = d.driveStatusMessage
  drive.value = Object.keys(normalizedDrive).length ? normalizedDrive : null

  if (d.driveReady && d.driveFileId) {
    const baseQrRaw = d.driveQrUrl
      ? normalizeResultUrl(d.driveQrUrl)
      : `/api/drive/qr/${encodeURIComponent(d.driveFileId)}`
    const baseQr = baseQrRaw || `/api/drive/qr/${encodeURIComponent(d.driveFileId)}`
    qrUrl.value = `${baseQr}${baseQr.includes('?') ? '&' : '?'}v=${Date.now()}`
  } else {
    qrUrl.value = null
  }
}

onMounted(loadOnce)
</script>

<template>
    <div class="min-h-screen bg-neutral-900 text-white grid place-items-center" style="background-image: url('/images/bg-home.png')">
        <main class="w-full max-w-[540px] mt-40">
            <!-- <h1 class="text-xl font-bold mb-4">Hasil Foto</h1> -->
            <div class="relative w-[540px] h-[960px] bg-black overflow-hidden mb-4">
                <img v-if="imgUrl" :src="imgUrl" class="absolute inset-0 w-full h-full object-cover" alt="hasil" />
                <div v-else class="absolute inset-0 grid place-items-center text-neutral-400">{{ statusMsg }}</div>
            </div>
            <div class="flex gap-3 items-start mt-14">
        <button
                  v-if="driveReady"
                  class="px-6 py-3 bg-cover bg-center bg-no-repeat text-white font-bold rounded-md shadow-lg hover:scale-105 transition-transform duration-200" 
                    style="background-image: url('/images/texture.png')"
                  @click="showQr = !showQr"
                >
                  {{ showQr ? 'Tutup QR' : 'QR' }}
                </button>
                <router-link 
                    to="/" 
                    class="px-6 py-3 bg-cover bg-center bg-no-repeat text-white font-bold rounded-md shadow-lg hover:scale-105 transition-transform duration-200 inline-block text-center" 
                    style="background-image: url('/images/texture.png')">
                    Home
                </router-link>
            </div>
            <p class="text-sm text-neutral-400 mt-3">{{ statusMsg }}</p>
            <p v-if="driveStatusMsg" class="text-sm text-neutral-400 mt-1">{{ driveStatusMsg }}</p>
            <!-- <a
                v-if="driveReady && driveShareLink"
                :href="driveShareLink"
                target="_blank"
                rel="noopener"
                class="block text-sm text-blue-300 underline mt-1"
            >
                Buka di Google Drive
            </a> -->
    <div 
        v-if="driveReady && showQr && qrUrl" 
        class="fixed inset-0 bg-black bg-opacity-80 grid place-items-center z-50 p-4" 
        @click.self="showQr = false"
      >
          <div class="bg-neutral-800 p-6 rounded-xl shadow-2xl flex flex-col items-center">
              <h2 class="text-xl font-bold mb-4">Pindai QR Code</h2>
              <img 
                  :src="qrUrl" 
                  class="w-64 h-64 border-4 border-neutral-600 rounded-lg bg-white p-2" 
                  alt="QR Google Drive" 
              />
              <button 
                  @click="showQr = false" 
                  class="mt-6 px-6 py-2 bg-white text-black font-bold rounded-md"
              >
                  Tutup
              </button>
          </div>
      </div>
        </main>
    </div>
</template>
