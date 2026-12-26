import PageDataState from './components/PageDataState.vue'
import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { ElAlert, ElButton, ElCheckbox, ElForm, ElFormItem, ElInput, ElMessage } from 'element-plus'
import 'element-plus/dist/index.css'

const app = createApp(App)
app.component('PageDataState', PageDataState)
for (const component of [ElAlert, ElButton, ElCheckbox, ElForm, ElFormItem, ElInput]) {
  app.component(component.name, component)
}
app.use(ElMessage)
// Resolve the business controls before mounting any authenticated layout.
let controlsReady
router.beforeEach(async to => {
  if (to.meta.hideLayout) return
  controlsReady ??= import('./businessControls')
    .then(({ default: controls }) => app.use(controls))
    .catch(error => { controlsReady = undefined; throw error })
  await controlsReady
})
app.use(router)
app.mount('#app')
