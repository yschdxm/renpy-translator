<script setup lang="ts">
import { tr } from '../i18n'
import PersistentConfirm from './PersistentConfirm.vue'
import { ref, watch } from 'vue'
import { NButton, useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import type { NameReviewPosition } from '../lib/nameReviewPositions'

interface Snapshot { positions: NameReviewPosition[] }
interface Event { event_id: number; created_at: string; action: string; before: Snapshot | null; after: Snapshot | null }
const props = defineProps<{
  row: { key: string; fingerprint: string; status: string; reason_codes?: string[] }
  pending: boolean; deep: boolean; disabled: boolean
}>()
const emit = defineEmits<{ restored: [] }>()
const events = ref<Event[] | null>(null)
const busy = ref(false)
const message = useMessage()
const labels: Record<string, string> = { bind: '关联', ordinary: '普通词', omitted: '省略', pronoun: '代词', deferred: '待核对' }
function summary(snapshot: Snapshot | null) {
  if (!snapshot) return tr('无位置决定')
  return snapshot.positions.map(p => {
    const role = p.id ? ' → #' + p.id : ''
    const target = p.target ? '「' + p.target + '」' : ''
    return p.source + tr('（第') + p.source_n + tr('处）') + labels[p.decision] + role + target
  }).join(' · ')
}
watch(() => props.row.fingerprint, () => { events.value = null })
async function toggle() {
  if (events.value) { events.value = null; return }
  const { key, fingerprint } = props.row
  busy.value = true
  try {
    const rows = await api.get<Event[]>('/api/current/names/review/history/' + key.replace('-', '/'))
    if (props.row.fingerprint === fingerprint) events.value = rows
  } catch (error) { toastError(message, error) }
  finally { busy.value = false }
}
async function undo(event: Event) {
  busy.value = true
  try {
    const { key, fingerprint } = props.row
    await api.post('/api/current/names/review/apply', { pending: props.pending, deep: props.deep,
      changes: [{ key, fingerprint, restore_event: event.event_id }] })
    toastOk(message, tr('已撤销上次位置决定，角色表译名保持不变'))
    emit('restored')
  } catch (error) { toastError(message, error) }
  finally { busy.value = false }
}
</script>

<template>
  <div class="history">
    <span v-if="row.reason_codes?.includes('legacy_coverage')">{{ tr('旧关联未覆盖所有提及，请核对是否有省略。') }}</span>
    <n-button size="tiny" :loading="busy" @click="toggle">{{ events ? tr('收起') : tr('查看') }}{{ tr('位置历史') }}</n-button>
    <template v-if="events">
      <span v-if="!events.length"> {{ tr('尚无位置记录') }}</span>
      <div class="events">
        <div v-for="(event, i) in events" :key="event.event_id">
          <small>{{ new Date(event.created_at).toLocaleString() }}</small> {{ summary(event.after) }}
          <PersistentConfirm v-if="!i && row.status !== 'ignored'" @positive-click="undo(event)">
            <template #trigger><n-button size="tiny" :disabled="disabled || busy">{{ tr('撤销上次决定') }}</n-button></template>
            {{ tr('将恢复为') }} {{ summary(event.before) }}{{ tr('。角色表译名保持不变。') }}
          </PersistentConfirm>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.history { margin: 6px 0; font-size: 13px; overflow-wrap: anywhere }
.events { max-height: 180px; overflow: auto; line-height: 2 }
.events small { opacity: .75; margin-right: 8px }
</style>
