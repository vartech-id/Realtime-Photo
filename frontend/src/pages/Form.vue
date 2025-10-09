<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const name = ref('')
const vaccinated = ref('')
const overlayChoice = computed(() => vaccinated.value === 'true' ? 'B' : 'A')
const waiting = ref(false)
const statusMsg = ref('')

async function submitForm(e){
    e.preventDefault()
    if(!name.value || vaccinated.value===''){ alert('Lengkapi data'); return }

    const isVaccinated = vaccinated.value === 'true'
    const payload = {
        name: name.value.trim(),
        overlay: overlayChoice.value,
        vaccinated: isVaccinated,
    }
    waiting.value = true
    statusMsg.value = 'Mengirim data peserta...'
    try {
        const res = await fetch('/api/start-session', {
            method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify(payload),
        })
        if(!res.ok){
            let message = 'Gagal start-session'
            try{
                const detail = await res.json()
                if(detail?.detail){ message = detail.detail }
            }catch{}
            throw new Error(message)
        }
        const data = await res.json()
        sessionStorage.setItem('sessionId', data.sessionId)

        // waiting overlay + polling
        statusMsg.value = 'Silakan foto di dslrBooth dan tekan Done...'
        const sid = data.sessionId

        ;(async function poll(){
            while(true){
                const r = await fetch(`/result?sessionId=${encodeURIComponent(sid)}`)
                if(r.status === 200){ router.push('/result'); return }
                await new Promise(r=>setTimeout(r, 1000))
            }
        })()
    } catch (err){
        waiting.value = false
        statusMsg.value = ''
        alert(err instanceof Error ? err.message : 'Gagal start-session')
    }
}
</script>

<template>
    <div class="min-h-screen bg-cover bg-center bg-no-repeat text-white grid place-items-center relative overflow-hidden" style="background-image: url('/images/bg-home.png')">
        <!-- Optional overlay for better text readability -->
        <div class="absolute inset-0 bg-black/40"></div>
        <main class="w-full max-w-4xl p-16 relative z-10 bg-black/20 backdrop-blur-sm rounded-3xl border border-white/20">
            <h1 class="text-8xl font-bold mb-16 text-center">Data Peserta</h1>

            <form class="space-y-12" @submit="submitForm">
                <input v-model="name" class="w-full px-12 py-8 rounded-2xl text-black text-4xl" placeholder="Nama" required />
                <div class="flex items-center gap-12 justify-center">
                    <label class="flex items-center gap-6 text-4xl">
                        <input type="radio" name="vaccinated" value="true" v-model="vaccinated" required class="w-10 h-10">
                        <span>Sudah divaksin</span>
                    </label>
                    <label class="flex items-center gap-6 text-4xl">
                        <input type="radio" name="vaccinated" value="false" v-model="vaccinated" required class="w-10 h-10">
                        <span>Belum</span>
                    </label>
                </div>
                <button class="w-full py-8 bg-white text-white font-bold rounded-2xl text-5xl" style="background-image: url('/images/texture.png'); background-size: cover; background-position: center; background-repeat: no-repeat;">Submit</button>
            </form>

            <!-- Waiting overlay -->
            <div v-if="waiting" class="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center rounded-3xl">
                <div class="w-32 h-32 rounded-full border-8 border-white/30 border-t-white animate-spin"></div>
                <p class="mt-12 text-center text-neutral-200 text-4xl font-medium">{{ statusMsg }}</p>
                <p class="text-3xl text-neutral-400 mt-6">Menunggu hasil...</p>
            </div>
        </main>
    </div>
</template>

