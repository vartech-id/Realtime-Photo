<template>
    <div class="h-screen bg-cover bg-center bg-no-repeat relative overflow-hidden" style="background-image: url('/images/tv-display.png')">
        <!-- Background overlay -->
        <!-- <div class="absolute inset-0 bg-black/0"></div> -->
        
        <!-- Photos container with 3 grid rows -->
        <div class="relative z-10 h-screen">
            <!-- Grid container - Start from 25% height to avoid header -->
            <div class="absolute w-full overflow-hidden" style="top: 19%; height: 80%;">
                
                <!-- Row 1: Left to Right -->
                <div class="relative h-3/3 overflow-hidden">
                    <div class="flex items-center h-full" 
                         :class="{ 'animate-scroll-left-to-right': photos.length > 9, 'justify-center': photos.length <= 9 }">
                        <div v-for="photo in getRowPhotos(1)" :key="`row1-${photo.id}`" 
                             class="flex-shrink-0 mx-3 photo-item"
                             :class="{ 'new-photo-center': isNewPhotoInCenter(photo.id) }">
                            <img :src="photo.url" 
                                 :alt="`Photo ${photo.name}`"
                                 class="w-72 h-86 object-cover rounded-lg shadow-lg transform hover:scale-105 transition-all duration-300"
                                 :class="{ 'ring-4 ring-yellow-400 ring-opacity-75': isNewPhotoInCenter(photo.id) }"
                                 @load="onPhotoLoad"
                                 @error="onPhotoError"
                                 draggable="false">
                        </div>
                    </div>
                </div>

                <!-- Row 2: Right to Left -->
                <div class="relative h-3/3 overflow-hidden mt-2">
                    <div class="flex items-center h-full" 
                         :class="{ 'animate-scroll-right-to-left': photos.length > 9, 'justify-center': photos.length <= 9 }">
                        <div v-for="photo in getRowPhotos(2)" :key="`row2-${photo.id}`" 
                             class="flex-shrink-0 mx-3 photo-item"
                             :class="{ 'new-photo-center': isNewPhotoInCenter(photo.id) }">
                            <img :src="photo.url" 
                                 :alt="`Photo ${photo.name}`"
                                 class="w-72 h-86 object-cover rounded-lg shadow-lg transform hover:scale-105 transition-all duration-300"
                                 :class="{ 'ring-4 ring-yellow-400 ring-opacity-75': isNewPhotoInCenter(photo.id) }"
                                 @load="onPhotoLoad"
                                 @error="onPhotoError"
                                 draggable="false">
                        </div>
                    </div>
                </div>

                <!-- Row 3: Left to Right (Slow) -->
                <div class="relative h-3/3 overflow-hidden mt-2">
                    <div class="flex items-center h-full" 
                         :class="{ 'animate-scroll-left-to-right-slow': photos.length > 9, 'justify-center': photos.length <= 9 }">
                        <div v-for="photo in getRowPhotos(3)" :key="`row3-${photo.id}`" 
                             class="flex-shrink-0 mx-3 photo-item"
                             :class="{ 'new-photo-center': isNewPhotoInCenter(photo.id) }">
                            <img :src="photo.url" 
                                 :alt="`Photo ${photo.name}`"
                                 class="w-72 h-86 object-cover rounded-lg shadow-lg transform hover:scale-105 transition-all duration-300"
                                 :class="{ 'ring-4 ring-yellow-400 ring-opacity-75': isNewPhotoInCenter(photo.id) }"
                                 @load="onPhotoLoad"
                                 @error="onPhotoError"
                                 draggable="false">
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- New photo preview in center (when new photo arrives) -->
            <div v-for="photo in newPhotosCenter" :key="`center-${photo.id}`"
                 class="absolute left-1/2 top-1/2 transform -translate-x-1/2 -translate-y-1/2 z-50 new-photo-preview">
                
                <!-- Raining Stars Background -->
                <div class="absolute inset-0 overflow-hidden pointer-events-none z-0" style="width: 100vw; height: 100vh; left: -35vw; top: -36vh;">
                    <!-- Multiple stars with different delays and positions -->
                    <div v-for="i in 20" :key="`star-${i}`" 
                         class="absolute text-yellow-300 text-4xl animate-star-fall opacity-80"
                         :style="getStarStyle(i)">⭐</div>
                    <div v-for="i in 15" :key="`sparkle-${i}`" 
                         class="absolute text-white text-2xl animate-sparkle-fall opacity-60"
                         :style="getSparkleStyle(i)">✨</div>
                </div>
                
                <div class="relative z-10">
                    <img :src="photo.url" 
                         :alt="`New Photo ${photo.name}`"
                         class="w-80 h-120 object-cover rounded-2xl shadow-2xl animate-pulse-scale border-4 border-white/50"
                         draggable="false">
                    <div class="absolute bottom-4 left-0 right-0 text-center">
                    </div>
                </div>
            </div>
            
            <!-- Loading indicator -->
            <div v-if="loading" class="absolute inset-0 flex items-center justify-center">
                <div class="rounded-2xl p-8 text-center">
                    <div class="w-16 h-16 rounded-full border-4 border-blue-200 border-t-blue-600 animate-spin mx-auto mb-4"></div>
                    <p class="text-xl font-medium text-white">Loading photos...</p>
                </div>
            </div>
            
            <!-- No photos message -->
            <div v-if="!loading && photos.length === 0" class="absolute inset-0 flex items-center justify-center">
                <div class="rounded-2xl p-8 text-center">
                    <p class="text-2xl font-medium text-white">No photos yet</p>
                    <p class="text-lg text-white mt-2">Photos will appear here as they are taken</p>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'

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

