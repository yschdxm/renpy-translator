<script setup lang="ts">
import { tr } from '../../i18n'
/** 单模板 JSON 导入弹窗：严格校验 ID 和版本，仅加载到草稿不自动保存 */
import { ref, watch } from 'vue'
import { NAlert, NButton, NInput, NModal, NSpace, NText } from 'naive-ui'
import type { PromptItem } from './promptUtils'
import { getPromptVersion, parsePromptImport } from './promptUtils'

const props = defineProps<{
  show: boolean
  prompt: PromptItem | null
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
  apply: [text: string]
}>()

const rawJson = ref('')
const errorText = ref('')
const fileInput = ref<HTMLInputElement | null>(null)

let fileSeq = 0
function invalidateRead() { fileSeq++ }
watch(() => props.show, (open) => {
  fileSeq++
  if (open) {
    rawJson.value = ''
    errorText.value = ''
  }
})

function onPickFile() {
  fileInput.value?.click()
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const seq = ++fileSeq
  try {
    const text = await file.text()
    if (seq !== fileSeq) return
    rawJson.value = text
    errorText.value = ''
  } catch {
    if (seq !== fileSeq) return
    errorText.value = '读取文件失败，请重试或直接粘贴 JSON'
  } finally {
    input.value = ''
  }
}

function submit() {
  if (!props.prompt) return
  const res = parsePromptImport(rawJson.value, props.prompt)
  if (!res.ok) {
    errorText.value = res.error
    return
  }
  emit('apply', res.text)
  emit('update:show', false)
}

function close() {
  emit('update:show', false)
}
</script>

<template>
  <n-modal class="rt-modal-standard rt-form-modal" :show="show" preset="card" :mask-closable="false"
           :title="tr('导入单模板 JSON')"
           @update:show="v => { if (!v) close() }">
    <div v-if="prompt" class="prompt-import">
      <n-text depth="3" class="rt-fs12">
        {{ tr('目标：') }}{{ prompt.name }}（{{ prompt.id }}，v{{ getPromptVersion(prompt) }}{{ tr('）。 导入仅加载到草稿，需明确点击「保存」才会生效。') }}
      </n-text>

      <div class="prompt-import__file">
        <input ref="fileInput" type="file" accept=".json,application/json"
               class="prompt-import__hidden" :aria-label="tr('选择模板 JSON 文件')"
               @change="onFileChange" />
        <n-button size="small" @click="onPickFile">{{ tr('选择 JSON 文件') }}</n-button>
      </div>

      <n-input v-model:value="rawJson" @update:value="invalidateRead" type="textarea" :rows="10"
               :aria-label="tr('模板 JSON 内容')"
               :placeholder="tr('粘贴导出 JSON，需包含匹配的 &quot;id&quot;、&quot;version&quot; 和 &quot;text&quot; 字段')"
               class="rt-mono" />

      <n-alert v-if="errorText" type="error" :show-icon="true" class="rt-fs12">
        {{ errorText }}
      </n-alert>
    </div>
    <template v-if="prompt" #footer>
      <n-space justify="end">
        <n-button @click="close">{{ tr('取消') }}</n-button>
        <n-button type="primary" :disabled="!rawJson.trim()" @click="submit">
          {{ tr('加载到草稿') }}
        </n-button>
      </n-space>
    </template>
  </n-modal>
</template>

<style scoped>
.prompt-import { display: flex; flex-direction: column; gap: var(--rt-space-3); }
.prompt-import__hidden { display: none; }
</style>
