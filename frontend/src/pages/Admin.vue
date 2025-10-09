<script setup>
import { computed, onMounted, onBeforeUnmount, reactive, ref, watch } from 'vue'

const loading = ref(true)
const saving = ref(false)
const errorMsg = ref('')
const successMsg = ref('')
const sampleText = ref('Nama Peserta')

const fontPath = ref('')
const defaults = reactive({})
const overlays = reactive({})
const overlayFiles = reactive({})
const activeKey = ref('')

const containerRef = ref(null)
const textRef = ref(null)
const dragging = ref(false)
const dragOffset = reactive({ x: 0, y: 0 })

const preview = reactive({
  naturalWidth: 0,
  naturalHeight: 0,
  displayWidth: 360,
  displayHeight: 360,
})
const zoom = ref(40)

const overlayKeys = computed(() => Object.keys(overlays))
const activeOverlay = computed(() => overlays[activeKey.value] || null)
const strokeDefault = computed(() => (defaults.stroke_width ?? 0))
const scale = computed(() => preview.naturalWidth ? preview.displayWidth / preview.naturalWidth : 1)

function resolveAlign(overlay) {
  return (overlay.align || defaults.align || 'left').toLowerCase()
}

const textStyle = computed(() => {
  const overlay = activeOverlay.value
  if (!overlay) return {}
  const s = scale.value || 1
  const align = resolveAlign(overlay)
  const strokeWidth = overlay.stroke_width != null ? overlay.stroke_width : strokeDefault.value
  const style = {
    left: `${overlay.x * s}px`,
    top: `${overlay.y * s}px`,
    maxWidth: `${overlay.max_width * s}px`,
    fontSize: `${Math.max(1, overlay.font_size * s)}px`,
    color: overlay.color || '#FFFFFF',
    textAlign: align,
    cursor: dragging.value ? 'grabbing' : 'grab',
  }
  if (align === 'center') {
    style.transform = 'translateX(-50%)'
  } else if (align === 'right') {
    style.transform = 'translateX(-100%)'
  } else {
    style.transform = 'translateX(0)'
  }
  if (strokeWidth > 0) {
    style.WebkitTextStrokeWidth = `${strokeWidth * s}px`
    style.WebkitTextStrokeColor = overlay.stroke_color || defaults.stroke_color || '#000000'
  } else {
    style.WebkitTextStrokeWidth = '0px'
  }
  return style
})

const containerStyle = computed(() => ({
  width: `${preview.displayWidth}px`,
  height: `${preview.displayHeight}px`,
}))

watch(zoom, () => {
  updatePreviewSize()
})

function updatePreviewSize() {
  if (!preview.naturalWidth || !preview.naturalHeight) return
  const pct = Math.min(100, Math.max(15, zoom.value)) / 100
  preview.displayWidth = Math.round(preview.naturalWidth * pct)
  preview.displayHeight = Math.round(preview.naturalHeight * pct)
}

function applyDefaults(nextDefaults = {}) {
  for (const key of Object.keys(defaults)) delete defaults[key]
  Object.assign(defaults, nextDefaults)
}

function applyOverlays(nextOverlays = {}) {
  for (const key of Object.keys(overlays)) delete overlays[key]
  for (const [key, value] of Object.entries(nextOverlays)) {
    overlays[key] = { ...value }
  }
}

function applyOverlayFiles(next = {}) {
  for (const key of Object.keys(overlayFiles)) delete overlayFiles[key]
  Object.assign(overlayFiles, next)
}