// New photo tracking for center preview and grid distribution
const newPhotoIds = ref(new Set())
const newPhotosCenter = ref([])
const centerPhotoTimeout = ref(null)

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
                
                // Detect truly new photos by comparing IDs
                const currentPhotoIds = new Set(photos.value.map(p => p.id))
                const centerPhotoIds = new Set(newPhotosCenter.value.map(p => p.id))
                const allKnownIds = new Set([...currentPhotoIds, ...centerPhotoIds])
                const newPhotosList = newPhotos.filter(photo => !allKnownIds.has(photo.id))
                
                // Handle new photos - show in center first, then move to grid
                if (newPhotosList.length > 0) {
                    console.log(`New photos detected! ${newPhotosList.length} new photos`)
                    console.log(`Known photo IDs in grid:`, Array.from(currentPhotoIds))
                    console.log(`Known photo IDs in center:`, Array.from(centerPhotoIds))
                    console.log(`New photo IDs:`, newPhotosList.map(p => p.id))
                    
                    // Show new photos in center for 30 seconds (don't add to grid yet)
                    newPhotosCenter.value = [...newPhotosList]
                    
                    // Clear previous timeout if exists
                    if (centerPhotoTimeout.value) {
                        clearTimeout(centerPhotoTimeout.value)
                    }
                    
                    // After 30 seconds, move to endless scroll grid
                    centerPhotoTimeout.value = setTimeout(() => {
                        newPhotosCenter.value = []
                        
                        // NOW add the new photos to the main grid
                        const updatedPhotos = [...newPhotosList, ...photos.value]
                        const sortedUpdated = updatedPhotos.sort((a, b) => {
                            const getTimestamp = (photo) => {
                                if (!photo.timestamp) return 0
                                
                                let time = new Date(photo.timestamp).getTime()
                                if (isNaN(time)) {
                                    time = parseInt(photo.timestamp) || 0
                                }
                                
                                return time
                            }
                            
                            const timeA = getTimestamp(a)
                            const timeB = getTimestamp(b)
                            
                            return timeB - timeA
                        })
                        
                        photos.value = sortedUpdated
                        
                        // Mark as new photos for highlighting in grid
                        newPhotosList.forEach(photo => {
                            newPhotoIds.value.add(photo.id)
                        })
                        
                        // Remove highlight after 2 seconds
                        setTimeout(() => {
                            newPhotosList.forEach(photo => {
                                newPhotoIds.value.delete(photo.id)
                            })
                        }, 2000)
                    }, 30000)
                    
                    // Don't add new photos to main grid immediately - wait for center preview to finish
                    return
                }
                
                // If there are photos in center preview, don't update main grid until timeout completes
                if (newPhotosCenter.value.length > 0) {
                    console.log('Skipping grid update - photos still in center preview')
                    return
                }
                
                // Sort photos by timestamp - newest first (only for existing photos)
                const sortedPhotos = newPhotos.sort((a, b) => {
                    const getTimestamp = (photo) => {
                        if (!photo.timestamp) return 0
                        
                        let time = new Date(photo.timestamp).getTime()
                        if (isNaN(time)) {
                            time = parseInt(photo.timestamp) || 0
                        }
                        
                        return time
                    }
                    
                    const timeA = getTimestamp(a)
                    const timeB = getTimestamp(b)
                    
                    return timeB - timeA
                })
                
                photos.value = sortedPhotos
                console.log('Photos updated:', photos.value.length)
                
                if (sortedPhotos.length > 0) {
                    console.log('Sorted photos (newest first):')
                    sortedPhotos.slice(0, 3).forEach((photo, i) => {
                        console.log(`  ${i}: ${photo.name} - ${photo.timestamp}`)
                    })
                }
            } else {
                console.error('API error:', data.error || 'No photos data')
            }
        } else {
            console.error('HTTP error:', response.status, response.statusText)
        }
    } catch (error) {
        console.error('Error fetching photos:', error)
    } finally {
        loading.value = false
    }
}

