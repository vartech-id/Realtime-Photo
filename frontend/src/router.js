import { createRouter, createWebHistory } from 'vue-router'
import Start from './pages/Start.vue'
import Form from './pages/Form.vue'
import Result from './pages/Result.vue'
import Admin from './pages/Admin.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Start },
    { path: '/form', component: Form },
    { path: '/result', component: Result },
    { path: '/admin', component: Admin },
    { path: '/:pathMatch(.*)*', redirect: '/' }
  ]
})
