<script setup lang="ts">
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
import { AddOutline, RefreshOutline, TrashOutline } from '@vicons/ionicons5'
import { api, ApiError, toastError, toastOk } from '../api/client'
import { renderIcon } from '../components/icons'
import FontPreview from '../components/FontPreview.vue'
import PageHeader from '../components/PageHeader.vue'
import PageShell from '../components/PageShell.vue'
import { formatFontSize, isFontFile } from '../lib/fontConfig'

interface FontEntry {
  name: string
  size: number
  format: string
  source: 'data' | 'app'
}

const message = useMessage()
const fonts = ref<FontEntry[]>([])
const dir = ref('')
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
    } catch (e) {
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
    if (added) toastOk(message, `已添加 ${added} 个字体`)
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
    message.warning('只支持 .ttf、.otf、.ttc 字体文件')
    return
  }
  if (fonts.length < all.length) {
    message.warning(`已忽略 ${all.length - fonts.length} 个非字体文件`)
  }
  void uploadFiles(fonts)
}

async function remove(name: string, force = false) {
  deleting.value = true
  try {
    await api.del(`/api/fonts/${encodeURIComponent(name)}${force ? '?force=true' : ''}`)
    toastOk(message, `已删除字体 ${name}`)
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
      <page-header title="软件内字体" help-section="17">
        <template #actions>
          <n-button size="small" quaternary :render-icon="renderIcon(RefreshOutline)"
                    title="刷新" @click="refresh" />
        </template>
      </page-header>
    </template>

    <div class="fonts-page">
      <div v-if="dragging" class="fonts-page__drop">松开鼠标添加字体</div>
      <div class="page-narrow">
      <n-card size="small" style="margin-bottom: 16px">
        <n-space vertical :size="8">
          <n-text depth="3" style="font-size: 12px">
            软件不自带字体。添加的字体保存在数据目录的 fonts 文件夹，导出游戏时用来替换游戏自带的字体。
          </n-text>
          <n-space align="center" :size="12">
            <n-button size="small" type="primary" :loading="uploading"
                      :render-icon="renderIcon(AddOutline)" @click="pickFiles">
              添加字体
            </n-button>
            <n-text depth="3" style="font-size: 12px">
              支持 .ttf、.otf、.ttc 格式，可一次选择多个文件，也可以把文件直接拖进页面
            </n-text>
            <input ref="fileInput" type="file" accept=".ttf,.otf,.ttc" multiple
                   class="font-file-input" @change="onFiles" />
          </n-space>
          <n-text v-if="dir" depth="3" style="font-size: 12px">
            字体文件夹：{{ dir }}
          </n-text>
        </n-space>
      </n-card>

      <n-spin :show="loading">
        <n-empty v-if="!fonts.length" description="软件内还没有字体" style="padding: 48px 0">
          <template #extra>
            <n-text depth="3" style="font-size: 13px">
              点击上方的「添加字体」，选择电脑上的字体文件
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
                {{ f.source === 'data' ? '数据目录' : '程序目录' }}
              </n-tag>
              <span class="font-item__spacer" />
              <PersistentConfirm v-if="f.source === 'data'" @positive-click="remove(f.name)">
                <template #trigger>
                  <n-button size="tiny" quaternary type="error"
                            :render-icon="renderIcon(TrashOutline)">删除</n-button>
                </template>
                确定删除字体 {{ f.name }}？
              </PersistentConfirm>
              <n-text v-else depth="3" style="font-size: 12px">程序目录的字体不能删除</n-text>
            </div>
            <font-preview :src="`/api/fonts/${encodeURIComponent(f.name)}/file`"
                          :available="f.format !== 'ttc'"
                          :fallback-src="`/api/fonts/${encodeURIComponent(f.name)}/preview`" />
          </n-card>
        </div>
      </n-spin>
      </div>
    </div>

    <n-modal :mask-closable="false" :show="!!inUse" preset="card" title="该字体正在被项目使用"
             style="width: min(520px, 96vw)" @update:show="(v) => { if (!v) inUse = null }">
      <n-space vertical :size="12">
        <n-text style="font-size: 13px">{{ inUse?.text }}</n-text>
        <n-text depth="3" style="font-size: 12px">
          删除后，这些项目导出会改用软件内的其他字体。仍要删除吗？
        </n-text>
        <n-space justify="end">
          <n-button size="small" @click="inUse = null">取消</n-button>
          <n-button size="small" type="error" :loading="deleting"
                    @click="inUse && remove(inUse.name, true)">仍要删除</n-button>
        </n-space>
      </n-space>
    </n-modal>
  </page-shell>
</template>

<style scoped>
.font-file-input { display: none; }
.fonts-page { position: relative; min-height: 100%; }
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
  margin-bottom: var(--rt-space-2);
}
.font-item__name {
  font-size: var(--rt-fs-md);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.font-item__spacer { flex: 1; }
</style>
