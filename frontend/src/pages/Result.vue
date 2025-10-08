<script setup>
import { onMounted, ref } from 'vue'

const imgUrl = ref(null)
const fileId = ref(null)
const statusMsg = ref('Memuat hasil...')
const sessionId = ref(sessionStorage.getItem('sessionId'))
const enableFallback = import.meta.env.VITE_RESULT_FALLBACK === '1'

const delay = ms => new Promise(resolve => setTimeout(resolve, ms))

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
        const result = await fetchResult(`/api/result?sessionId=${encodeURIComponent(sessionId.value)}`, 'session')
        if (result === 'ready' || result === 'expired' || result === 'error') return
        await delay(800)
    }
}

async function fetchResult(url, forcedSource) {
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
        apply(data, source)
        return 'ready'
    } catch (err) {
        console.error(err)
        statusMsg.value = 'Gagal memuat hasil.'
        return 'error'
    }
}

function apply(d, source) {
    const url = d.image_url || d.imgUrl || d.url || d.file
    if (!url) {
        statusMsg.value = 'URL hasil tidak ditemukan.'
        return
    }
    const sep = url.includes('?') ? '&' : '?'
    imgUrl.value = `${url}${sep}v=${Date.now()}`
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
}

onMounted(loadOnce)
</script>

<template>
    <div class="min-h-screen bg-cover bg-center bg-no-repeat text-white grid place-items-center" 
        style="background-image: url('/images/bg-home.png')">
        <!-- Background overlay for better text readability -->
        <div class="absolute inset-0 bg-black/30"></div>
        
        <main class="w-full max-w-[540px] relative z-10 mt-32">
            <h1 class="text-xl font-bold mb-4">Hasil Foto</h1>
            <div class="relative w-[540px] h-[960px] bg-black overflow-hidden mb-4">
                <img v-if="imgUrl" :src="imgUrl" class="absolute inset-0 w-full h-full object-cover" alt="hasil" />
                <div v-else class="absolute inset-0 grid place-items-center text-neutral-400">{{ statusMsg }}</div>
            </div>
            <div class="flex gap-3">
                <button 
                    class="px-6 py-3 bg-cover bg-center bg-no-repeat text-white font-bold rounded-md shadow-lg hover:scale-105 transition-transform duration-200" 
                    style="background-image: url('/images/texture.png')"
                    @click="alert('QR coming soon')">
                    QR
                </button>
                <router-link 
                    to="/" 
                    class="px-6 py-3 bg-cover bg-center bg-no-repeat text-white font-bold rounded-md shadow-lg hover:scale-105 transition-transform duration-200 inline-block text-center" 
                    style="background-image: url('/images/texture.png')">
                    Home
                </router-link>
            </div>
            <p class="text-sm text-neutral-200 mt-3">{{ statusMsg }}</p>
        </main>
    </div>
</template>
