<script setup lang="ts">
import { tr } from '../i18n'
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NModal, NSpace, NText, useMessage } from 'naive-ui'
import { api, toastError } from '../api/client'
import { useSessionStore } from '../stores/session'

interface Question {
  project: string
  target: string
  ticket: string
  items: { id: string; name: string; source: string; missing: string[] }[]
}
const pending = ref<Question>()
const busy = ref(false)
const session = useSessionStore()
const router = useRouter()
const message = useMessage()

function open(event: Event) {
  const next = (event as CustomEvent<Question>).detail
  if (next.project === session.currentProject && next.items?.length) pending.value = next
}

async function answer(choice: 'continue' | 'builtin' | 'cancel' | 'edit') {
  const question = pending.value
  if (!question || busy.value) return
  busy.value = true
  try {
    await api.post('/api/prompts/confirm-target', {
      ticket: question.ticket, project: question.project, choice: choice === 'edit' ? 'cancel' : choice,
    })
    if (question !== pending.value) return
    pending.value = undefined
    if (choice === 'edit') {
      const first = question.items[0]
      await router.push({ path: '/prompts', query: { template: first.id, scope: first.source } })
    } else if (choice !== 'cancel') {
      message.success(tr('已保存本项目的选择，请重新发起操作。'))
    }
  } catch (error) {
    if (question === pending.value) pending.value = undefined
    toastError(message, error)
  } finally {
    busy.value = false
  }
}

watch(() => session.currentProject, () => { pending.value = undefined })
onMounted(() => window.addEventListener('rt-prompt-confirm', open))
onUnmounted(() => window.removeEventListener('rt-prompt-confirm', open))
</script>

<template>
  <n-modal class="rt-modal-compact rt-confirm-modal" :show="!!pending" preset="card" :title="tr('核对旧提示词')" :closable="false"
           :mask-closable="false" :close-on-esc="!busy"
           @esc="answer('cancel')">
    <n-space v-if="pending" vertical>
      <div>「{{ pending.project }}{{ tr('」译成') }} <strong>{{ pending.target }}</strong>{{ tr('。以下模板缺少目标变量，沿用可能译成其他语言。') }}</div>
      <div v-for="item in pending.items" :key="item.id">
        <strong>{{ item.name }}</strong>（{{ item.source === 'project' ? tr('项目') : tr('全局') }}）
        <div><n-text depth="3">{{ tr('不会注入') }}{{ item.missing.map(k => k === 'target_language' ? tr('目标语言') : tr('语言规则')).join('、') }}</n-text></div>
      </div>
      <div>{{ tr('本次尚未发送请求。改用内置会在此项目保存内置模板副本，旧项目模板可从历史恢复。') }}</div>
    </n-space>
    <template v-if="pending" #footer>
      <n-space justify="end">
        <n-button :disabled="busy" @click="answer('cancel')">{{ tr('取消') }}</n-button>
        <n-button :disabled="busy" @click="answer('edit')">{{ tr('去编辑') }}</n-button>
        <n-button :disabled="busy" @click="answer('continue')">{{ tr('确认沿用') }}</n-button>
        <n-button type="primary" :disabled="busy" @click="answer('builtin')">{{ tr('改用内置') }}</n-button>
      </n-space>
    </template>
  </n-modal>
</template>