// Grid photo distribution - static for ≤9 photos, endless scroll for >9 photos
// Row 1: 0,1,2,9,10,11,18,19,20... (groups of 3 starting from 0+9n)
// Row 2: 3,4,5,12,13,14,21,22,23... (groups of 3 starting from 3+9n)  
// Row 3: 6,7,8,15,16,17,24,25,26... (groups of 3 starting from 6+9n)
function getRowPhotos(rowNumber) {
    if (photos.value.length === 0) return []
    
    // Filter photos for this row based on new pattern
    const rowPhotos = photos.value.filter((_, index) => {
        // Calculate which group of 9 this index belongs to
        const groupOf9 = Math.floor(index / 9)
        // Position within the group of 9 (0-8)
        const positionInGroup = index % 9
        
        // Row 1: positions 0,1,2 in each group of 9
        // Row 2: positions 3,4,5 in each group of 9
        // Row 3: positions 6,7,8 in each group of 9
        const rowStartPos = (rowNumber - 1) * 3
        const rowEndPos = rowStartPos + 2
        
        return positionInGroup >= rowStartPos && positionInGroup <= rowEndPos
    })
    
    // If we have 9 or fewer photos total, return static grid (no endless scroll)
    if (photos.value.length <= 9) {
        return rowPhotos
    }
    
    // For >9 photos: Create multiple copies for endless scroll effect
    const multipliedPhotos = []
    const copyCount = Math.max(5, Math.ceil(50 / Math.max(rowPhotos.length, 1)))
    
    for (let i = 0; i < copyCount; i++) {
        multipliedPhotos.push(...rowPhotos.map(photo => ({
            ...photo,
            id: `${photo.id}-copy-${i}` // Unique ID for each copy
        })))
    }
    
    return multipliedPhotos
}

// Check if photo is currently being shown in center
function isNewPhotoInCenter(photoId) {
    const originalId = photoId.split('-copy-')[0] // Get original ID without copy suffix
    return newPhotoIds.value.has(originalId)
}

// Generate random star positions and animation delays
function getStarStyle(index) {
    const left = Math.random() * 100 // Random horizontal position (0-100%)
    const animationDelay = Math.random() * 2 // Random delay (0-2s)
    const animationDuration = 3 + Math.random() * 2 // Random duration (3-5s)
    
    return {
        left: `${left}%`,
        animationDelay: `${animationDelay}s`,
        animationDuration: `${animationDuration}s`
    }
}

// Generate random sparkle positions and animation delays  
function getSparkleStyle(index) {
    const left = Math.random() * 100 // Random horizontal position (0-100%)
    const animationDelay = Math.random() * 3 // Random delay (0-3s) 
    const animationDuration = 4 + Math.random() * 2 // Random duration (4-6s)
    
    return {
        left: `${left}%`,
        animationDelay: `${animationDelay}s`,
        animationDuration: `${animationDuration}s`
    }
}



function onPhotoError(event) {
    console.error('Failed to load photo:', event.target.src)
    console.error('Image error event:', event)
}

function onPhotoLoad(event) {
    console.log('Photo loaded successfully:', event.target.src)
}



// Start polling for new photos from backend
function startPolling() {
    // Fetch photos immediately on start
    fetchPhotos()
    
    // Poll backend every 2 seconds for new photos
    pollInterval = setInterval(fetchPhotos, 2000)
}

