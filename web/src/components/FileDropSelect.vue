<script setup lang="ts">
import { tr } from '../i18n'
/** 只选不传。能取得本机路径时返回 paths，否则返回 File 和分包。 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NText, NUpload, NUploadDragger } from 'naive-ui'
import { api } from '../api/client'
import { newOperationId, type PackageSelection } from '../api/operationId'
import type { UploadFileInfo } from 'naive-ui'

type TimedSelection = PackageSelection & { expiresAt?: number }

const props = defineProps<{
  modelValue: File | null
  companions?: File[]
  local?: boolean
  systemPicker?: boolean
  paths?: string[]
  selection?: TimedSelection
  accept?: string
  placeholder?: string
}>()
const emit = defineEmits<{
  'update:modelValue': [File | null]
  'update:companions': [File[]]
  'update:selection': [TimedSelection | undefined]
  'update:paths': [string[]]
}>()

function onChange(o: { fileList: UploadFileInfo[] }) {
  const files = o.fileList.map(item => item.file).filter((f): f is File => !!f)
  emit('update:modelValue', files[0] ?? null)
  if (props.companions) emit('update:companions', files.slice(1))
}

const input = ref<HTMLInputElement>()
const choosing = ref(false)
const fallback = ref(false)
const problem = ref<'invalid' | 'unavailable'>()
let cleared: string | undefined
let channel = ''
const selected = computed(() => props.paths?.length ? props.paths
  : [props.modelValue, ...(props.companions || [])].flatMap(file => file ? [file.name] : []))
let sequence = 0
let releaseDrop: (() => void) | undefined

function select(paths: string[], files: File[] = [], selection?: TimedSelection) {
  problem.value = undefined
  cleared = paths.length ? undefined : props.selection?.ticket
  emit('update:selection', paths.length && selection
    ? { ...selection, expiresAt: selection.expiresAt ?? Date.now() + 300_000 }
    : undefined)
  emit('update:paths', paths)
  emit('update:modelValue', files[0] ?? null)
  if (props.companions) emit('update:companions', files.slice(1))
}

watch(() => props.selection?.ticket, (ticket, previous, cleanup) => {
  if (!ticket) {
    if (previous && previous !== cleared) problem.value = 'invalid'
    return
  }
  cleared = undefined
  const timer = window.setTimeout(() => {
    if (props.selection?.ticket !== ticket) return
    select([])
    problem.value = 'invalid'
  }, Math.max(0, (props.selection?.expiresAt ?? Date.now() + 300_000) - Date.now()))
  cleanup(() => window.clearTimeout(timer))
}, { immediate: true })

function remove(index: number) {
  sequence++
  const files = props.modelValue ? [props.modelValue, ...(props.companions || [])] : []
  select((props.paths || []).filter((_, i) => i !== index), files.filter((_, i) => i !== index), props.selection)
}

function selectFiles(files: FileList | null) {
  if (!files?.length) return
  sequence++
  releaseDrop?.()
  select([], props.companions ? Array.from(files) : [files[0]])
}

async function choose() {
  if (choosing.value) return
  const id = ++sequence
  releaseDrop?.()
  choosing.value = true
  const native = window.pywebview?.api
  try {
    let paths: string[] | null = null
    if (!fallback.value && native?.pick_package && native.claim_package) {
      const operationId = newOperationId()
      const result = await native.pick_package(operationId, !!props.companions)
      if (sequence !== id || !result) return
      if ('error' in result) {
        if (result.error === 'invalid') select([])
        problem.value = result.error
      } else if (result.paths.length && /^[0-9a-f]{64}$/.test(result.ticket)) {
        select(result.paths, [], { operationId, ticket: result.ticket })
      } else {
        select([])
        problem.value = 'invalid'
      }
      return
    } else if (!fallback.value && props.systemPicker) {
      const result = await api.post<{ paths: string[] | null }>('/api/projects/pick-files', { project: !props.companions })
      paths = result.paths
    }
    if (sequence !== id) return
    if (paths?.length) select(paths)
    if (paths === null) {
      fallback.value = true
      input.value?.click()
    }
  } catch {
    if (sequence === id) {
      if (native?.pick_package && native.claim_package) {
        problem.value = 'unavailable'
        return
      }
      fallback.value = true
      input.value?.click()
    }
  } finally {
    choosing.value = false
  }
}

function drop(event: DragEvent) {
  const files = Array.from(event.dataTransfer?.files ?? [])
  if (!files.length || choosing.value) return
  if (!props.companions) files.splice(1)
  releaseDrop?.()
  const bridge = (window as Window & { chrome?: { webview?: {
    postMessageWithAdditionalObjects?(message: string[], files: File[]): void
  } } }).chrome?.webview
  if (!channel || !bridge?.postMessageWithAdditionalObjects || !window.pywebview?.api.claim_package) {
    select([], files)
    return
  }
  // 只接受同一次消息附带的原生文件，绝不按名称从跨窗口路径池猜测。
  select([])
  const token = newOperationId()
  function finish(paths?: string[], ticket?: string) {
    releaseDrop?.()
    if (ticket && /^[0-9a-f]{64}$/.test(ticket) && Array.isArray(paths) && paths.length === files.length
        && paths.every((p, i) => typeof p === 'string' && p.split(/[\\/]/).pop() === files[i].name)) {
      select(paths, [], { operationId: token, ticket })
    } else select([], files)
  }
  function receive(e: Event) {
    const detail = (e as CustomEvent).detail
    if (detail?.token === token) finish(detail.paths, detail.ticket)
  }
  const timer = window.setTimeout(finish, 700)
  window.addEventListener('rt-package-drop', receive)
  releaseDrop = () => {
    window.clearTimeout(timer)
    window.removeEventListener('rt-package-drop', receive)
    releaseDrop = undefined
  }
  const payload = { nodeId: channel, event: { type: 'rt-package-drop', rtPackageId: token,
    dataTransfer: { files: files.map(({ name, size, lastModified }) => ({ name, size, lastModified })) } } }
  try {
    bridge.postMessageWithAdditionalObjects(['pywebviewEventHandler', JSON.stringify(payload), 'rt-package-drop'], files)
  } catch { finish() }
}

onMounted(async () => {
  if (props.local && window.pywebview?.api.enable_package_drop) {
    try { channel = await window.pywebview.api.enable_package_drop() }
    catch { channel = '' }
  }
})
onBeforeUnmount(() => {
  sequence++
  releaseDrop?.()
})
</script>

<template>
  <div v-if="local">
    <input ref="input" hidden type="file" :accept="accept" :multiple="!!companions"
           @change="selectFiles(input?.files ?? null); if (input) input.value = ''">
    <n-button block dashed class="package-picker" data-test="package-picker" :loading="choosing"
              @click="choose" @dragover.prevent @drop.prevent="drop">
      {{ placeholder || tr('点击或拖拽选择文件') }}
    </n-button>
    <div v-if="problem" role="alert">
      <n-text type="warning">{{ problem === 'invalid' ? tr('文件选择已失效，请重新选择') : tr('暂时无法选择本机文件，请重试或改用上传。') }}</n-text>
      <n-button size="small" data-test="package-retry" :loading="choosing" @click="choose">{{ tr('重试') }}</n-button>
      <n-button size="small" data-test="package-upload" :disabled="choosing" @click="input?.click()">{{ tr('上传') }}</n-button>
    </div>
    <n-text v-if="paths?.length && companions" depth="3" class="rt-fs12">{{ tr('直接读取本机文件，无需上传。可多选主包与分包。') }}</n-text>
    <div v-for="(name, i) in selected" :key="i" class="package-name">
      <n-text>{{ name }}</n-text>
      <n-button size="tiny" text :aria-label="tr('删除') + ' ' + name"
                @click="remove(i)">×</n-button>
    </div>
  </div>
  <n-upload v-else :default-upload="false" :show-file-list="!!companions" :multiple="!!companions" :max="companions ? undefined : 1"
            :accept="accept" @change="onChange">
    <n-upload-dragger>
      <div style="padding: 12px">
        <n-text>{{ modelValue?.name || placeholder || tr('点击或拖拽选择文件') }}</n-text>
      </div>
    </n-upload-dragger>
  </n-upload>
</template>

<style scoped>
.package-picker { height: auto; min-height: 72px; white-space: normal; }
.package-name { display: flex; align-items: center; justify-content: space-between; gap: 8px; overflow-wrap: anywhere; }
</style>
