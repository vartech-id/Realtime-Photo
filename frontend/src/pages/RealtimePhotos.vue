<template>
    <div class="min-h-screen bg-cover bg-center bg-no-repeat relative overflow-hidden" style="background-image: url('/images/bg-home.png')">
        <!-- Background overlay -->
        <div class="absolute inset-0 bg-black/30"></div>
        
        <!-- Photos container -->
        <div class="relative z-10 min-h-screen p-8">
            <div class="relative w-full h-full min-h-screen">
                <!-- Photo stack -->
                <div v-for="(photo, index) in photos" :key="photo.id" 
                    class="absolute photo-item cursor-move select-none"
                    :class="[
                        getPhotoClass(index),
                        { 'dragging': dragging.index === index }
                    ]"
                    :style="getPhotoStyle(index)"
                    @mousedown="startDrag($event, index)"
                    @touchstart="startDrag($event, index)">
                
                    <!-- Photo without frame -->
                    <img :src="photo.url" 
                            :alt="`Photo ${photo.name}`"
                            :class="[
                                getPhotoImageClass(),
                                'transform transition-all duration-300',
                                { 
                                    'z-50 scale-110': dragging.index === index,
                                    'hover:scale-110 hover:z-40': dragging.index !== index 
                                }
                            ]"
                            @load="onPhotoLoad"
                            @error="onPhotoError"
                            draggable="false">
                </div>
                
                <!-- Loading indicator -->
                <div v-if="loading" class="absolute inset-0 flex items-center justify-center">
                    <div class="/* bg-white/90 backdrop-blur-sm */ rounded-2xl p-8 text-center">
                        <div class="w-16 h-16 rounded-full border-4 border-blue-200 border-t-blue-600 animate-spin mx-auto mb-4"></div>
                        <p class="text-xl font-medium text-white">Loading photos...</p>
                    </div>
                </div>
                
                <!-- Debug info -->
                <!-- <div class="absolute top-4 left-4 bg-black/50 text-white p-2 rounded text-sm z-50">
                Photos: {{ photos.length }} | Size: {{ getPhotoSizeConfig().width }} | Loading: {{ loading }}
                </div> -->
                
                <!-- No photos message -->
                <div v-if="!loading && photos.length === 0" class="absolute inset-0 flex items-center justify-center">
                    <div class="/* bg-white/90 backdrop-blur-sm */ rounded-2xl p-8 text-center">
                        <p class="text-2xl font-medium text-white">No photos yet</p>
                        <p class="text-lg text-white mt-2">Photos will appear here as they are taken</p>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const photos = ref([])
const loading = ref(true)
let pollInterval = null

let lastPhotoCount = 0

const backendOrigin = (() => {
    const configured = import.meta.env.VITE_BACKEND_BASE_URL?.trim()
    if (configured) {
        try {
            return new URL(configured).origin
        } catch (err) {
            console.warn('VITE_BACKEND_BASE_URL invalid, fallback to inferred origin', err)
        }
    }
    const port = import.meta.env.VITE_BACKEND_PORT || '8000'
    const { protocol, hostname } = window.location
    return `${protocol}//${hostname}:${port}`
})()

// Drag and drop state
const dragging = ref({
    index: -1,
    offsetX: 0,
    offsetY: 0,
    isDragging: false
})

const photoPositions = ref({})

// New photo animation tracking
const newPhotoIds = ref(new Set())
const animatingPhotoIds = ref(new Set())

function resolveBackendUrl(rawUrl) {
    if (!rawUrl) return null
    try {
        const parsed = new URL(rawUrl, backendOrigin)
        if (import.meta.env.DEV) {
            return `${parsed.pathname}${parsed.search}${parsed.hash}`
        }
        return parsed.href
    } catch (err) {
        console.warn('Gagal menormalkan URL foto, memakai nilai asli', err)
        return rawUrl
    }
}

