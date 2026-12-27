<script setup lang="ts">
import { tr } from '../i18n'
/** 只选不传。能取得本机路径时返回 paths，否则返回 File 和分包。 */
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { NButton, NText, NUpload, NUploadDragger } from 'naive-ui'
import { api } from '../api/client'
import { pickGameFiles, pickZip } from '../api/native'
import type { UploadFileInfo } from 'naive-ui'

const props = defineProps<{
  modelValue: File | null
  companions?: File[]
  local?: boolean
  systemPicker?: boolean
  paths?: string[]
  accept?: string
  placeholder?: string
}>()
const emit = defineEmits<{
  'update:modelValue': [File | null]
  'update:companions': [File[]]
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
const selected = computed(() => props.paths?.length ? props.paths
  : [props.modelValue, ...(props.companions || [])].flatMap(file => file ? [file.name] : []))
let sequence = 0
let releaseDrop: (() => void) | undefined

function select(paths: string[], files: File[] = []) {
  emit('update:paths', paths)
  emit('update:modelValue', files[0] ?? null)
  if (props.companions) emit('update:companions', files.slice(1))
}

function remove(index: number) {
  sequence++
  const files = props.modelValue ? [props.modelValue, ...(props.companions || [])] : []
  select((props.paths || []).filter((_, i) => i !== index), files.filter((_, i) => i !== index))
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
    if (!fallback.value && props.companions && native?.pick_game_files) {
      paths = await pickGameFiles()
    } else if (!fallback.value && !props.companions && native?.pick_zip) {
      const file = await pickZip()
      paths = file ? [file] : []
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
  if (!window.pywebview?.api.enable_package_drop) {
    select([], files)
    return
  }
  // pywebview serializes the event as it bubbles to document. Keep this drop atomic.
  select([])
  const token = crypto.randomUUID()
  Object.assign(event, { rtPackageId: token })
  function finish(paths?: string[]) {
    releaseDrop?.()
    if (paths?.length === files.length && paths.every((p, i) => p.split(/[\\/]/).pop() === files[i].name)) {
      select(paths)
    } else select([], files)
  }
  function receive(e: Event) {
    const detail = (e as CustomEvent).detail
    if (detail.token === token) finish(detail.paths)
  }
  const timer = window.setTimeout(finish, 700)
  window.addEventListener('rt-package-drop', receive)
  releaseDrop = () => {
    window.clearTimeout(timer)
    window.removeEventListener('rt-package-drop', receive)
    releaseDrop = undefined
  }
}

onMounted(() => {
  if (props.local && window.pywebview?.api.enable_package_drop) enableDrop()
})
onBeforeUnmount(() => {
  sequence++
  releaseDrop?.()
})
</script>

<script lang="ts">
let dropRegistered = false
function enableDrop() {
  if (dropRegistered) return
  dropRegistered = true
  window.pywebview?.api.enable_package_drop?.().catch(() => { dropRegistered = false })
}
</script>

<template>
  <div v-if="local">
    <input ref="input" hidden type="file" :accept="accept" :multiple="!!companions"
           @change="selectFiles(input?.files ?? null); if (input) input.value = ''">
    <n-button block dashed class="package-picker" data-test="package-picker" :loading="choosing"
              @click="choose" @dragover.prevent @drop.prevent="drop">
      {{ placeholder || tr('点击或拖拽选择文件') }}
    </n-button>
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