async function loadConfig() {
  loading.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const res = await fetch('/admin/text-config')
    if (!res.ok) throw new Error('Gagal memuat konfigurasi')
    const body = await res.json()
    const data = body.data || body
    fontPath.value = data.font_path || ''
    applyDefaults(data.defaults || {})
    applyOverlays(data.overlays || {})
    applyOverlayFiles(data.overlay_files || {})
    const keys = overlayKeys.value
    if (!activeKey.value || !keys.includes(activeKey.value)) {
      activeKey.value = keys[0] || ''
    }
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

function overlayImageUrl(key) {
  const raw = overlayFiles[key]
  if (!raw) return ''
  const normalized = String(raw).replace(/\\/g, '/').replace(/^\.\//, '')
  if (normalized.startsWith('asset/')) {
    return `/static/${normalized.slice('asset/'.length)}`
  }
  return `/static/${normalized.replace(/^\/+/, '')}`
}

function onImageLoaded(event) {
  const img = event.target
  preview.naturalWidth = img.naturalWidth || 0
  preview.naturalHeight = img.naturalHeight || 0
  if (preview.naturalWidth) {
    const targetWidth = Math.min(420, preview.naturalWidth)
    zoom.value = Math.round((targetWidth / preview.naturalWidth) * 100)
  }
  updatePreviewSize()
}

function onPointerDown(event) {
  if (!textRef.value || !containerRef.value || !activeOverlay.value) return
  dragging.value = true
  const rect = textRef.value.getBoundingClientRect()
  dragOffset.x = event.clientX - rect.left
  dragOffset.y = event.clientY - rect.top
  window.addEventListener('pointermove', onPointerMove)
  window.addEventListener('pointerup', onPointerUp)
}

function onPointerMove(event) {
  if (!dragging.value || !containerRef.value || !textRef.value) return
  const overlay = activeOverlay.value
  if (!overlay) return
  const containerRect = containerRef.value.getBoundingClientRect()
  let localX = event.clientX - containerRect.left - dragOffset.x
  let localY = event.clientY - containerRect.top - dragOffset.y
  const elementWidth = textRef.value.offsetWidth || 0
  const elementHeight = textRef.value.offsetHeight || 0
  const maxX = containerRect.width - elementWidth
  const maxY = containerRect.height - elementHeight
  localX = Math.max(0, Math.min(maxX, localX))
  localY = Math.max(0, Math.min(maxY, localY))
  const s = scale.value || 1
  const align = resolveAlign(overlay)
  if (align === 'center') {
    overlay.x = Math.round((localX + elementWidth / 2) / s)
  } else if (align === 'right') {
    overlay.x = Math.round((localX + elementWidth) / s)
  } else {
    overlay.x = Math.round(localX / s)
  }
  overlay.y = Math.round(localY / s)
}

function onPointerUp() {
  dragging.value = false
  window.removeEventListener('pointermove', onPointerMove)
  window.removeEventListener('pointerup', onPointerUp)
}

onBeforeUnmount(() => {
  onPointerUp()
})

async function saveConfig() {
  if (!overlayKeys.value.length) return
  saving.value = true
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const payload = {
      font_path: fontPath.value,
      defaults: JSON.parse(JSON.stringify(defaults)),
      overlays: {},
    }
    for (const [key, value] of Object.entries(overlays)) {
      const normalized = { ...value }
      if (normalized.align === '') {
        delete normalized.align
      }
      if (normalized.fit_mode === '') {
        delete normalized.fit_mode
      }
      if (normalized.stroke_width === null || normalized.stroke_width === undefined || Number.isNaN(normalized.stroke_width)) {
        delete normalized.stroke_width
      }
      payload.overlays[key] = normalized
    }
    const res = await fetch('/admin/text-config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!res.ok) throw new Error('Gagal menyimpan konfigurasi')
    const body = await res.json()
    const data = body.data || body
    if (Object.prototype.hasOwnProperty.call(data, 'font_path')) {
      fontPath.value = data.font_path || ''
    }
    if (data.defaults) {
      applyDefaults(data.defaults)
    }
    if (data.overlays) {
      applyOverlays(data.overlays)
    }
    if (data.overlay_files) {
      applyOverlayFiles(data.overlay_files)
    }
    successMsg.value = 'Perubahan tersimpan.'
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : String(err)
  } finally {
    saving.value = false
  }
}

async function exportParticipants() {
  errorMsg.value = ''
  successMsg.value = ''
  try {
    const res = await fetch('/api/participants/export')
    if (!res.ok) {
      let message = 'Gagal mengekspor data peserta'
      try {
        const payload = await res.json()
        if (payload?.detail) {
          message = payload.detail
        }
      } catch {
        // ignore JSON parsing errors, fallback to default message
      }
      throw new Error(message)
    }
    const blob = await res.blob()
    const url = window.URL.createObjectURL(blob)
    const now = new Date()
    const pad = v => String(v).padStart(2, '0')
    const stamp = `${pad(now.getDate())}-${pad(now.getMonth() + 1)}-${now.getFullYear()}-${pad(now.getHours())}-${pad(now.getMinutes())}-${pad(now.getSeconds())}`
    const link = document.createElement('a')
    link.href = url
    link.download = `participants-${stamp}.xlsx`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    successMsg.value = 'Berhasil mengekspor data peserta.'
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : String(err)
  }
}

onMounted(() => {
  loadConfig()
})
</script>

<template>
  <div class="min-h-screen bg-neutral-900 text-white p-6">
    <header class="max-w-5xl mx-auto mb-6 flex items-center justify-between">
      <div>
        <h1 class="text-2xl font-bold">Editor Overlay Teks</h1>
        <p class="text-sm text-neutral-400">Seret teks di atas overlay untuk mengatur posisi dan ukuran.</p>
      </div>
      <div class="flex items-center gap-3">
        <button class="px-3 py-2 rounded-md bg-sky-500 text-black font-semibold hover:bg-sky-400 disabled:opacity-60" @click="exportParticipants" :disabled="loading">
          Export Peserta
        </button>
        <button class="px-3 py-2 rounded-md bg-neutral-700 hover:bg-neutral-600" @click="loadConfig" :disabled="loading || saving">
          Muat ulang
        </button>
        <button class="px-3 py-2 rounded-md bg-emerald-500 text-black font-semibold hover:bg-emerald-400 disabled:opacity-50" @click="saveConfig" :disabled="loading || saving">
          {{ saving ? 'Menyimpan...' : 'Simpan' }}
        </button>
      </div>
    </header>

    <main class="max-w-5xl mx-auto grid gap-6 lg:grid-cols-[minmax(0,1fr),320px]">
      <section class="bg-neutral-800/70 rounded-xl p-5">
        <div v-if="loading" class="h-96 grid place-items-center text-neutral-400">Memuat konfigurasi...</div>
        <div v-else>
          <div v-if="!overlayKeys.length" class="h-96 grid place-items-center text-neutral-400">
            Overlay tidak ditemukan di konfigurasi.
          </div>
          <div v-else class="space-y-4">
            <div class="flex flex-wrap items-center gap-4">
              <label class="text-sm uppercase tracking-wide text-neutral-400">Overlay</label>
              <div class="flex gap-2">
                <button v-for="key in overlayKeys" :key="key" class="px-3 py-1 rounded-md border border-neutral-600" :class="{ 'bg-white text-black font-semibold': key === activeKey }" @click="activeKey = key">
                  {{ key }}
                </button>
              </div>
              <div class="ml-auto flex items-center gap-2 text-sm text-neutral-400">
                <span>Zoom</span>
                <input type="range" min="15" max="100" v-model.number="zoom" />
                <span>{{ zoom }}%</span>
              </div>
            </div>

            <div v-if="activeOverlay" class="relative bg-black/70 border border-neutral-700 rounded-lg overflow-hidden" :style="containerStyle" ref="containerRef">
              <img v-if="overlayImageUrl(activeKey)" :src="overlayImageUrl(activeKey)" class="w-full h-full object-contain select-none pointer-events-none" @load="onImageLoaded" alt="Overlay" />
              <div v-else class="absolute inset-0 grid place-items-center text-neutral-500 text-sm">Tidak ada gambar overlay</div>
              <div v-if="activeOverlay" ref="textRef" class="absolute font-semibold leading-tight select-none" :style="textStyle" @pointerdown.prevent="onPointerDown">
                {{ sampleText }}
              </div>
            </div>

            <div class="grid gap-3 md:grid-cols-2">
              <label class="block text-sm">
                <span class="text-neutral-400">Teks contoh</span>
                <input v-model="sampleText" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
              </label>
              <label class="block text-sm">
                <span class="text-neutral-400">Font path</span>
                <input v-model="fontPath" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
              </label>
            </div>
          </div>
        </div>
      </section>

      <aside class="bg-neutral-800/70 rounded-xl p-5 space-y-4">
        <template v-if="!loading && activeOverlay">
          <h2 class="text-lg font-semibold">Detail Overlay {{ activeKey }}</h2>
          <div class="grid gap-3">
            <label class="block text-sm">
              <span class="text-neutral-400">Posisi X</span>
              <input type="number" v-model.number="activeOverlay.x" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Posisi Y</span>
              <input type="number" v-model.number="activeOverlay.y" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Font size</span>
              <input type="number" min="1" v-model.number="activeOverlay.font_size" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Max width</span>
              <input type="number" min="10" v-model.number="activeOverlay.max_width" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Align</span>
              <select v-model="activeOverlay.align" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                <option value="">(default)</option>
                <option value="left">left</option>
                <option value="center">center</option>
                <option value="right">right</option>
              </select>
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Fit mode</span>
              <select v-model="activeOverlay.fit_mode" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                <option value="">(default)</option>
                <option value="shrink">shrink</option>
                <option value="none">none</option>
              </select>
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Warna</span>
              <input v-model="activeOverlay.color" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Stroke color</span>
              <input v-model="activeOverlay.stroke_color" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Stroke width (override)</span>
              <input type="number" min="0" v-model.number="activeOverlay.stroke_width" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
          </div>

          <div class="pt-4 border-t border-neutral-700/60 space-y-3">
            <h3 class="text-sm font-semibold uppercase tracking-wide text-neutral-500">Defaults</h3>
            <label class="block text-sm">
              <span class="text-neutral-400">Default stroke width</span>
              <input type="number" min="0" v-model.number="defaults.stroke_width" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Default stroke color</span>
              <input v-model="defaults.stroke_color" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Default align</span>
              <select v-model="defaults.align" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                <option value="left">left</option>
                <option value="center">center</option>
                <option value="right">right</option>
              </select>
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Default fit mode</span>
              <select v-model="defaults.fit_mode" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500">
                <option value="shrink">shrink</option>
                <option value="none">none</option>
              </select>
            </label>
            <label class="block text-sm">
              <span class="text-neutral-400">Min font size</span>
              <input type="number" min="1" v-model.number="defaults.min_font_size" class="mt-1 w-full px-3 py-2 rounded-md bg-neutral-900 border border-neutral-700 focus:outline-none focus:ring-2 focus:ring-emerald-500" />
            </label>
          </div>
        </template>

        <div v-if="errorMsg" class="text-sm text-red-400 bg-red-900/40 border border-red-600/50 px-3 py-2 rounded-md">
          {{ errorMsg }}
        </div>
        <div v-if="successMsg" class="text-sm text-emerald-300 bg-emerald-900/30 border border-emerald-500/40 px-3 py-2 rounded-md">
          {{ successMsg }}
        </div>
      </aside>
    </main>
  </div>
</template>
