<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 路径配置页：Ren'Py SDK + 数据目录 */
import { onMounted, ref } from 'vue'
import {
  NButton, NCard, NInput, NInputGroup, NModal, NSpace, NSpin,
  NTag, NText, useMessage,
} from 'naive-ui'
import { CloudDownloadOutline, FolderOpenOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import { usePageLoad } from '../composables/usePageLoad'
import PageRefresh from '../components/PageRefresh.vue'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { nativeReady, pickDirectory } from '../api/native'
import { useJobTask } from '../composables/useJobTask'
import { usePageScroll } from '../composables/usePageScroll'
import { useSessionStore } from '../stores/session'

const message = useMessage()
const session = useSessionStore()
const { runJob } = useJobTask()

interface SdkInfo {
  version: string
  version_tuple: number[]
  path: string
  major: number
}
type AndroidTools = Record<string, { jdk: number; api: string; build_tools: string[]; platform: boolean }>
const android = ref<AndroidTools>({})
const sdkList = ref<SdkInfo[]>([])
const sdkVersion = ref('')
const guiMode = ref(false)

// ---- 数据目录 ----
const dataDir = ref('')
const newDataDir = ref('')
const migrating = ref(false)

const { loading, failed, refresh } = usePageLoad(
  () => api.get<{ sdks: SdkInfo[]; data_dir: string; android?: AndroidTools }>('/api/settings'),
  settings => {
    sdkList.value = settings.sdks || []
    android.value = settings.android || {}
    if (newDataDir.value === dataDir.value) newDataDir.value = settings.data_dir
    dataDir.value = settings.data_dir
  },
  e => toastError(message, e),
)

async function browseDataDir() {
  const dir = await pickDirectory()
  if (dir) newDataDir.value = dir
}

async function migrateDataDir() {
  if (migrating.value || loading.value || failed.value) return
  if (!newDataDir.value.trim() || newDataDir.value.trim() === dataDir.value) {
    message.warning(tr('请输入与当前不同的新目录'))
    return
  }
  migrating.value = true
  try {
    const result = await api.put<{
      home: string; moved: string[]
      leftover?: string[]; leftover_dir?: string; restarting?: boolean
    }>('/api/settings/data-dir', { path: newDataDir.value.trim() })
    dataDir.value = result.home
    newDataDir.value = result.home
    await session.refresh()
    toastOk(message, `${tr('数据目录已迁移（')}${result.moved.length}${tr(' 项）')}`)
    if (result.leftover?.length) {
      message.info(
        `${result.leftover.length} 个被占用的日志文件已复制到新目录，`
        + tr('程序将自动重启以完成清理，恢复后页面会自动刷新'),
        { duration: 12000, closable: true })
    }
  } catch (e) {
    toastError(message, e)
  } finally {
    migrating.value = false
  }
}

const downloading = ref(false)
async function downloadSdk(version: string) {
  if (downloading.value || migrating.value) return
  downloading.value = true
  try {
    await runJob(
      () => api.post('/api/settings/sdk/download', { version }),
      async (status) => {
        if (status === 'succeeded') {
          await refresh()
          toastOk(message, tr('SDK 下载完成'))
        }
      })
  } finally { downloading.value = false }
}

onMounted(async () => {
  guiMode.value = await nativeReady()
  await refresh()
})
usePageScroll(() => { if (!migrating.value) return refresh() })
</script>

<template>
  <page-shell>
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('路径配置')" help-section="2" />
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="loading" :disabled="migrating" @refresh="refresh" /></template>
      </page-toolbar>
    </template>

    <div class="page-narrow page-stack">

    <n-card size="small" title="Ren'Py SDK">
      <n-space vertical :size="12">
        <n-text depth="3" class="rt-field-hint">
          {{ tr('创建、更新和导出项目时按游戏引擎版本精确匹配 SDK，缺少的精确版本会自动下载； 无法取得精确版本时退回同大版本最新，并在任务日志中提示。SDK 固定安装在数据目录的 tools/ 下。') }}
        </n-text>
        <template v-if="sdkList.length">
          <div v-for="s in sdkList" :key="s.path" class="path-sdk-row">
            <n-tag size="small" type="success" class="path-sdk-tag">{{ s.version }}</n-tag>
            <n-text class="rt-fs13 rt-path-text">{{ s.path }}</n-text>
          </div>
        </template>
        <n-text v-else-if="!loading && !failed" depth="3" class="rt-fs13">{{ tr('未安装任何 SDK') }}</n-text>
        <n-space align="center" wrap>
          <n-button size="small" :disabled="downloading || migrating" :render-icon="renderIcon(CloudDownloadOutline)"
                    @click="downloadSdk('8.5.3')">{{ tr('下载 8.5.3') }}</n-button>
          <n-button size="small" :disabled="downloading || migrating" :render-icon="renderIcon(CloudDownloadOutline)"
                    @click="downloadSdk('7.4.11')">{{ tr('下载 7.4.11') }}</n-button>
          <n-text depth="3" class="rt-fs12">{{ tr('其他版本：') }}</n-text>
          <n-input v-model:value="sdkVersion" size="small" class="path-version-input"
                   :placeholder="tr('如 8.4.1')" />
          <n-button size="small" :disabled="downloading || migrating || !sdkVersion.trim()"
                    @click="downloadSdk(sdkVersion.trim())">{{ tr('下载') }}</n-button>
        </n-space>
      </n-space>
    </n-card>

    <n-card size="small" :title="'Android · ' + tr('实验性功能')">
      <n-space vertical>
        <n-text class="rt-fs13 rt-path-text">{{ dataDir }}/tools/android</n-text>
        <div v-for="(kit, version) in android" :key="version">
          <n-tag size="small">RAPT {{ version }}</n-tag>
          JDK {{ kit.jdk }} · Android {{ kit.api }} {{ kit.platform ? '✓' : '—' }}
          · Build-Tools {{ kit.build_tools.join(', ') || '—' }}
        </div>
        <n-text class="rt-fs13 rt-path-text">{{ dataDir }}/android-identities</n-text>
      </n-space>
    </n-card>

    <n-card size="small" :title="tr('数据目录')">
      <n-space vertical :size="12">
        <n-text depth="3" class="rt-field-hint">
          {{ tr('项目、配置、日志、导出等全部数据的位置。修改后会把现有数据迁移过去（迁移期间请勿操作）。') }}
        </n-text>
        <n-text class="rt-fs13 rt-path-text">{{ tr('当前：') }}{{ dataDir }}</n-text>
        <n-input-group class="path-input-group">
          <n-input v-model:value="newDataDir" :placeholder="tr('新数据目录')" class="path-dir-input" />
          <n-button v-if="guiMode" size="small"
                    :render-icon="renderIcon(FolderOpenOutline)"
                    @click="browseDataDir">{{ tr('浏览') }}</n-button>
          <PersistentConfirm @positive-click="migrateDataDir">
            <template #trigger>
              <n-button size="small" type="warning" :disabled="migrating || loading || failed">
                {{ tr('迁移并切换') }}
              </n-button>
            </template>
            <span class="rt-path-text">{{ tr('将把') }} {{ dataDir }} {{ tr('的全部数据迁移到') }} {{ newDataDir }}{{ tr('，确定？') }}</span>
          </PersistentConfirm>
        </n-input-group>
      </n-space>
    </n-card>

    <n-modal class="rt-modal-compact rt-detail-modal" :show="migrating" preset="card" :title="tr('正在迁移数据目录')"
             :mask-closable="false" :closable="false" :close-on-esc="false">
      <n-space align="center">
        <n-spin size="small" />
        <n-text>{{ tr('正在迁移全部数据，请勿关闭应用...') }}</n-text>
      </n-space>
    </n-modal>
    </div>
  </page-shell>
</template>

<style scoped>
.path-sdk-row {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  min-inline-size: 0;
}
.path-sdk-tag {
  min-inline-size: 66px;
  justify-content: center;
  flex-shrink: 0;
}
.path-version-input {
  inline-size: 96px;
  max-inline-size: 100%;
}
.path-input-group {
  inline-size: 100%;
  max-inline-size: 100%;
}
.path-dir-input {
  min-inline-size: 0;
  flex: 1;
}
</style>
