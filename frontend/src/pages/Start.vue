<template>
  <div
    class="min-h-screen bg-cover bg-center bg-no-repeat text-white grid place-items-center relative overflow-hidden"
    style="background-image: url('/images/bg-home.png')"
  >
    <!-- Optional overlay for better text readability -->
    <div class="absolute inset-0 bg-black/20"></div>

    <!-- Main content -->
    <main class="text-center relative z-10 mt-10">
      <!-- Animated touch to start button -->
      <div class="relative">
        <router-link
          to="/form"
          class="group relative inline-flex items-center justify-center w-[500px] h-[500px] rounded-full bg-white/20 backdrop-blur-sm border-8 border-white/30 hover:border-white/50 transition-all duration-300 hover:scale-105 active:scale-95"
        >
          <!-- Ripple animation -->
          <div
            class="absolute inset-0 rounded-full bg-white/10 animate-ping"
          ></div>
          <div
            class="absolute inset-4 rounded-full bg-white/5 animate-pulse"
          ></div>

          <!-- Button content -->
          <div class="relative text-center">
            <div class="text-8xl font-bold text-white mb-6">TOUCH</div>
            <div class="text-5xl text-white/90 font-medium">TO START</div>
          </div>

          <!-- Hover effect -->
          <div
            class="absolute inset-0 rounded-full bg-gradient-to-r from-pink-400/20 to-cyan-400/20 opacity-0 group-hover:opacity-100 transition-opacity duration-300"
          ></div>
        </router-link>

        <!-- Outer ripple rings -->
        <div
          class="absolute inset-0 flex items-center justify-center pointer-events-none"
        >
          <div
            class="w-[570px] h-[570px] rounded-full border-6 border-white/20 animate-pulse"
          ></div>
        </div>
        <div
          class="absolute inset-0 flex items-center justify-center pointer-events-none"
        >
          <div
            class="w-[630px] h-[630px] rounded-full border-4 border-white/10 animate-ping"
          ></div>
        </div>
      </div>

      <!-- Subtitle -->
      <!-- <p class="mt-20 text-white/80 text-3xl font-medium">
            #AyoSampusVaksinDBD
        </p> -->
    </main>
  </div>
</template>

<style scoped>
@keyframes float {
  0%,
  100% {
    transform: translateY(0px) rotate(0deg);
  }
  50% {
    transform: translateY(-10px) rotate(1deg);
  }
}

@keyframes ripple {
  0% {
    transform: scale(0.8);
    opacity: 1;
  }
  100% {
    transform: scale(1.2);
    opacity: 0;
  }
}

.group:hover .animate-float {
  animation: float 3s ease-in-out infinite;
}

/* Custom pulse animation for the button */
@keyframes customPulse {
  0%,
  100% {
    opacity: 0.4;
    transform: scale(1);
  }
  50% {
    opacity: 0.8;
    transform: scale(1.05);
  }
}

.animate-custom-pulse {
  animation: customPulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}
</style>
