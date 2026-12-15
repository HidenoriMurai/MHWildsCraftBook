import { createApp } from 'vue'
import { createRouter, createWebHistory, RouterView } from 'vue-router'
import StartView from './views/StartView.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [{ path: '/', component: StartView }],
})

createApp(RouterView).use(router).mount('#app')
