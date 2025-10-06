<script setup>
import { onMounted, ref } from 'vue'

const imgUrl = ref(null)
const fileId = ref(null)
const statusMsg = ref('Memuat hasil...')
const sid = sessionStorage.getItem('sessionId')

async function loadOnce(){
  if(!sid){ statusMsg.value = 'Session tidak ditemukan.'; return }
  const r = await fetch(`/result?sessionId=${encodeURIComponent(sid)}`)
  if(r.status !== 200){
    for(let i=0;i<10;i++){
      await new Promise(r=>setTimeout(r,600))
      const rr = await fetch(`/result?sessionId=${encodeURIComponent(sid)}`)
      if(rr.status===200){ const d = await rr.json(); apply(d); return }
    }
    statusMsg.value = 'Hasil belum siap.'; return
  }
  const d = await r.json()
  apply(d)
}
function apply(d){
  if(!d.ready){ statusMsg.value='Hasil belum siap.'; return }
  const url = d.image_url || d.imgUrl || d.url || d.file
  if(!url){ statusMsg.value='URL hasil tidak ditemukan.'; return }
  const sep = url.includes('?') ? '&' : '?'
  imgUrl.value = `${url}${sep}v=${Date.now()}`
  fileId.value = d.fileId ?? d.sessionId ?? null
  statusMsg.value = fileId.value ? `File ${fileId.value} siap.` : 'Hasil siap.'
}
onMounted(loadOnce)
</script>

<template>
  <div class="min-h-screen bg-neutral-900 text-white grid place-items-center">
    <main class="w-full max-w-[540px]">
      <h1 class="text-xl font-bold mb-4">Hasil Foto</h1>
      <div class="relative w-[540px] h-[960px] bg-black overflow-hidden mb-4">
        <img v-if="imgUrl" :src="imgUrl" class="absolute inset-0 w-full h-full object-cover" alt="hasil" />
        <div v-else class="absolute inset-0 grid place-items-center text-neutral-400">{{ statusMsg }}</div>
      </div>
      <div class="flex gap-3">
        <button class="px-4 py-2 bg-white text-black font-bold rounded-md" @click="alert('QR coming soon')">QR</button>
        <router-link to="/" class="px-4 py-2 bg-white text-black font-bold rounded-md">Home</router-link>
      </div>
      <p class="text-sm text-neutral-400 mt-3">{{ statusMsg }}</p>
    </main>
  </div>
</template>

