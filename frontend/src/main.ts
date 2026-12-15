import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import StartView from './views/StartView.vue'
import MaterialView from './views/MaterialView.vue'
import RecipeForm from './views/RecipeForm.vue'
import './style.css'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: StartView },
    { path: '/materials', component: MaterialView },
    { path: '/materials/:id(\\d+)', component: MaterialView },
    { path: '/recipes/:id(\\d+)', component: StartView },
    { path: '/recipes/new', component: RecipeForm },
    { path: '/recipes/:id(\\d+)/edit', component: RecipeForm },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

createApp(App).use(router).mount('#app')
