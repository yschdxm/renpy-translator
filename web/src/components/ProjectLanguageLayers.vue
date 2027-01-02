<script setup lang="ts">
import { usePageActivation } from '../composables/pageActivation'
import { tr } from '../i18n'
/** 项目翻译层：迁移、归档、恢复全部先预览影响，再按摘要确认应用。 */
import { computed, onUnmounted, ref, watch } from 'vue'
import { NAlert, NButton, NModal, NTag, NText, useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'

interface LayerItem {
  tl_language: string
  is_active_layer: boolean
  total: number
  translated: number
  dialogue_count: number
  ui_count: number
}

interface ArchiveBatch {
  id: number
  target_language: string
  status: string
  digest?: string
  summary?: { archive_count?: number; archive_translated?: number }
  created_at?: string
  restored_at?: string
}

interface LayerAudit {
  db_summary?: {
    target_language?: string
    has_multiple_layers?: boolean
    layers?: LayerItem[]
  }
  disk_audit?: Record<string, unknown> | null
  archive_batches?: ArchiveBatch[]
}

const props = defineProps<{
  audit: LayerAudit | null
  targetLanguage: string
  project: string
  disabled?: boolean
}>()
const emit = defineEmits<{ changed: []; updated: [audit: LayerAudit] }>()
const message = useMessage()
const { isActive } = usePageActivation()

interface Metric { label: string; value: string | number }
interface Sample { kind: string; id: number; tl_language: string; original: string; is_translated: boolean }
interface Confirm {
  action: 'migrate' | 'archive' | 'restore'
  title: string
  metrics: Metric[]
  notes: string[]
  warnings: string[]
  samples: Sample[]
  digest: string
  canApply: boolean
  payload: Record<string, unknown>
  applyLabel: string
}

const busy = ref('')
const confirm = ref<Confirm | null>(null)
const applying = ref(false)
let sequence = 0

const db = computed(() => props.audit?.db_summary || {})
const layers = computed<LayerItem[]>(() => db.value.layers || [])
const target = computed(() => db.value.target_language || props.targetLanguage || 'chinese')
const batches = computed<ArchiveBatch[]>(() => props.audit?.archive_batches || [])
const hasInactiveTranslated = computed(() => layers.value.some(l => !l.is_active_layer && l.translated > 0))
const hasArchiveCandidates = computed(() => layers.value.some(l => !l.is_active_layer && l.total > 0))
const diskText = computed(() => {
  if (!props.audit?.disk_audit) return ''
  try { return JSON.stringify(props.audit.disk_audit, null, 2) } catch { return String(props.audit.disk_audit) }
})

watch(() => props.project, () => {
  sequence++
  busy.value = ''
  applying.value = false
  confirm.value = null
})
onUnmounted(() => { sequence++ })

function isCurrent(seq: number, project: string) {
  return seq === sequence && project === props.project
}

function closedConfirm() {
  if (!applying.value) confirm.value = null
}

async function checkDisk() {
  if (busy.value || props.disabled) return
  const seq = ++sequence
  const project = props.project
  busy.value = 'disk'
  try {
    const data = await api.get<LayerAudit>('/api/current/names/layers?include_disk=true')
    if (!isCurrent(seq, project)) return
    emit('updated', data)
    if (!data.disk_audit) message.info(tr('当前活动层目录暂不可核对'))
    else toastOk(message, tr('已完成磁盘翻译层核对'))
  } catch (e) {
    if (isCurrent(seq, project)) toastError(message, e)
  } finally {
    if (isCurrent(seq, project)) busy.value = ''
  }
}

async function previewMigrate(source: string) {
  if (busy.value || props.disabled) return
  const seq = ++sequence
  const project = props.project
  busy.value = `migrate:${source}`
  try {
    const pv = await api.post<{
      source_language: string; target_language: string; migratable_translated: number
      skipped_already_translated: number; unique_in_source_only: number; digest: string
    }>('/api/current/names/layers/migrate/preview', { source_language: source })
    if (!isCurrent(seq, project)) return
    const count = Number(pv.migratable_translated || 0)
    confirm.value = {
      action: 'migrate',
      title: `${tr('预览迁移：')}${pv.source_language} → ${pv.target_language}`,
      metrics: [
        { get label() { return tr('可安全迁入活动层的已译条目') }, value: count },
        { get label() { return tr('活动层已有译文（跳过）') }, value: Number(pv.skipped_already_translated || 0) },
        { get label() { return tr('仅来源层独有（只读保留）') }, value: Number(pv.unique_in_source_only || 0) },
      ],
      notes: ['只补入活动层的未译条目，不覆盖已有译文或人工绑定；来源层独有条目和原非目标层文件保持只读保留。'],
      warnings: [], samples: [], digest: pv.digest || '', canApply: count > 0 && !!pv.digest,
      payload: { source_language: pv.source_language || source, digest: pv.digest || '' },
      applyLabel: count > 0 ? `${tr('确认迁入 ')}${count}${tr(' 条')}` : tr('没有可迁入条目'),
    }
  } catch (e) {
    if (isCurrent(seq, project)) toastError(message, e)
  } finally {
    if (isCurrent(seq, project)) busy.value = ''
  }
}

async function previewArchive() {
  if (busy.value || props.disabled) return
  const seq = ++sequence
  const project = props.project
  busy.value = 'archive:preview'
  try {
    const pv = await api.post<{
      target_language: string; active_rows: number; unlocated_rows: number; archive_count: number
      archive_translated: number; archive_manual_or_bound: number
      by_layer?: Record<string, { dialogue?: number; ui?: number; translated?: number }>
      blocking_refs?: { table: string; batch_id?: number; row_ids?: number[]; reason?: string }[]
      conflicts?: string[]; can_apply?: boolean; digest: string; samples?: Sample[]
    }>('/api/current/names/layers/archive/preview', { target_language: target.value })
    if (!isCurrent(seq, project)) return
    const conflicts = [...(pv.conflicts || [])]
    for (const b of pv.blocking_refs || []) {
      if (b.reason) conflicts.push(`${b.table}${b.batch_id ? ' #' + b.batch_id : ''}：${b.reason}`)
    }
    const byLayer = Object.entries(pv.by_layer || {}).map(([name, st]) => ({
      label: `${tr('非活动层 ')}${name}`, value: `${Number(st.dialogue || 0) + Number(st.ui || 0)}${tr(' 条（对话 ')}${Number(st.dialogue || 0)} / UI ${Number(st.ui || 0)}${tr('，已译 ')}${Number(st.translated || 0)}）`,
    }))
    confirm.value = {
      action: 'archive',
      title: `${tr('预览归档非活动层 → 保留活动层 ')}${pv.target_language || target.value}`,
      metrics: [
        { get label() { return tr('活动层保留') }, value: Number(pv.active_rows || 0) },
        { get label() { return tr('待归档旧层条目') }, value: Number(pv.archive_count || 0) },
        { get label() { return tr('其中已译') }, value: Number(pv.archive_translated || 0) },
        { get label() { return tr('人工核对或已绑定') }, value: Number(pv.archive_manual_or_bound || 0) },
        { get label() { return tr('无法定位层（保留）') }, value: Number(pv.unlocated_rows || 0) },
        ...byLayer,
      ],
      notes: ['归档仅把已确认的非活动层旧行移出主表，并保存完整恢复快照；活动层不被改写，普通重扫不会执行归档。'],
      warnings: conflicts,
      samples: pv.samples || [], digest: pv.digest || '',
      canApply: Boolean(pv.can_apply) && Number(pv.archive_count || 0) > 0 && !!pv.digest,
      payload: { target_language: pv.target_language || target.value, digest: pv.digest || '' },
      applyLabel: `${tr('确认归档 ')}${Number(pv.archive_count || 0)}${tr(' 条')}`,
    }
  } catch (e) {
    if (isCurrent(seq, project)) toastError(message, e)
  } finally {
    if (isCurrent(seq, project)) busy.value = ''
  }
}

async function previewRestore(batch: ArchiveBatch) {
  if (busy.value || props.disabled) return
  const seq = ++sequence
  const project = props.project
  busy.value = `restore:${batch.id}`
  try {
    const pv = await api.post<{
      batch_id: number; target_language?: string; restore_count: number
      conflicts?: string[]; can_apply?: boolean; digest: string
      id_conflicts?: unknown[]; ref_conflicts?: unknown[]
    }>('/api/current/names/layers/restore/preview', { batch_id: batch.id })
    if (!isCurrent(seq, project)) return
    const conflicts = [...(pv.conflicts || [])]
    if (pv.id_conflicts?.length) conflicts.push(`${tr('主表 ID 被占用：')}${pv.id_conflicts.length}${tr(' 项')}`)
    if (pv.ref_conflicts?.length) conflicts.push(`${tr('关联记录冲突：')}${pv.ref_conflicts.length}${tr(' 项')}`)
    confirm.value = {
      action: 'restore',
      title: `${tr('预览恢复归档批次 #')}${pv.batch_id ?? batch.id}`,
      metrics: [
        { get label() { return tr('原样恢复条目') }, value: Number(pv.restore_count || 0) },
        { get label() { return tr('恢复目标层') }, value: pv.target_language || batch.target_language || tr('未记录') },
        { get label() { return tr('归档时间') }, value: batch.created_at || tr('未记录') },
      ],
      notes: ['恢复会按批次快照原样还原原 ID、模板、译文、人工确认及关联引用；不会覆盖后来新增的数据。'],
      warnings: conflicts, samples: [], digest: pv.digest || '',
      canApply: Boolean(pv.can_apply) && Number(pv.restore_count || 0) > 0 && !!pv.digest,
      payload: { batch_id: pv.batch_id ?? batch.id, digest: pv.digest || '' },
      applyLabel: `${tr('确认恢复 ')}${Number(pv.restore_count || 0)}${tr(' 条')}`,
    }
  } catch (e) {
    if (isCurrent(seq, project)) toastError(message, e)
  } finally {
    if (isCurrent(seq, project)) busy.value = ''
  }
}

async function applyPreview() {
  const current = confirm.value
  if (!current || !current.canApply || !current.digest || applying.value || busy.value) return
  const seq = ++sequence
  const project = props.project
  applying.value = true
  busy.value = `${current.action}:apply`
  try {
    if (current.action === 'migrate') {
      const res = await api.post<{ migrated: number; target_language?: string }>(
        '/api/current/names/layers/migrate/apply', current.payload)
      if (!isCurrent(seq, project)) return
      const targetLayer = res.target_language ? ` · ${tr('活动写入层')} ${res.target_language}` : ''
      toastOk(message, `${tr('已安全迁入 ')}${Number(res.migrated || 0)}${tr(' 条译文')}${targetLayer}`)
    } else if (current.action === 'archive') {
      const res = await api.post<{ batch_id: number; archived_count: number }>(
        '/api/current/names/layers/archive/apply', current.payload)
      if (!isCurrent(seq, project)) return
      toastOk(message, `${tr('已归档 ')}${Number(res.archived_count || 0)}${tr(' 条，批次 #')}${res.batch_id}${tr(' 可恢复')}`)
    } else {
      const res = await api.post<{ restored_count: number; batch_id: number }>(
        '/api/current/names/layers/restore/apply', current.payload)
      if (!isCurrent(seq, project)) return
      toastOk(message, `${tr('已从批次 #')}${res.batch_id}${tr(' 原样恢复 ')}${Number(res.restored_count || 0)}${tr(' 条')}`)
    }
    confirm.value = null
    emit('changed')
  } catch (e) {
    if (isCurrent(seq, project)) {
      toastError(message, e)
      const stale = Number((e as { status?: number })?.status) === 409
      confirm.value = null
      if (stale) message.warning(tr('状态已变化，请重新预览后再应用'))
      emit('changed')
    }
  } finally {
    if (isCurrent(seq, project)) {
      applying.value = false
      busy.value = ''
    }
  }
}
</script>

<template>
  <section class="layer-section" :aria-label="tr('翻译层管理')" data-testid="language-layers">
    <div class="section-head">
      <div>
        <h4>{{ tr('翻译层管理') }}</h4>
        <n-text depth="3" class="hint">{{ tr('活动层区分大小写。只读旧层可供审阅和迁移，非活动层可预演归档与恢复。') }}</n-text>
      </div>
      <div class="actions">
        <n-button size="tiny" :loading="busy === 'disk'" :disabled="!!busy || disabled" @click="checkDisk">{{ tr('核对磁盘层') }}</n-button>
        <n-button size="tiny" type="warning" secondary :disabled="!!busy || disabled || !hasArchiveCandidates" @click="previewArchive">{{ tr('预览归档非活动层') }}</n-button>
      </div>
    </div>

    <div v-if="layers.length" class="layer-list">
      <div v-for="ly in layers" :key="ly.tl_language" class="layer-row" :class="{ active: ly.is_active_layer }">
        <div class="layer-main">
          <n-tag size="small" :type="ly.is_active_layer ? 'success' : 'warning'">{{ ly.tl_language }}</n-tag>
          <span class="layer-role">{{ ly.is_active_layer ? tr('活动写入层') : tr('只读保留层') }}</span>
          <span class="muted">{{ tr('共') }} {{ ly.total }} {{ tr('条 · 对话') }} {{ ly.dialogue_count }} · UI {{ ly.ui_count }} {{ tr('· 已译') }} {{ ly.translated }}</span>
        </div>
        <n-button v-if="!ly.is_active_layer" size="tiny" type="primary" secondary
          :loading="busy === `migrate:${ly.tl_language}`" :disabled="!!busy || disabled || ly.translated <= 0"
          :title="ly.translated <= 0 ? tr('该层没有已译条目可迁移') : tr('先预览可安全迁入活动层的条目')"
          @click="previewMigrate(ly.tl_language)">{{ tr('预览迁移') }}</n-button>
      </div>
    </div>
    <n-alert v-else type="info" :show-icon="false" class="compact">{{ tr('暂无可统计的翻译层记录。') }}</n-alert>

    <n-alert v-if="db.has_multiple_layers && !hasInactiveTranslated" type="info" :show-icon="false" class="compact tip">
      {{ tr('检测到多个大小写不同的翻译层，但非活动层暂无可迁入的已译内容；仍可按需预览归档保留快照。') }}
    </n-alert>

    <details v-if="diskText" class="disk-audit">
      <summary>{{ tr('磁盘层核对结果') }}</summary>
      <pre>{{ diskText }}</pre>
    </details>

    <div class="archive-head">
      <span>{{ tr('归档批次') }}</span>
      <n-text depth="3" class="hint">{{ tr('每个批次都保留可核验的恢复快照。') }}</n-text>
    </div>
    <div v-if="batches.length" class="batch-list">
      <div v-for="b in batches" :key="b.id" class="batch-row">
        <div class="batch-main">
          <b>{{ tr('批次 #') }}{{ b.id }}</b>
          <n-tag size="tiny" :type="b.status === 'archived' ? 'warning' : 'success'">
            {{ b.status === 'archived' ? tr('已归档 · 可恢复') : b.status === 'restored' ? tr('已恢复') : b.status }}
          </n-tag>
          <span class="muted">{{ b.summary?.archive_count ?? '—' }} {{ tr('条 · 目标') }} {{ b.target_language }}</span>
        </div>
        <n-button v-if="b.status === 'archived'" size="tiny" type="primary" secondary
          :loading="busy === `restore:${b.id}`" :disabled="!!busy || disabled"
          @click="previewRestore(b)">{{ tr('预览恢复') }}</n-button>
        <n-text v-else depth="3" class="hint">{{ b.restored_at ? `${tr('恢复于 ')}${b.restored_at}` : tr('不可再次恢复') }}</n-text>
      </div>
    </div>
    <n-alert v-else type="info" :show-icon="false" class="compact">{{ tr('暂无归档批次。') }}</n-alert>

    <n-modal v-if="isActive" :show="!!confirm" preset="card" :title="confirm?.title" class="rt-modal-standard rt-confirm-modal preview-modal"
      :mask-closable="false" :closable="!applying" :close-on-esc="!applying"
      @update:show="v => { if (!v) closedConfirm() }">
      <div v-if="confirm" data-testid="layer-preview">
        <div class="metric-grid">
          <div v-for="m in confirm.metrics" :key="m.label" class="metric">
            <span>{{ m.label }}</span><b>{{ m.value }}</b>
          </div>
        </div>
        <p v-for="n in confirm.notes" :key="n" class="note">{{ tr(n) }}</p>
        <n-alert v-for="w in confirm.warnings" :key="w" type="error" :show-icon="false" class="feedback">{{ w }}</n-alert>
        <div v-if="confirm.samples.length" class="samples">
          <div class="samples-title">{{ tr('影响样例（前') }} {{ confirm.samples.length }} {{ tr('条）') }}</div>
          <div v-for="s in confirm.samples" :key="`${s.kind}-${s.id}`" class="sample">
            <n-tag size="tiny" :type="s.is_translated ? 'success' : 'default'">{{ s.tl_language }} · #{{ s.id }} · {{ s.is_translated ? tr('已译') : tr('未译') }}</n-tag>
            <span dir="auto">{{ s.original }}</span>
          </div>
        </div>
        <n-text v-if="!confirm.canApply" type="error" class="blocked">
          {{ confirm.warnings.length ? tr('存在冲突或没有可执行内容，当前不能应用。') : tr('没有可执行内容。') }}
        </n-text>
      </div>
      <template #footer>
        <div class="modal-actions">
          <n-button :disabled="applying" @click="closedConfirm">{{ tr('关闭') }}</n-button>
          <n-button type="primary" :loading="applying" :disabled="!confirm?.canApply || applying" @click="applyPreview">
            {{ confirm?.applyLabel || tr('确认应用') }}
          </n-button>
        </div>
      </template>
    </n-modal>
  </section>
</template>

<style scoped>
.layer-section { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.section-head, .archive-head, .layer-row, .batch-row, .batch-main, .layer-main { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.section-head { justify-content: space-between; align-items: flex-start; }
.section-head h4 { margin: 0; font-size: 14px; }
.hint { font-size: 12px; line-height: 1.5; }
.actions { display: flex; gap: 6px; flex-wrap: wrap; }
.layer-list, .batch-list { display: flex; flex-direction: column; gap: 6px; }
.layer-row, .batch-row { justify-content: space-between; padding: 8px 10px; border: 1px solid var(--rt-border); border-radius: 8px; background: var(--rt-bg-soft, transparent); }
.layer-row.active { border-color: var(--rt-success, #18a058); }
.layer-role { font-weight: 600; font-size: 13px; }
.muted { color: var(--rt-text3); font-size: 12px; }
.archive-head { margin-top: 4px; font-weight: 600; font-size: 13px; }
.disk-audit summary { cursor: pointer; font-size: 12px; color: var(--rt-text2); }
.disk-audit pre { max-height: 180px; overflow: auto; font-size: 11px; padding: 8px; border-radius: 6px; background: var(--rt-bg-soft, rgba(127,127,127,.08)); }
.metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px; margin-bottom: 12px; }
.metric { display: flex; flex-direction: column; gap: 3px; border: 1px solid var(--rt-border); border-radius: 8px; padding: 9px 11px; }
.metric span { font-size: 12px; color: var(--rt-text3); }
.metric b { font-size: 15px; overflow-wrap: anywhere; }
.note { margin: 6px 0; font-size: 12px; line-height: 1.65; color: var(--rt-text2); }
.feedback { margin-top: 7px; }
.samples { margin-top: 12px; border-top: 1px solid var(--rt-border); padding-top: 10px; }
.samples-title { font-weight: 600; font-size: 12px; margin-bottom: 6px; }
.sample { display: flex; flex-direction: column; gap: 4px; padding: 6px 0; border-bottom: 1px dashed var(--rt-border); font-size: 12px; overflow-wrap: anywhere; }
.blocked { display: block; margin-top: 10px; font-size: 12px; }
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; }
.compact { padding: 7px 10px; font-size: 12px; }
</style>