// Fetch photos from backend
async function fetchPhotos() {
    try {
        console.log('Fetching photos from backend...')
        const response = await fetch('/photos')
        console.log('Response status:', response.status)
        
        if (response.ok) {
            const data = await response.json()
            console.log('API Response:', data)
            
            if (data.ok && data.photos) {
                const newPhotos = data.photos.map(photo => ({
                    ...photo,
                    url: resolveBackendUrl(photo.url)
                }))
                
                // Debug: Check photo structure
                if (newPhotos.length > 0) {
                    console.log('Sample photo data:', newPhotos[0])
                }
                
                // Detect truly new photos by comparing IDs
                const currentPhotoIds = new Set(photos.value.map(p => p.id))
                const newPhotosList = newPhotos.filter(photo => !currentPhotoIds.has(photo.id))
                
                // Mark new photos for animation
                if (newPhotosList.length > 0) {
                    console.log(`New photos detected! ${newPhotosList.length} new photos`)
                    newPhotosList.forEach(photo => {
                        newPhotoIds.value.add(photo.id)
                        animatingPhotoIds.value.add(photo.id)
                        
                        // Remove from animation set after animation completes (slow motion)
                        setTimeout(() => {
                            animatingPhotoIds.value.delete(photo.id)
                        }, 2000) // Slower animation - 2 seconds
                        
                        // Remove from new photos set after a bit longer
                        setTimeout(() => {
                            newPhotoIds.value.delete(photo.id)
                        }, 2500)
                    })
                }
                
                // Check if we have new photos
                if (newPhotos.length > lastPhotoCount) {
                    lastPhotoCount = newPhotos.length
                }
                
                // CRITICAL: Sort photos by timestamp - foto terbaru (newest) di index 0
                const sortedPhotos = newPhotos.sort((a, b) => {
                    // Parse timestamp dengan berbagai format
                    const getTimestamp = (photo) => {
                        if (!photo.timestamp) return 0
                        
                        // Try parsing as ISO string first
                        let time = new Date(photo.timestamp).getTime()
                        
                        // If invalid, try parsing as number (unix timestamp)
                        if (isNaN(time)) {
                            time = parseInt(photo.timestamp) || 0
                        }
                        
                        return time
                    }
                    
                    const timeA = getTimestamp(a)
                    const timeB = getTimestamp(b)
                    
                    // Sort DESCENDING (newest first) - foto terbaru di index 0
                    return timeB - timeA
                })
                
                photos.value = sortedPhotos
                console.log('Photos updated:', photos.value.length)
                
                // Debug: Log first few photos with timestamps untuk verify sorting
                if (sortedPhotos.length > 0) {
                    console.log('Sorted photos (newest first):')
                    sortedPhotos.slice(0, 3).forEach((photo, i) => {
                        console.log(`  ${i}: ${photo.name} - ${photo.timestamp}`)
                    })
                }
            } else {
                console.error('API error:', data.error || 'No photos data')
                if (loading.value) photos.value = []
            }
        } else {
            console.error('HTTP error:', response.status, response.statusText)
            if (loading.value) photos.value = []
        }
    } catch (error) {
        console.error('Error fetching photos:', error)
        if (loading.value) photos.value = []
    } finally {
        loading.value = false
    }
}

// Get photo positioning and animation classes
function getPhotoClass(index) {
    const photo = photos.value[index]
    const classes = ['hover:z-30']
    
    // Check if this is a new photo that needs entry animation
    if (photo && animatingPhotoIds.value.has(photo.id)) {
        classes.push('animate-slide-in-left')
        return classes.join(' ')
    }
    
    if (photos.value.length === 1) {
        // No drift animation for single photo
        return classes.join(' ')
    }
    
    // Add horizontal movement animations for multiple photos - more dramatic left-right movement
    if (index % 3 === 0) classes.push('animate-drift-left-right')
    if (index % 3 === 1) classes.push('animate-drift-right-left') 
    if (index % 3 === 2) classes.push('animate-drift-wide-horizontal')
    
    return classes.join(' ')
}

