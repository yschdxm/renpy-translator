<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from '../components/PersistentConfirm.vue'
/** 软件内字体页：展示已经放进软件的字体（带预览），添加与删除。
 *
 * 软件不自带字体：这里添加的字体保存在数据目录的 fonts 文件夹，
 * 导出时用来替换游戏字体。
 */
import { onActivated, onMounted, ref } from 'vue'
import {
  NButton, NCard, NEmpty, NModal, NSpace, NSpin, NTag, NText,
  useMessage,
} from 'naive-ui'
import { AddOutline, TrashOutline } from '@vicons/ionicons5'
import { api, ApiError, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import FontPreview from '../components/FontPreview.vue'
import PageRefresh from '../components/PageRefresh.vue'
import { usePageActivation } from '../composables/pageActivation'
import PageHeader from '../components/PageHeader.vue'
import PageToolbar from '../components/PageToolbar.vue'
import PageShell from '../components/PageShell.vue'
import { formatFontSize, isFontFile } from '../lib/fontConfig'

interface FontEntry {
  version?: string
  name: string
  size: number
  format: string
  source: 'data' | 'app'
}

const message = useMessage()
const { isActive } = usePageActivation()
const fonts = ref<FontEntry[]>([])
const dir = ref('')
const failed = ref(false)
const loading = ref(false)
const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

// 被项目引用时的强制删除确认
const inUse = ref<{ name: string; text: string } | null>(null)
const deleting = ref(false)

let inflight: Promise<void> | null = null

function refresh(): Promise<void> {
  if (inflight) return inflight
  loading.value = true
  inflight = (async () => {
    try {
      const data = await api.get<{ fonts: FontEntry[]; dir: string }>('/api/fonts')
      fonts.value = data.fonts
      dir.value = data.dir
      failed.value = false
    } catch (e) {
      failed.value = true
      toastError(message, e)
    } finally {
      loading.value = false
      inflight = null
    }
  })()
  return inflight
}

function pickFiles() {
  fileInput.value?.click()
}

async function uploadFiles(files: File[]) {
  if (uploading.value || deleting.value || loading.value) return
  uploading.value = true
  let added = 0
  try {
    for (const file of files) {
      const form = new FormData()
      form.append('file', file, file.name)
      try {
        await api.postForm('/api/fonts', form)
        added++
      } catch (err) {
        // 逐个上传：某个失败不影响其余，失败原因单独提示
        toastError(message, err)
      }
    }
    if (added) toastOk(message, `${tr('已添加 ')}${added}${tr(' 个字体')}`)
  } finally {
    uploading.value = false
    await refresh()
  }
}

function onFiles(e: Event) {
  const input = e.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  if (files.length) void uploadFiles(files)
}

// ---- 拖拽导入：把文件从资源管理器拖到页面任意位置 ----

const dragging = ref(false)
let dragDepth = 0

function carriesFiles(e: DragEvent): boolean {
  return Array.from(e.dataTransfer?.types || []).includes('Files')
}

function onDragEnter(e: DragEvent) {
  if (!carriesFiles(e)) return
  e.preventDefault()
  dragDepth++
  dragging.value = true
}

function onDragOver(e: DragEvent) {
  if (!carriesFiles(e)) return
  // 不阻止默认行为，浏览器会直接打开被拖进来的文件
  e.preventDefault()
  if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy'
}

function onDragLeave(e: DragEvent) {
  if (!carriesFiles(e)) return
  dragDepth = Math.max(0, dragDepth - 1)
  if (!dragDepth) dragging.value = false
}

function onDrop(e: DragEvent) {
  if (!carriesFiles(e)) return
  e.preventDefault()
  dragDepth = 0
  dragging.value = false
  const all = Array.from(e.dataTransfer?.files || [])
  const fonts = all.filter((f) => isFontFile(f.name))
  if (!fonts.length) {
    message.warning(tr('只支持 .ttf、.otf、.ttc 字体文件'))
    return
  }
  if (fonts.length < all.length) {
    message.warning(`${tr('已忽略 ')}${all.length - fonts.length}${tr(' 个非字体文件')}`)
  }
  void uploadFiles(fonts)
}

async function remove(name: string, force = false) {
  if (uploading.value || deleting.value || loading.value) return
  deleting.value = true
  try {
    await api.del(`/api/fonts/${encodeURIComponent(name)}${force ? '?force=true' : ''}`)
    toastOk(message, `${tr('已删除字体 ')}${name}`)
    inUse.value = null
    await refresh()
  } catch (e) {
    if (e instanceof ApiError && e.code === 'FONT_IN_USE') {
      inUse.value = { name, text: e.message }
    } else {
      toastError(message, e)
    }
  } finally {
    deleting.value = false
  }
}

onMounted(refresh)
// 页面实例被外壳缓存：离开期间可能改过字体，回来时重新读取
onActivated(refresh)
</script>

<template>
  <page-shell
    @dragenter="onDragEnter" @dragover="onDragOver"
    @dragleave="onDragLeave" @drop="onDrop"
  >
    <template #head>
      <page-toolbar>
        <template #title>
          <page-header :title="tr('软件内字体')" help-section="17" />
        </template>
        <template #actions>
          <n-button size="small" type="primary" :loading="uploading" :disabled="loading || deleting"
                    :render-icon="renderIcon(AddOutline)" @click="pickFiles">
            {{ tr('添加字体') }}
          </n-button>
        </template>
        <template #refresh><page-refresh :failed="failed" :loading="loading" :disabled="uploading || deleting" @refresh="refresh" /></template>
      </page-toolbar>
    </template>

    <div class="fonts-page">
      <div v-if="dragging" class="fonts-page__drop">{{ tr('松开鼠标添加字体') }}</div>
      <div class="page-narrow page-stack">
      <n-card size="small">
        <n-space vertical :size="8">
          <n-text depth="3" class="rt-field-hint">
            {{ tr('软件不自带字体。添加的字体保存在数据目录的 fonts 文件夹，导出游戏时用来替换游戏自带的字体。') }}
          </n-text>
          <n-space align="center" :size="12" wrap>
            <n-text depth="3" class="rt-field-hint">
              {{ tr('支持 .ttf、.otf、.ttc 格式，可一次选择多个文件，也可以把文件直接拖进页面') }}
            </n-text>
            <input ref="fileInput" type="file" accept=".ttf,.otf,.ttc" multiple
                   class="font-file-input" @change="onFiles" />
          </n-space>
          <n-text v-if="dir" depth="3" class="rt-field-hint rt-path-text">
            {{ tr('字体文件夹：') }}{{ dir }}
          </n-text>
        </n-space>
      </n-card>

      <n-spin :show="loading">
        <n-empty v-if="!loading && !failed && !fonts.length" :description="tr('软件内还没有字体')" style="padding-block: var(--rt-space-8)">
          <template #extra>
            <n-text depth="3" class="rt-fs13">
              {{ tr('点击上方的「添加字体」，选择电脑上的字体文件') }}
            </n-text>
          </template>
        </n-empty>

        <div v-else class="font-list">
          <n-card v-for="f in fonts" :key="f.name" size="small" class="font-item">
            <div class="font-item__head">
              <n-text class="font-item__name" :title="f.name">{{ f.name }}</n-text>
              <n-tag size="small" :bordered="false">{{ f.format }}</n-tag>
              <n-tag size="small" :bordered="false" type="info">
                {{ formatFontSize(f.size) }}
              </n-tag>
              <n-tag size="small" :bordered="false"
                     :type="f.source === 'data' ? 'success' : 'default'">
                {{ f.source === 'data' ? tr('数据目录') : tr('程序目录') }}
              </n-tag>
              <span class="font-item__spacer" />
              <PersistentConfirm v-if="f.source === 'data'" @positive-click="remove(f.name)">
                <template #trigger>
                  <n-button size="tiny" quaternary type="error" :disabled="loading || uploading || deleting"
                            :render-icon="renderIcon(TrashOutline)">{{ tr('删除') }}</n-button>
                </template>
                <span class="rt-path-text">{{ tr('确定删除字体') }} {{ f.name }}？</span>
              </PersistentConfirm>
              <n-text v-else depth="3" class="rt-fs12">{{ tr('程序目录的字体不能删除') }}</n-text>
            </div>
            <font-preview :src="`/api/fonts/${encodeURIComponent(f.name)}/file${f.version ? '?v=' + f.version : ''}`"
                          :available="f.format !== 'ttc'"
                          :fallback-src="`/api/fonts/${encodeURIComponent(f.name)}/preview${f.version ? '?v=' + f.version : ''}`" />
          </n-card>
        </div>
      </n-spin>
      </div>
    </div>

    <n-modal v-if="isActive" class="rt-modal-compact rt-confirm-modal" :mask-closable="false" :show="!!inUse" :closable="!deleting" :close-on-esc="!deleting" preset="card" :title="tr('该字体正在被项目使用')"
             @update:show="(v) => { if (!v) inUse = null }">
      <n-space vertical :size="12">
        <n-text class="rt-fs13 rt-path-text">{{ inUse?.text }}</n-text>
        <n-text depth="3" class="rt-field-hint">
          {{ tr('删除后，这些项目导出会改用软件内的其他字体。仍要删除吗？') }}
        </n-text>
      </n-space>
      <template #footer>
        <n-space justify="end">
          <n-button :disabled="deleting" @click="inUse = null">{{ tr('取消') }}</n-button>
          <n-button type="error" :loading="deleting"
                    @click="inUse && remove(inUse.name, true)">{{ tr('仍要删除') }}</n-button>
        </n-space>
      </template>
    </n-modal>
  </page-shell>
</template>

<style scoped>
.font-file-input { display: none; }
.fonts-page { position: relative; min-block-size: 100%; }
/* 拖拽提示盖住整页内容区，不拦截鼠标事件（拖放由页面骨架接收） */
.fonts-page__drop {
  position: absolute;
  inset: 0;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2px dashed var(--rt-primary);
  border-radius: 8px;
  background: var(--rt-surfaceActive);
  color: var(--rt-primary);
  font-size: var(--rt-fs-lg);
  pointer-events: none;
}
.font-list {
  display: flex;
  flex-direction: column;
  gap: var(--rt-space-3);
}
.font-item__head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--rt-space-2);
  margin-block-end: var(--rt-space-2);
  min-inline-size: 0;
}
.font-item__name {
  font-size: var(--rt-fs-md);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-inline-size: 0;
  max-inline-size: 100%;
}
.font-item__spacer { flex: 1; }
</style>
