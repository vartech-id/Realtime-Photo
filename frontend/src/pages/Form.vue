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
  const res = await fetch('/api/start-session', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify(payload),
  })
  if(!res.ok){ alert('Gagal start-session'); return }
  const data = await res.json()
  sessionStorage.setItem('sessionId', data.sessionId)

  // waiting overlay + polling
  waiting.value = true
  statusMsg.value = 'Silakan foto di dslrBooth dan tekan Done...'
  const sid = data.sessionId

  ;(async function poll(){
    while(true){
      const r = await fetch(`/result?sessionId=${encodeURIComponent(sid)}`)
      if(r.status === 200){ router.push('/result'); return }
      await new Promise(r=>setTimeout(r, 1000))
    }
  })()
}
</script>

<template>
  <div class="min-h-screen bg-neutral-900 text-white grid place-items-center">
    <main class="w-full max-w-md p-6 relative">
      <h1 class="text-2xl font-bold mb-6">Data Peserta</h1>

      <form class="space-y-4" @submit="submitForm">
        <input v-model="name" class="w-full px-4 py-3 rounded-md text-black" placeholder="Nama" required />
        <div class="flex items-center gap-4">
          <label class="flex items-center gap-2">
            <input type="radio" name="vaccinated" value="true" v-model="vaccinated" required>
            <span>Sudah divaksin</span>
          </label>
          <label class="flex items-center gap-2">
            <input type="radio" name="vaccinated" value="false" v-model="vaccinated" required>
            <span>Belum</span>
          </label>
        </div>
        <button class="w-full py-3 bg-white text-black font-bold rounded-md">Submit</button>
      </form>

      <!-- Waiting overlay -->
      <div v-if="waiting" class="absolute inset-0 bg-black/70 backdrop-blur-sm flex flex-col items-center justify-center rounded-md">
        <div class="w-12 h-12 rounded-full border-4 border-white/30 border-t-white animate-spin"></div>
        <p class="mt-4 text-center text-neutral-200">{{ statusMsg }}</p>
        <p class="text-xs text-neutral-400 mt-2">Menunggu hasil...</p>
      </div>
    </main>
  </div>
</template>