// Get photo positioning styles with dynamic sizing
function getPhotoStyle(index) {
    const photo = photos.value[index]
    const photoId = photo?.id
    
    // If photo has been dragged, use the dragged position
    if (photoPositions.value[photoId]) {
        const config = getPhotoSizeConfig()
        return {
            left: `${photoPositions.value[photoId].x}px`,
            top: `${photoPositions.value[photoId].y}px`,
            zIndex: 1000 - index, // Dragged photos tetap maintain urutan berdasarkan recency
            transform: `scale(${config.scale})`
        }
    }
    
    // New photos (being animated) should be positioned randomly but ALWAYS ON TOP
    if (photo && animatingPhotoIds.value.has(photo.id)) {
        const config = getPhotoSizeConfig()
        // Random position for new photo but ensure it's visible
        const newSeed = photo.id ? photo.id.charCodeAt(0) * 17 : index * 23
        const newX = 15 + ((newSeed * 19) % 70) // 15% to 85% width
        const newY = 40 + ((newSeed * 13) % 55) // 40% to 95% height
        
        return {
            left: `calc(${newX}% - 320px)`,
            top: `calc(${newY}% - 360px)`,
            zIndex: 1500 - index, // Animating photos: sangat tinggi tapi tetap maintain order
            transform: `scale(${config.scale})`
        }
    }
  
    // Otherwise use positioning based on photo count and requirements
    const config = getPhotoSizeConfig()
    const count = photos.value.length
    
    // Calculate dynamic offset for 40rem x 45rem photos
    const offsetX = 320  // Center offset for 40rem width (640px / 2)  
    const offsetY = 360  // Center offset for 45rem height (720px / 2)
  
    if (index === 0 && count === 1) {
        // Single photo centered
        return {
            left: `calc(50% - ${offsetX}px)`,
            top: `calc(55% - ${offsetY}px)`,
            zIndex: 1000 - index, // Single photo juga gunakan sistem yang sama
            transform: `scale(${config.scale})`
        }
    }
    
    // Clockwise distribution system: kiri-kanan atas, tengah, bawah kiri-kanan
    const seed = index * 47 + count * 11 + (photo.id?.charCodeAt?.(0) || 0)
    
    // Safe area untuk 1080x1920 - area dalam kotak hitam
    const minY = 40 // Start dari 35% untuk avoid "United Against Dengue"
    const maxY = 80 // Max 85% untuk avoid tenggelam ke bawah
    
    // Safe horizontal bounds untuk avoid terpotong kiri/kanan
    const minX = 20 // Start dari 15% untuk avoid foto terpotong kiri
    const maxX = 90 // Max 85% untuk avoid foto terpotong kanan
    
    // Even distribution dalam safe area (kotak hitam) 1080x1920
    const gridCols = Math.max(3, Math.min(4, Math.ceil(Math.sqrt(count))))
    const gridRows = Math.max(3, Math.ceil(count / gridCols))
    
    // Calculate grid position
    const col = index % gridCols
    const row = Math.floor(index / gridCols) % gridRows
    
    // Distribute evenly dalam safe area
    const xRange = maxX - minX // 70% width range (15% to 85%)
    const yRange = maxY - minY // 55% height range (30% to 85%)
    
    // Base grid position
    let x = minX + (col * xRange / Math.max(gridCols - 1, 1))
    let y = minY + (row * yRange / Math.max(gridRows - 1, 1))
    
    // Add small randomness untuk natural look (tapi tetap dalam bounds)
    const variation = Math.min(5, 8 - Math.floor(count / 15)) // Smaller variation
    x = x + ((seed * 7) % variation) - (variation / 2)
    y = y + ((seed * 11) % variation) - (variation / 2)
    
    // Ensure strict bounds dalam safe area
    x = Math.max(minX, Math.min(maxX, x))
    y = Math.max(minY, Math.min(maxY, y))    // Natural rotation like photos scattered
    const rotation = ((seed * 7) % 40) - 20 // -20° to +20°
    
    // ROBUST z-index system untuk banyak foto
    // Base z-index = 1000, semakin rendah index = semakin tinggi z-index
    const baseZIndex = 1000
    let zIndex = baseZIndex - index
    
    // Buffer untuk foto baru: foto terbaru dapat bonus +50 z-index
    if (photo && newPhotoIds.value.has(photo.id)) {
        zIndex += 50 // foto baru lebih prioritas tampil di atas
    }
    
    // Pastikan z-index minimal 10 untuk foto paling lama
    zIndex = Math.max(zIndex, 10)
    
    const style = {
        left: `calc(${x}% - ${offsetX}px)`,
        top: `calc(${y}% - ${offsetY}px)`,
        zIndex: zIndex,
        transform: `rotate(${rotation}deg) scale(${config.scale})`
    }
    
    return style
}

// Dynamic sizing based on photo count - consistent size for all
function getPhotoSizeConfig() {
    // All photos use the same consistent scale regardless of count
    return {
        width: 'w-64',        // Consistent width
        height: 'h-80',       // Consistent height
        padding: 'p-4',       // Consistent padding
        scale: 1.0,           // No scaling - always same size
        nameSize: 'text-lg',  // Consistent text size
        timeSize: 'text-sm'   // Consistent time text
    }
}

function getPhotoImageClass() {
    const count = photos.value.length
    
    if (count === 1) {
        // Single photo - smaller size, not mega huge
        return 'w-[40rem] h-[45rem] object-contain'  // Smaller for single photo
    } else {
        // All other photos use consistent size regardless of count
        return 'w-[40rem] h-[45rem] object-contain'  // Same consistent size for all
    }
}

function onPhotoError(event) {
    console.error('Failed to load photo:', event.target.src)
    console.error('Image error event:', event)
    // Could add placeholder image here
}

function onPhotoLoad(event) {
    console.log('Photo loaded successfully:', event.target.src)
}

function formatTime(timestamp) {
    if (!timestamp) return ''
    const date = new Date(timestamp)
    return date.toLocaleString('id-ID', { 
        day: '2-digit',
        month: '2-digit', 
        year: 'numeric',
        hour: '2-digit', 
        minute: '2-digit',
        second: '2-digit'
    })
}

