import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from './router'
import './styles/global.css'

import { reportClientFault } from './lib/clientFault'

const app = createApp(App)
app.config.errorHandler = (error, _instance, info) => {
  console.error(error)
  reportClientFault('vue', error, info)
}
window.addEventListener('error', event => reportClientFault('window', event.error))
window.addEventListener('unhandledrejection', event => reportClientFault('promise', event.reason))
app.use(createPinia())
app.use(router)
app.mount('#app')
if (document.querySelector('#app > *')) document.getElementById('boot-status')?.remove()
