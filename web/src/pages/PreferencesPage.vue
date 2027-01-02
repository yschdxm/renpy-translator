<script setup lang="ts">
import { tr } from '../i18n'
import { onActivated, onMounted, ref } from 'vue'
import { NButton, NSpace, NSpin, NText, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { readPreferences } from '../i18n/sync'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import PageToolbar from '../components/PageToolbar.vue'
import LanSettings from '../components/LanSettings.vue'
import { useSessionStore } from '../stores/session'
import PreferencesForm from '../components/PreferencesForm.vue'
import type { Setup } from '../composables/preferences'

const session = useSessionStore()
const setup = ref<Setup>()
const message = useMessage()
const form = ref<InstanceType<typeof PreferencesForm>>()
const version = ref('')
onMounted(async () => {
  try {
    const data = await api.get<{ version: string }>('/api/health')
    if (typeof data.version === 'string') version.value = data.version
  } catch { /* 版本号缺失不影响偏好设置或手动检查。 */ }
})
function checkUpdate() {
  window.dispatchEvent(new Event('rt:check-update'))
}
function support() {
  window.rtWorkspace?.home('/sponsor')
}
const loading = ref(false)
async function refresh() {
  if (setup.value || loading.value) return
  loading.value = true
  try {
    setup.value = await readPreferences()
  } catch (e) { toastError(message, e) }
  finally { loading.value = false }
}
onMounted(refresh)
onActivated(refresh)
function saved(enabled: boolean) {
  window.dispatchEvent(new CustomEvent('rt:preferences', {detail: enabled}))
}
</script>
<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title><page-header :title="tr('偏好设置')" help-section="20" /></template>
        <template #actions>
          <lan-settings v-if="!session.remote" />
          <n-button v-if="form && !form.wizard" size="small"
                    :disabled="form.busy || form.saving || form.saveFailed || form.invalid"
                    @click="form.startWizard()">{{ tr('重新运行向导') }}</n-button>
          <n-button v-if="!setup && !loading" size="small" @click="refresh">{{ tr('重试') }}</n-button>
        </template>
        <template #meta>
          <n-spin v-if="loading" size="small" />
          <span v-else-if="form?.status" role="status">{{ form.status }}</span>
        </template>
      </page-toolbar>
    </template>
    <div class="page-narrow page-stack">
      <preferences-form v-if="setup" ref="form" :setup="setup" @done="saved">
        <template #about>
          <strong>{{ tr('关于') }}</strong>
          <n-space align="center" justify="space-between">
            <span>{{ tr("Ren'Py 翻译工具") }} <bdi v-if="version">v{{ version }}</bdi></span>
            <n-space align="center" size="small">
              <n-button size="small" @click="support">{{ tr('支持开发') }}</n-button>
              <n-button size="small" secondary type="primary" @click="checkUpdate">{{ tr('立即检查更新') }}</n-button>
            </n-space>
          </n-space>
          <n-text depth="3">{{ tr("AI 翻译 + 手动校对的 Ren'Py 视觉小说汉化工具。") }}</n-text>
        </template>
      </preferences-form>
    </div>
  </page-shell>
</template>