onMounted(() => {
    startPolling()
})

onUnmounted(() => {
    if (pollInterval) {
        clearInterval(pollInterval)
    }
    if (centerPhotoTimeout.value) {
        clearTimeout(centerPhotoTimeout.value)
    }
})
</script>

<style scoped>
.photo-item {
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

/* New photo in center preview - stays put until timeout */
.new-photo-center {
    animation-play-state: paused !important;
    opacity: 0.7;
    filter: brightness(0.8);
}

.new-photo-preview {
    z-index: 1000;
    animation: new-photo-entrance 0.5s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards;
}

@keyframes new-photo-entrance {
    0% {
        transform: translate(-50%, -50%) scale(0) rotate(10deg);
        opacity: 0;
    }
    100% {
        transform: translate(-50%, -50%) scale(1) rotate(0deg);
        opacity: 1;
    }
}

/* Endless scroll animations - optimized for 1080x1920 */
@keyframes scroll-left-to-right {
    0% {
        transform: translateX(-100%);
    }
    100% {
        transform: translateX(100vw);
    }
}

@keyframes scroll-right-to-left {
    0% {
        transform: translateX(100vw);
    }
    100% {
        transform: translateX(-100%);
    }
}

@keyframes scroll-left-to-right-slow {
    0% {
        transform: translateX(-100%);
    }
    100% {
        transform: translateX(100vw);
    }
}

/* New photo pulse animation */
@keyframes pulse-scale {
    0%, 100% {
        transform: scale(1);
        box-shadow: 0 0 20px rgba(255, 255, 255, 0.3);
    }
    50% {
        transform: scale(1.05);
        box-shadow: 0 0 30px rgba(255, 255, 255, 0.5);
    }
}

/* Raining stars animation */
@keyframes star-fall {
    0% {
        transform: translateY(-20px) rotate(0deg);
        opacity: 0;
    }
    10% {
        opacity: 1;
    }
    90% {
        opacity: 1;
    }
    100% {
        transform: translateY(100vh) rotate(360deg);
        opacity: 0;
    }
}

@keyframes sparkle-fall {
    0% {
        transform: translateY(-20px) rotate(0deg) scale(0);
        opacity: 0;
    }
    15% {
        opacity: 1;
        transform: translateY(0px) rotate(180deg) scale(1);
    }
    85% {
        opacity: 1;
    }
    100% {
        transform: translateY(100vh) rotate(720deg) scale(0);
        opacity: 0;
    }
}

/* Individual photo scroll animations */
@keyframes individual-scroll-left-to-right {
    0% {
        transform: translate(-100vw, -50%);
    }
    100% {
        transform: translate(100vw, -50%);
    }
}

@keyframes individual-scroll-right-to-left {
    0% {
        transform: translate(100vw, -50%);
    }
    100% {
        transform: translate(-100vw, -50%);
    }
}

/* Apply animations to row containers */
.animate-scroll-left-to-right {
    animation: scroll-left-to-right 200s linear infinite;
    width: max-content;
}

.animate-scroll-right-to-left {
    animation: scroll-right-to-left 205s linear infinite;
    width: max-content;
}

.animate-scroll-left-to-right-slow {
    animation: scroll-left-to-right-slow 210s linear infinite;
    width: max-content;
}

.animate-pulse-scale {
    animation: pulse-scale 1.5s ease-in-out infinite;
}

.animate-star-fall {
    animation: star-fall linear infinite;
}

.animate-sparkle-fall {
    animation: sparkle-fall linear infinite;
}

/* Responsive sizing for different screen sizes */
@media (max-width: 1024px) {
    .photo-item img {
        width: 5rem !important;
        height: 7rem !important;
    }
    
    .new-photo-preview img {
        width: 10rem !important;
        height: 12rem !important;
    }
}

@media (max-width: 768px) {
    .photo-item img {
        width: 4rem !important;
        height: 6rem !important;
    }
    
    .new-photo-preview img {
        width: 8rem !important;
        height: 10rem !important;
    }
}

@media (max-width: 480px) {
    .photo-item img {
        width: 3rem !important;
        height: 4rem !important;
    }
    
    .new-photo-preview img {
        width: 6rem !important;
        height: 7.5rem !important;
    }
}
</style>