// Drag and drop functionality
function startDrag(event, index) {
    const rect = event.currentTarget.getBoundingClientRect()
    const clientX = event.clientX || (event.touches && event.touches[0].clientX)
    const clientY = event.clientY || (event.touches && event.touches[0].clientY)
    
    dragging.value = {
        index: index,
        offsetX: clientX - rect.left,
        offsetY: clientY - rect.top,
        isDragging: true
    }
    
    // Bring to front when dragging - temporary highest z-index
    event.currentTarget.style.zIndex = '2000'
    
    // Add event listeners with passive: false for better performance
    document.addEventListener('mousemove', onDrag, { passive: false })
    document.addEventListener('mouseup', endDrag, { passive: false })
    document.addEventListener('touchmove', onDrag, { passive: false })
    document.addEventListener('touchend', endDrag, { passive: false })
    
    event.preventDefault()
    event.stopPropagation()
}

function onDrag(event) {
    if (!dragging.value.isDragging) return
    
    const clientX = event.clientX || (event.touches && event.touches[0].clientX)
    const clientY = event.clientY || (event.touches && event.touches[0].clientY)
    
    const photoId = photos.value[dragging.value.index]?.id
    if (photoId) {
        // Use requestAnimationFrame for smoother updates
        requestAnimationFrame(() => {
            photoPositions.value[photoId] = {
                x: clientX - dragging.value.offsetX,
                y: clientY - dragging.value.offsetY
            }
        })
    }
    
    event.preventDefault()
    event.stopPropagation()
}

function endDrag() {
    if (dragging.value.isDragging) {
        dragging.value.isDragging = false
        dragging.value.index = -1
    }
  
    // Remove event listeners with same options
    document.removeEventListener('mousemove', onDrag, { passive: false })
    document.removeEventListener('mouseup', endDrag, { passive: false })
    document.removeEventListener('touchmove', onDrag, { passive: false })
    document.removeEventListener('touchend', endDrag, { passive: false })
}

// Start polling for new photos - very frequent for realtime feel
function startPolling() {
    fetchPhotos()
    // Poll every 500ms for true realtime experience
    pollInterval = setInterval(fetchPhotos, 500) 
}

onMounted(() => {
    startPolling()
})

onUnmounted(() => {
    if (pollInterval) {
        clearInterval(pollInterval)
    }
})
</script>

<style scoped>
.photo-item {
    transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.photo-item.dragging {
    transition: none !important;
    pointer-events: none;
}

.photo-item:not(.dragging) {
    transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes float {
    0%, 100% {
        transform: translateY(0px);
    }
    50% {
        transform: translateY(-10px);
    }
}

@keyframes bounce-slow {
    0%, 100% {
        transform: translateY(0px);
    }
    50% {
        transform: translateY(-15px);
    }
}

/* Constrained horizontal movement animations for 1080x1920 digital signage */
@keyframes drift-left-right {
    0%, 100% {
        transform: translateX(0px);
    }
    25% {
        transform: translateX(-15px); /* Reduced from -30px */
    }
    75% {
        transform: translateX(15px);  /* Reduced from 30px */
    }
}

@keyframes drift-right-left {
    0%, 100% {
        transform: translateX(0px);
    }
    25% {
        transform: translateX(12px);  /* Reduced from 25px */
    }
    75% {
        transform: translateX(-12px); /* Reduced from -25px */
    }
}

@keyframes drift-wide-horizontal {
    0%, 100% {
        transform: translateX(0px);
    }
    33% {
        transform: translateX(-20px); /* Reduced from -40px */
    }
    66% {
        transform: translateX(20px);  /* Reduced from 40px */
    }
}

/* Slow motion entry animation for new photos - positioned in center */
@keyframes slide-in-slow {
    0% {
        transform: translateX(-50vw) scale(0.5);
        opacity: 0;
    }
    30% {
        transform: translateX(-10px) scale(0.8);
        opacity: 0.7;
    }
    70% {
        transform: translateX(5px) scale(1.1);
        opacity: 0.9;
    }
    100% {
        transform: translateX(0) scale(1);
        opacity: 1;
    }
}

.animate-drift-left-right {
    animation: drift-left-right 4s ease-in-out infinite;
}

.animate-drift-right-left {
    animation: drift-right-left 5s ease-in-out infinite;
}

.animate-drift-wide-horizontal {
    animation: drift-wide-horizontal 6s ease-in-out infinite;
}

.animate-slide-in-left {
    animation: slide-in-slow 2s cubic-bezier(0.23, 1, 0.32, 1) forwards;
}
</style>
