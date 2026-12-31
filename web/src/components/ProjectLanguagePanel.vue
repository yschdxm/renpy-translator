<script setup lang="ts">
import { usePageActivation } from '../composables/pageActivation'
import { tr } from '../i18n'
import {
  projectDetectionComplete, projectDetectionSummary, projectLanguageConfidence, projectLanguageEvidence,
  projectLanguageLabel as languageLabel, projectLanguageName,
} from '../i18n/projectLanguage'
/** 项目语言面板：基础识别/模式设置与按范围纠错、翻译层管理。 */
import { computed, onUnmounted, ref, watch } from 'vue'
import {
  NAlert, NButton, NCard, NInput, NModal, NSelect, NSpin, NTag, NText, useMessage,
} from 'naive-ui'
import { RefreshOutline } from '@vicons/ionicons5'
import { api, toastError, toastOk } from '../api/client'
import { useSessionStore } from '../stores/session'
import { renderIcon } from './icons'
import ProjectLanguageLayers from './ProjectLanguageLayers.vue'

type SourceMode = 'auto' | 'locked' | 'und'
type ScopeType = 'project' | 'file' | 'scene' | 'row'

interface SupportedLanguage { code: string; name_zh: string; support_tier?: string }
interface TranslationTarget {
  locale: string
  layer: string
  directory: string
  rtl?: boolean
  needs_review?: boolean
  can_confirm?: boolean
}
interface DetectionProfile {
  language?: string
  confidence?: string
  script?: string
  sample_count?: number
  candidates?: unknown[]
  evidence?: unknown[]
  detector_version?: string
}
interface LanguageSettings {
  mode?: SourceMode
  project_language?: string
  ui_language?: string
  engine_ui_language?: string
  file_overrides?: Record<string, string>
  scene_overrides?: Record<string, string>
  row_overrides?: Record<string, string>
  profiles?: unknown[]
  detected?: {
    summary?: string
    detector_version?: string
    project?: DetectionProfile
    ui?: DetectionProfile
    engine_ui?: DetectionProfile
  }
  tl_target_language?: string
  target?: TranslationTarget
  supported_languages?: SupportedLanguage[]
}
interface LayerItem {
  tl_language: string; is_active_layer: boolean; total: number; translated: number
  dialogue_count: number; ui_count: number
}
interface ArchiveBatch {
  id: number; target_language: string; status: string
  summary?: { archive_count?: number; archive_translated?: number }
  restored_at?: string; created_at?: string
}
interface LayerAudit {
  db_summary?: { target_language?: string; has_multiple_layers?: boolean; layers?: LayerItem[] }
  disk_audit?: Record<string, unknown> | null
  archive_batches?: ArchiveBatch[]
}
interface ScopeProfile {
  override?: string; detected?: string; effective?: string; source?: string; mode?: string; revision?: number
}
interface ScopeItem extends ScopeProfile { key: string; total: number; dialogue: number; ui: number }
interface RowItem extends ScopeProfile {
  row_key: string; kind: 'dialogue' | 'ui'; id: number; file: string; line: number
  label: string; speaker: string; original: string
}
interface ScopeInventory {
  project?: ScopeProfile
  files?: ScopeItem[]
  scenes?: ScopeItem[]
  rows?: RowItem[]
}
interface LanguagePayload {
  scope_type: ScopeType
  scope_key: string
  mode: SourceMode
  language: string
  clear?: boolean
}
interface LanguagePreview {
  affected_rows?: number; added_auto?: number; removed_auto?: number
  historical_bound_impact?: number
  samples?: { key?: string; original?: string; before_lang?: string; after_lang?: string; before_source?: string; after_source?: string }[]
  digest?: string
}
interface LanguageConfirm {
  payload: LanguagePayload
  preview: LanguagePreview
}
interface FocusRow {
  contentType: 'dialogue' | 'ui'
  id: number
  original?: string
  file?: string
  line?: number
  label?: string
}

const props = defineProps<{ focusRow?: FocusRow; standalone?: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const session = useSessionStore()
const message = useMessage()
const { isActive } = usePageActivation()

const settings = ref<LanguageSettings | null>(null)
const layers = ref<LayerAudit | null>(null)
const loading = ref(false)
const loadError = ref('')
const busy = ref('')
const phase = ref('')
const advancedOpen = ref(false)
const scopeTab = ref<'file' | 'scene' | 'row'>('file')
const scopes = ref<ScopeInventory | null>(null)
const scopesLoading = ref(false)
const scopesError = ref('')
const scopeQuery = ref('')
const selectedFile = ref('')
const selectedScene = ref('')
const selectedRowKey = ref('')
const overrideChoice = ref('')
const confirm = ref<LanguageConfirm | null>(null)
const applying = ref(false)
let loadSeq = 0
let opSeq = 0
let scopeSeq = 0
let searchTimer: ReturnType<typeof setTimeout> | undefined

const activeMode = computed<SourceMode>(() => settings.value?.mode || 'auto')
const detected = computed(() => settings.value?.detected || {})
const detectedProject = computed<DetectionProfile>(() => detected.value.project || {})
const detectedCode = computed(() => detectedProject.value.language || 'und')
const effectiveLanguage = computed(() => {
  if (activeMode.value === 'und') return 'und'
  return settings.value?.project_language || 'und'
})
const supported = computed<SupportedLanguage[]>(() => settings.value?.supported_languages || [])
const languageOptions = computed(() => supported.value.map(l => ({
  label: languageLabel(l.code), value: l.code,
})))
const modeOptions: { key: SourceMode; label: string }[] = [
  { key: 'auto', get label() { return tr('自动识别') } },
  { key: 'locked', get label() { return tr('手动指定') } },
  { key: 'und', get label() { return tr('未知（保守）') } },
]

const modeMeta = computed(() => {
  if (activeMode.value === 'locked') return { get label() { return tr('手动指定') }, detail: `${tr('固定使用 ')}${languageLabel(effectiveLanguage.value)}` }
  if (activeMode.value === 'und') return { get label() { return tr('未知（保守安全）') }, detail: tr('不假定项目主语言，按通用安全基线保守识别') }
  return { get label() { return tr('自动识别') }, detail: `${tr('跟随离线识别结果： ')}${languageLabel(effectiveLanguage.value)}` }
})
const confidenceLabel = computed(() => projectLanguageConfidence(detectedProject.value.confidence))

function asDisplayValue(value: unknown): string {
  if (value == null || value === '') return ''
  if (typeof value === 'string') return projectLanguageEvidence(value)
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (typeof value === 'object') {
    const v = value as Record<string, unknown>
    if (v.lang || v.language) {
      const code = String(v.lang || v.language)
      const score = v.score ?? v.confidence
      return `${languageLabel(code)}${score != null ? ` · ${String(score)}` : ''}`
    }
    try { return JSON.stringify(value) } catch { return String(value) }
  }
  return String(value)
}

const evidenceItems = computed(() => {
  const project = detectedProject.value
  const raw = [...(project.evidence || []), ...(project.candidates || [])]
    .map(asDisplayValue).filter(Boolean)
  return Array.from(new Set(raw))
})

const activeLayer = computed<LayerItem | undefined>(() => (layers.value?.db_summary?.layers || []).find(l => l.is_active_layer))
const writeLayer = computed(() => settings.value?.tl_target_language || '')
const targetInfo = computed<TranslationTarget | null>(() => settings.value?.target || null)
const targetDisplayName = computed(() => {
  const t = targetInfo.value
  if (!t) return tr('简体中文（内置提示词）')
  return t.locale ? projectLanguageName(t.locale) : tr('待核对')
})
const legacyTargets = ref<TranslationTarget[]>([])
const legacyOptions = computed(() => legacyTargets.value.map(t => ({
  value: t.locale, label: projectLanguageName(t.locale),
})))
const legacyChoice = ref<string | null>(null)
const legacyBusy = ref(false)
async function legacyTarget(commit = false) {
  const project = session.currentProject
  if (legacyBusy.value || !project || !targetInfo.value?.can_confirm) return
  legacyBusy.value = true
  try {
    if (!commit) {
      const result = await api.get<{ targets: TranslationTarget[] }>('/api/projects/translation-targets')
      if (project === session.currentProject) legacyTargets.value = result.targets
    } else if (legacyChoice.value) {
      await api.post('/api/current/names/language/confirm-target', {
        project, layer: writeLayer.value, locale: legacyChoice.value,
      })
      if (project === session.currentProject) await loadAll()
    }
  } catch (err) {
    if (project === session.currentProject) toastError(message, err)
  } finally { legacyBusy.value = false }
}
watch(() => session.currentProject, () => {
  legacyChoice.value = null
  legacyTargets.value = []
})
const writeLayerStats = computed(() => {
  const ly = activeLayer.value
  if (!ly) return writeLayer.value ? tr('活动层统计暂不可用') : tr('尚未读取到写入层')
  return `${tr('共 ')}${ly.total}${tr(' 条 · 对话 ')}${ly.dialogue_count} · UI ${ly.ui_count}${tr(' · 已译 ')}${ly.translated}`
})
const scopeSourceLabels: Record<string, string> = {
  row_override: '单行人工纠正', file_override: '文件人工纠正', scene_override: '场景人工纠正',
  project_locked: '项目手动锁定', project_und: '项目未知（保守识别）',
  local_script_switch: '局部文字/语言识别', engine_common_ui: '引擎公共 UI',
  auto_scene_profile: '场景自动识别', auto_file_profile: '文件自动识别',
  project_hint: '项目主语言提示', project_setting: '项目设置', project_inherited: '继承项目设置',
  scope_und: '该范围保守设为未知', und: '未确定', manual_override: '人工覆盖', auto_detected: '自动识别',
}
function sourceLabel(source?: string) {
  if (!source) return tr('继承项目设置')
  const key = scopeSourceLabels[source]
  return typeof key === 'string' ? tr(key) : source
}

const focusRowKey = computed(() => props.focusRow ? `${props.focusRow.contentType}-${props.focusRow.id}` : '')
const fileOptions = computed(() => (scopes.value?.files || []).map(f => ({
  label: `${f.key} · ${f.total}${tr(' 行')}`, value: f.key,
})))
const sceneOptions = computed(() => (scopes.value?.scenes || []).map(s => ({
  label: `${s.key} · ${s.total}${tr(' 行')}`, value: s.key,
})))
const visibleRows = computed<RowItem[]>(() => {
  const rows = scopes.value?.rows || []
  if (!props.focusRow) return rows
  const existing = rows.find(r => r.row_key === focusRowKey.value)
  if (existing) return [existing]
  return [{
    row_key: focusRowKey.value, kind: props.focusRow.contentType, id: props.focusRow.id,
    file: props.focusRow.file || '', line: props.focusRow.line || 0, label: props.focusRow.label || '',
    speaker: '', original: props.focusRow.original || '', effective: '', source: '', override: '',
  }]
})
const focusedItem = computed<RowItem | undefined>(() => props.focusRow ? visibleRows.value[0] : undefined)
const selectedItem = computed<ScopeItem | RowItem | undefined>(() => {
  if (scopeTab.value === 'file') return (scopes.value?.files || []).find(f => f.key === selectedFile.value)
  if (scopeTab.value === 'scene') return (scopes.value?.scenes || []).find(s => s.key === selectedScene.value)
  if (props.focusRow) return visibleRows.value[0]
  return visibleRows.value.find(r => r.row_key === selectedRowKey.value)
})
const selectedItemKey = computed(() => {
  const item = selectedItem.value
  if (!item) return ''
  return 'row_key' in item ? item.row_key : item.key
})
const overrideValue = computed(() => selectedItem.value?.override || '')
const hasManualOverride = computed(() => Boolean(overrideValue.value))
const selectedDetected = computed(() => {
  const item = selectedItem.value
  if (!item) return detectedCode.value
  if (item.detected && item.detected !== 'und') return item.detected
  if (scopeTab.value === 'row' && !item.override && item.effective) return item.effective
  return detectedCode.value
})

watch(() => session.currentProject, () => {
  loadSeq++; opSeq++; scopeSeq++
  clearTimeout(searchTimer)
  settings.value = null
  layers.value = null
  scopes.value = null
  scopesError.value = ''
  confirm.value = null
  busy.value = ''
  applying.value = false
  loading.value = false
  detectedReset()
  if (session.currentProject) void loadAll()
}, { immediate: true })

function detectedReset() {
  scopeTab.value = props.focusRow ? 'row' : 'file'
  scopeQuery.value = ''
  selectedFile.value = ''
  selectedScene.value = ''
  selectedRowKey.value = ''
  overrideChoice.value = ''
}

onUnmounted(() => {
  loadSeq++; opSeq++; scopeSeq++
  clearTimeout(searchTimer)
})

async function loadAll(staleOk = false) {
  const project = session.currentProject
  if (!project) return
  const seq = ++loadSeq
  loading.value = true
  loadError.value = ''
  const [langRes, layerRes] = await Promise.allSettled([
    api.get<LanguageSettings>('/api/current/names/language'),
    api.get<LayerAudit>('/api/current/names/layers'),
  ])
  if (seq !== loadSeq || session.currentProject !== project) return
  if (langRes.status === 'fulfilled' && langRes.value && typeof langRes.value === 'object') {
    settings.value = langRes.value
  } else if (!settings.value) loadError.value = '项目语言信息暂时不可用'
  if (layerRes.status === 'fulfilled' && layerRes.value && typeof layerRes.value === 'object') {
    layers.value = layerRes.value
  }
  if (!staleOk && langRes.status === 'rejected' && layerRes.status === 'rejected') {
    toastError(message, langRes.reason)
  }
  loading.value = false
}

async function refreshPanel() {
  if (busy.value || loading.value) return
  await loadAll()
  if (advancedOpen.value) await loadScopes(props.focusRow ? focusRowKey.value : undefined)
}

async function reidentify() {
  if (busy.value || props.focusRow) return
  const project = session.currentProject
  if (!project) return
  const seq = ++opSeq
  busy.value = 'detect'
  phase.value = '正在识别原文语言…'
  let success = ''
  try {
    const res = await api.post<{ changed?: boolean; status?: string; issues?: { message?: string }[] }>(
      '/api/current/names/language/detect', { save: true })
    if (seq !== opSeq || session.currentProject !== project) return
    if (res.status === 'no_corpus') {
      message.info(tr('暂无可用于识别的原文'))
      return
    }
    const locked = activeMode.value === 'locked'
    phase.value = '正在刷新语言设置…'
    await loadAll(true)
    if (seq !== opSeq || session.currentProject !== project) return
    if (advancedOpen.value) await loadScopes(props.focusRow ? focusRowKey.value : undefined)
    if (seq !== opSeq || session.currentProject !== project) return
    if (res.changed) emit('changed')
    success = projectDetectionComplete(!!res.changed, locked)
  } catch (e) {
    if (seq === opSeq && session.currentProject === project) toastError(message, e)
  } finally {
    if (seq === opSeq && session.currentProject === project) {
      busy.value = ''
      phase.value = ''
      if (success) toastOk(message, success)
    }
  }
}

function projectPayload(mode: SourceMode): LanguagePayload {
  let language = 'und'
  if (mode === 'locked') {
    language = detectedCode.value !== 'und' ? detectedCode.value
      : (settings.value?.project_language && settings.value.project_language !== 'und' ? settings.value.project_language : 'en')
  } else if (mode === 'auto') {
    language = detectedCode.value !== 'und' ? detectedCode.value
      : (settings.value?.project_language || 'und')
  }
  return { scope_type: 'project', scope_key: '', mode, language }
}

function previewTitle(payload: LanguagePayload) {
  if (payload.scope_type === 'project') {
    if (payload.mode === 'und') return tr('切换为未知（保守安全识别）')
    if (payload.mode === 'auto') return tr('切换为自动识别原文语言')
    return `${tr('手动指定项目原文语言为 ')}${languageLabel(payload.language)}`
  }
  const scope = payload.scope_type === 'file' ? tr('文件') : payload.scope_type === 'scene' ? tr('场景') : tr('单行')
  if (payload.clear || payload.mode === 'auto') return `${tr('清除')}${scope}「${payload.scope_key}${tr('」的人工覆盖并恢复继承')}`
  return `${tr('手动纠正')}${scope}「${payload.scope_key}${tr('」的原文语言为 ')}${languageLabel(payload.language)}`
}

async function previewLanguage(payload: LanguagePayload) {
  if (busy.value) return
  const project = session.currentProject
  if (!project) return
  const seq = ++opSeq
  busy.value = `preview:${payload.scope_type}`
  try {
    const pv = await api.post<LanguagePreview>('/api/current/names/language/preview', payload)
    if (seq !== opSeq || session.currentProject !== project) return
    confirm.value = { payload, preview: pv || {} }
  } catch (e) {
    if (seq === opSeq && session.currentProject === project) toastError(message, e)
  } finally {
    if (seq === opSeq && session.currentProject === project) busy.value = ''
  }
}

function requestProjectMode(mode: SourceMode) {
  if (busy.value || props.focusRow || mode === activeMode.value) return
  void previewLanguage(projectPayload(mode))
}

function requestProjectLanguage(code: string) {
  if (busy.value || !code) return
  void previewLanguage({ scope_type: 'project', scope_key: '', mode: 'locked', language: code })
}

function closePreview() {
  if (!applying.value) confirm.value = null
}

async function applyLanguage() {
  const current = confirm.value
  const digest = current?.preview.digest || ''
  if (!current || !digest || applying.value || busy.value) return
  const project = session.currentProject
  const seq = ++opSeq
  applying.value = true
  busy.value = 'language:apply'
  try {
    await api.post('/api/current/names/language/apply', { ...current.payload, digest })
    if (seq !== opSeq || session.currentProject !== project) return
    const affected = Number(current.preview.affected_rows || 0)
    confirm.value = null
    const impact = affected ? ` · ${tr('影响')} ${affected} ${tr('行')}` : ''
    toastOk(message, tr('语言设置已应用') + impact)
    await loadAll(true)
    if (seq === opSeq && session.currentProject === project) {
      if (advancedOpen.value) await loadScopes(props.focusRow ? focusRowKey.value : undefined)
      emit('changed')
    }
  } catch (e) {
    if (seq === opSeq && session.currentProject === project) {
      toastError(message, e)
      const stale = Number((e as { status?: number })?.status) === 409
      confirm.value = null
      if (stale) message.warning(tr('配置或项目状态已变化，请重新预览后再应用'))
      await loadAll(true)
      if (advancedOpen.value) await loadScopes(props.focusRow ? focusRowKey.value : undefined)
      emit('changed')
    }
  } finally {
    if (seq === opSeq && session.currentProject === project) {
      applying.value = false
      busy.value = ''
    }
  }
}

async function loadScopes(exactRowKey?: string) {
  const project = session.currentProject
  if (!project) return
  const tab = scopeTab.value
  const keyword = scopeQuery.value.trim()
  if (tab === 'row' && !exactRowKey && !keyword && !props.focusRow) return
  const seq = ++scopeSeq
  scopesLoading.value = true
  scopesError.value = ''
  try {
    const params = new URLSearchParams()
    if (exactRowKey) params.set('row_key', exactRowKey)
    else if (tab === 'row' && keyword) {
      params.set('q', keyword)
      params.set('kind', props.focusRow?.contentType || '')
      params.set('limit', '60')
    }
    const suffix = params.toString() ? `?${params}` : ''
    const data = await api.get<ScopeInventory>(`/api/current/names/language/scopes${suffix}`)
    if (seq !== scopeSeq || session.currentProject !== project) return
    scopes.value = data || {}
    if (!selectedFile.value || !(scopes.value.files || []).some(f => f.key === selectedFile.value)) {
      selectedFile.value = scopes.value.files?.[0]?.key || ''
    }
    if (!selectedScene.value || !(scopes.value.scenes || []).some(s => s.key === selectedScene.value)) {
      selectedScene.value = scopes.value.scenes?.[0]?.key || ''
    }
    if (scopeTab.value === 'row' && !props.focusRow) {
      const rows = scopes.value.rows || []
      if (!rows.some(r => r.row_key === selectedRowKey.value)) selectedRowKey.value = rows[0]?.row_key || ''
    }
  } catch (e) {
    if (seq === scopeSeq && session.currentProject === project) {
      scopesError.value = '范围清单暂时不可用'
    }
  } finally {
    if (seq === scopeSeq && session.currentProject === project) scopesLoading.value = false
  }
}

watch(advancedOpen, open => {
  if (open && !scopes.value) void loadScopes(props.focusRow && scopeTab.value === 'row' ? focusRowKey.value : undefined)
})

watch(() => props.focusRow, (focus, previous) => {
  if (!focus) return
  const changed = !previous || previous.contentType !== focus.contentType || previous.id !== focus.id
  scopeTab.value = 'row'
  advancedOpen.value = true
  overrideChoice.value = ''
  if (changed) {
    scopes.value = null
    void loadScopes(focusRowKey.value)
  }
}, { immediate: true })

watch(scopeTab, tab => {
  overrideChoice.value = overrideValue.value
  if (tab === 'row' && props.focusRow) void loadScopes(focusRowKey.value)
  else if (tab === 'row' && scopeQuery.value.trim()) void loadScopes()
  else if (!scopes.value) void loadScopes()
})

watch([selectedItemKey, () => selectedItem.value?.override], ([, override]) => {
  overrideChoice.value = override || ''
}, { immediate: true })

watch(scopeQuery, value => {
  if (scopeTab.value !== 'row' || props.focusRow) return
  clearTimeout(searchTimer)
  if (!value.trim()) {
    scopeSeq++
    scopesLoading.value = false
    if (scopes.value) scopes.value = { ...scopes.value, rows: [] }
    selectedRowKey.value = ''
    return
  }
  searchTimer = setTimeout(() => { void loadScopes() }, 280)
})

function switchScopeTab(tab: 'file' | 'scene' | 'row') {
  if (busy.value || scopeTab.value === tab) return
  scopeTab.value = tab
}

function searchRowsNow() {
  if (scopeTab.value !== 'row' || props.focusRow) return
  clearTimeout(searchTimer)
  if (scopeQuery.value.trim()) void loadScopes()
}

function chooseManualScope() {
  const item = selectedItem.value
  if (!item || !overrideChoice.value || busy.value) return
  const key = 'row_key' in item ? item.row_key : item.key
  const payload: LanguagePayload = {
    scope_type: scopeTab.value, scope_key: key, mode: 'locked', language: overrideChoice.value,
  }
  void previewLanguage(payload)
}

function clearScope() {
  const item = selectedItem.value
  if (!item || !hasManualOverride.value || busy.value) return
  const key = 'row_key' in item ? item.row_key : item.key
  void previewLanguage({ scope_type: scopeTab.value, scope_key: key, mode: 'auto', language: 'und', clear: true })
}

async function onLayersChanged() {
  await loadAll(true)
  emit('changed')
}

async function openAdvanced() {
  advancedOpen.value = !advancedOpen.value
}

defineExpose({ refresh: refreshPanel, loading, busy })
</script>

<template>
  <n-card size="small" class="language-panel" data-testid="project-language-panel">
    <template #header>
      <div class="panel-title">
        <span>{{ focusRow ? tr('本行语言详情与纠正') : tr('项目语言与翻译层') }}</span>
        <n-tag v-if="settings" size="tiny" :type="activeMode === 'locked' ? 'success' : activeMode === 'und' ? 'warning' : 'info'">
          {{ modeMeta.label }}
        </n-tag>
      </div>
    </template>
    <template v-if="!standalone" #header-extra>
      <n-button size="tiny" quaternary :loading="loading" :render-icon="renderIcon(RefreshOutline)"
        :disabled="!!busy || loading" :title="tr('刷新语言设置')" @click="refreshPanel" />
    </template>

    <div v-if="loading && !settings" class="loading-line" role="status"><n-spin size="small" /> {{ tr('正在读取语言设置与写入层…') }}</div>
    <n-alert v-else-if="loadError && !settings" type="warning" :show-icon="false">{{ tr(loadError) }}</n-alert>

    <template v-if="settings">
      <div class="facts-grid">
        <section class="fact" data-testid="language-detected">
          <span class="fact-label">{{ tr('识别语言') }}</span>
          <b class="fact-value">{{ languageLabel(detectedCode) }}</b>
          <div class="fact-tags">
            <n-tag size="tiny" :type="detectedCode === 'und' ? 'warning' : 'info'">{{ confidenceLabel }}</n-tag>
            <n-tag v-if="detectedProject.script" size="tiny">{{ detectedProject.script }}</n-tag>
          </div>
          <n-text depth="3" class="fact-note">{{ projectDetectionSummary(detected) }}</n-text>
        </section>

        <section class="fact" data-testid="language-mode">
          <span class="fact-label">{{ tr('实际生效模式') }}</span>
          <b class="fact-value">{{ modeMeta.label }}</b>
          <n-tag size="tiny" :type="activeMode === 'und' ? 'warning' : 'default'">{{ activeMode }}</n-tag>
          <n-text depth="3" class="fact-note">{{ modeMeta.detail }}</n-text>
        </section>

        <section class="fact" data-testid="language-write-layer">
          <span class="fact-label">{{ tr('活动写入层') }}</span>
          <b class="fact-value" :class="{ 'rt-mono': writeLayer }" dir="auto">{{ writeLayer || tr('未指定') }}</b>
          <div class="fact-tags">
            <n-tag size="tiny" type="success" v-if="writeLayer">{{ tr('只写活动层') }}</n-tag>
            <n-tag size="tiny" v-if="targetInfo?.directory">{{ tr('目录') }} {{ targetInfo.directory }}</n-tag>
          </div>
          <n-text depth="3" class="fact-note">{{ writeLayerStats }}</n-text>
        </section>

        <section class="fact" data-testid="language-target">
          <span class="fact-label">{{ tr('译文语言') }}</span>
          <b class="fact-value">{{ targetDisplayName }}</b>
          <template v-if="targetInfo?.needs_review">
            <n-text type="warning">{{ tr('核对旧译本的实际语言。确认后固定，不转换现有译文。') }}</n-text>
            <template v-if="targetInfo.can_confirm">
              <n-select v-if="legacyOptions.length" v-model:value="legacyChoice" filterable
                        :options="legacyOptions" :placeholder="tr('选择旧译本语言')" :disabled="legacyBusy" />
              <n-button size="small" :loading="legacyBusy"
                        :disabled="!!legacyOptions.length && !legacyChoice"
                        @click="legacyTarget(!!legacyOptions.length)">
                {{ legacyOptions.length ? tr('确认并固定') : tr('核对旧译本') }}
              </n-button>
            </template>
            <n-text v-else>{{ tr('目录与脚本标识不一致，请检查项目备份。') }}</n-text>
          </template>
          <div v-else class="fact-tags">
            <n-tag size="tiny" type="primary">{{ targetInfo ? tr('只读 · 建项固定') : tr('翻译目标') }}</n-tag>
            <n-tag v-if="targetInfo" size="tiny">{{ targetInfo.locale || tr('待核对') }}</n-tag>
            <n-tag v-if="targetInfo?.rtl" size="tiny" type="warning">RTL</n-tag>
          </div>
          <n-text depth="3" class="fact-note">
            <template v-if="targetInfo">
              {{ tr('请确保自定义提示词与项目翻译目标一致。') }}
            </template>
            <template v-else>
              {{ tr('使用自定义提示词时，以提示词指定的目标语言为准。') }}
            </template>
          </n-text>
        </section>
      </div>

      <section class="evidence" data-testid="language-evidence" :aria-label="tr('识别证据')">
        <div class="section-caption">{{ tr('识别证据') }}</div>
        <div v-if="evidenceItems.length" class="evidence-list">
          <n-tag v-for="item in evidenceItems" :key="item" class="evidence-item" size="small" :bordered="false" type="default">{{ item }}</n-tag>
        </div>
        <n-text v-else depth="3" class="fact-note">{{ tr('暂无详细证据条目，可在重新识别后查看离线脚本与词汇依据。') }}</n-text>
      </section>

      <section class="basic-settings" :aria-label="tr('原文语言模式设置')">
        <div class="section-caption">{{ tr('原文语言模式') }}</div>
        <div class="mode-controls">
          <div class="mode-buttons" role="group" :aria-label="tr('原文语言模式')">
            <n-button v-for="m in modeOptions" :key="m.key" size="small" :type="activeMode === m.key ? 'primary' : 'default'"
              :disabled="!!busy || !!focusRow" :aria-pressed="activeMode === m.key"
              @click="requestProjectMode(m.key)">{{ m.label }}</n-button>
          </div>
          <n-select v-if="activeMode === 'locked'" size="small" filterable class="language-select"
            data-testid="project-language-select" :value="effectiveLanguage" :options="languageOptions"
            :disabled="!!busy || !!focusRow" :placeholder="tr('选择原文语言')"
            @update:value="requestProjectLanguage" />
          <n-button v-if="!focusRow" size="small" type="primary" secondary :loading="busy === 'detect'"
            :disabled="!!busy" data-testid="reidentify-language" @click="reidentify">
            {{ tr(phase || '重新识别语言') }}
          </n-button>
        </div>
        <n-text depth="3" class="fact-note">
          {{ tr('重新识别只更新离线检测结果与证据，已手动锁定的语言和人工覆盖会保留；模式或语言变更前均先预览影响。') }}
        </n-text>
      </section>

      <div v-if="!focusRow" class="advanced-toggle">
        <n-button size="small" quaternary :aria-expanded="advancedOpen" data-testid="toggle-language-advanced" @click="openAdvanced">
          {{ advancedOpen ? tr('收起高级设置') : tr('高级：按范围纠正与翻译层管理') }}
        </n-button>
      </div>

      <div v-if="advancedOpen || focusRow" class="advanced" data-testid="language-advanced">
        <section class="scope-section" :aria-label="tr('按范围纠正源语言')">
          <div class="scope-head">
            <div>
              <h4>{{ tr('按范围纠正源语言') }}</h4>
              <n-text depth="3" class="hint">{{ tr('单行优先于文件/场景人工覆盖，再继承项目设置或局部自动识别。') }}</n-text>
            </div>
            <div v-if="!focusRow" class="scope-tabs" role="tablist" :aria-label="tr('纠正范围')">
              <n-button size="tiny" :type="scopeTab === 'file' ? 'primary' : 'default'" :disabled="!!busy" @click="switchScopeTab('file')">{{ tr('按文件') }}</n-button>
              <n-button size="tiny" :type="scopeTab === 'scene' ? 'primary' : 'default'" :disabled="!!busy" @click="switchScopeTab('scene')">{{ tr('按场景') }}</n-button>
              <n-button size="tiny" :type="scopeTab === 'row' ? 'primary' : 'default'" :disabled="!!busy" @click="switchScopeTab('row')">{{ tr('按单行') }}</n-button>
            </div>
          </div>

          <div v-if="scopesError" class="scope-error">
            <n-alert type="warning" :show-icon="false">{{ tr(scopesError) }}</n-alert>
            <n-button size="tiny" @click="loadScopes(focusRow ? focusRowKey : undefined)">{{ tr('重试') }}</n-button>
          </div>

          <template v-if="focusRow">
            <div class="focus-row" data-testid="focused-language-row">
              <div class="row-meta">
                <n-tag size="tiny" type="info">{{ focusRow.contentType === 'dialogue' ? tr('对话') : tr('UI 字符串') }}</n-tag>
                <b>#{{ focusRow.id }}</b>
                <span v-if="focusedItem?.file || focusRow.file">{{ focusedItem?.file || focusRow.file }}</span>
                <span v-if="focusedItem?.line || focusRow.line">{{ tr('第') }} {{ focusedItem?.line || focusRow.line }} {{ tr('行') }}</span>
              </div>
              <div class="row-original" dir="auto">{{ focusedItem?.original || focusRow.original || tr('（原文暂不可用）') }}</div>
            </div>
          </template>

          <template v-else>
            <div v-if="scopeTab === 'file'" class="scope-picker">
              <span>{{ tr('选择文件') }}</span>
              <n-select size="small" filterable :loading="scopesLoading" :options="fileOptions" :value="selectedFile || null"
                :placeholder="tr('选择要纠正的源文件')" :disabled="!!busy" @update:value="v => selectedFile = v || ''" />
            </div>
            <div v-else-if="scopeTab === 'scene'" class="scope-picker">
              <span>{{ tr('选择场景标签') }}</span>
              <n-select size="small" filterable :loading="scopesLoading" :options="sceneOptions" :value="selectedScene || null"
                :placeholder="tr('选择要纠正的场景')" :disabled="!!busy" @update:value="v => selectedScene = v || ''" />
            </div>
            <div v-else class="row-search">
              <n-input v-model:value="scopeQuery" size="small" clearable :placeholder="tr('搜索原文、文件名、场景或行号')"
                :disabled="!!busy" data-testid="language-row-search" @keyup.enter="searchRowsNow" />
              <n-button size="small" :loading="scopesLoading" :disabled="!!busy || !scopeQuery.trim()" @click="searchRowsNow">{{ tr('搜索') }}</n-button>
            </div>
            <div v-if="scopeTab === 'row' && visibleRows.length" class="row-results" role="listbox" :aria-label="tr('匹配的单行')">
              <button v-for="r in visibleRows" :key="r.row_key" type="button" role="option"
                class="row-option" :class="{ selected: r.row_key === selectedRowKey }" :aria-selected="r.row_key === selectedRowKey"
                :disabled="!!busy" @click="selectedRowKey = r.row_key">
                <span class="row-option-head">
                  <n-tag size="tiny">{{ r.kind === 'dialogue' ? tr('对话') : 'UI' }} #{{ r.id }}</n-tag>
                  <span>{{ r.file }}<template v-if="r.line"> {{ tr('· 第') }} {{ r.line }} {{ tr('行') }}</template></span>
                  <span v-if="r.speaker" class="row-speaker">{{ r.speaker }}</span>
                </span>
                <span class="row-option-text" dir="auto">{{ r.original }}</span>
              </button>
            </div>
            <n-text v-else-if="scopeTab === 'row' && !scopesLoading && scopeQuery.trim()" depth="3" class="fact-note">{{ tr('没有匹配的文本行。') }}</n-text>
            <n-text v-else-if="scopeTab === 'row' && !scopesLoading" depth="3" class="fact-note">{{ tr('输入原文、文件或行号搜索要纠正的单行。') }}</n-text>
          </template>

          <div v-if="selectedItem" class="scope-state" data-testid="selected-scope-state">
            <div class="state-item"><span>{{ tr('人工覆盖') }}</span><b :class="{ warning: !hasManualOverride }">{{ hasManualOverride ? languageLabel(overrideValue) : tr('无（继承）') }}</b></div>
            <div class="state-item"><span>{{ tr('自动检测') }}</span><b>{{ languageLabel(selectedDetected) }}</b></div>
            <div class="state-item"><span>{{ tr('当前生效') }}</span><b class="primary">{{ languageLabel(selectedItem.effective || effectiveLanguage) }}</b></div>
            <div class="state-item"><span>{{ tr('生效来源') }}</span><b>{{ sourceLabel(selectedItem.source) }}</b></div>
          </div>
          <n-text v-else-if="!scopesLoading && scopes && !scopesError" depth="3" class="fact-note">
            {{ tr('当前范围没有可选择项。') }}
          </n-text>

          <div v-if="selectedItem" class="scope-actions">
            <n-select size="small" filterable class="language-select" :value="overrideChoice || null"
              :options="languageOptions" :disabled="!!busy" :placeholder="tr('选择手动纠正语言')"
              data-testid="scope-language-select" @update:value="v => overrideChoice = v || ''" />
            <n-button size="small" type="primary" :loading="busy === `preview:${scopeTab}`"
              :disabled="!!busy || !overrideChoice || overrideChoice === overrideValue"
              data-testid="preview-scope-override" @click="chooseManualScope">{{ tr('预览手动纠正') }}</n-button>
            <n-button size="small" :disabled="!!busy || !hasManualOverride" data-testid="preview-scope-clear"
              @click="clearScope">{{ tr('预览清除覆盖') }}</n-button>
          </div>
        </section>

        <div v-if="!focusRow" class="advanced-divider"></div>
        <project-language-layers v-if="!focusRow" :audit="layers" :target-language="writeLayer"
          :project="session.currentProject || ''" :disabled="!!busy" @changed="onLayersChanged"
          @updated="value => layers = value" />
      </div>
    </template>

    <n-modal v-if="isActive" :show="!!confirm" class="rt-modal-standard rt-confirm-modal" preset="card" :title="confirm ? previewTitle(confirm.payload) : undefined"
      :mask-closable="false" :closable="!applying" :close-on-esc="!applying" @update:show="v => { if (!v) closePreview() }">
      <div v-if="confirm" data-testid="language-preview">
        <n-alert type="warning" :show-icon="false" class="preview-lead">
          {{ tr('以下为变更影响预览。确认后才会应用，且应用时会校验本次预览摘要。') }}
        </n-alert>
        <div class="preview-metrics">
          <div><span>{{ tr('预计影响行数') }}</span><b>{{ Number(confirm.preview.affected_rows || 0) }}</b></div>
          <div><span>{{ tr('新增自动匹配') }}</span><b>{{ Number(confirm.preview.added_auto || 0) }}</b></div>
          <div><span>{{ tr('撤回自动匹配') }}</span><b>{{ Number(confirm.preview.removed_auto || 0) }}</b></div>
          <div><span>{{ tr('已有历史译文绑定') }}</span><b>{{ Number(confirm.preview.historical_bound_impact || 0) }}</b></div>
        </div>
        <n-text v-if="confirm.preview.historical_bound_impact" type="warning" class="history-warning">
          {{ tr('已有历史译文的绑定不会自动解绑，原译文保持不动；请核对影响样例。') }}
        </n-text>
        <div v-if="confirm.preview.samples?.length" class="preview-samples">
          <div class="section-caption">{{ tr('影响样例') }}</div>
          <div v-for="(s, i) in confirm.preview.samples" :key="s.key || i" class="preview-sample">
            <n-tag size="tiny" type="info">{{ languageLabel(s.before_lang) }} → {{ languageLabel(s.after_lang) }}</n-tag>
            <span dir="auto">{{ s.original }}</span>
          </div>
        </div>
        <n-text v-else depth="3" class="fact-note">{{ tr('预览未返回变化样例；仍可依据影响数量确认是否应用。') }}</n-text>
      </div>
      <template #footer>
        <div class="modal-actions">
          <n-button :disabled="applying" @click="closePreview">{{ tr('取消') }}</n-button>
          <n-button type="primary" :loading="applying" :disabled="applying || !confirm?.preview.digest" @click="applyLanguage">
            {{ tr('确认应用') }}
          </n-button>
        </div>
      </template>
    </n-modal>
  </n-card>
</template>

<style scoped>
.language-panel { min-width: 0; }
.panel-title { display: flex; align-items: center; gap: 8px; font-size: 15px; }
.loading-line { padding: 12px 0; color: var(--rt-text3); font-size: 13px; }
.facts-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 9px; }
.fact { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; padding: 10px; border: 1px solid var(--rt-border); border-radius: 9px; min-width: 0; background: var(--rt-bg-soft, transparent); }
.fact-label, .section-caption { font-size: 11px; color: var(--rt-text3); font-weight: 600; letter-spacing: .02em; }
.fact-value { font-size: 14px; line-height: 1.35; overflow-wrap: anywhere; }
.fact-tags { display: flex; gap: 4px; flex-wrap: wrap; }
.fact-note { font-size: 12px; line-height: 1.55; }
.evidence { margin-top: 10px; padding: 9px 10px; border-radius: 8px; background: var(--rt-bg-soft, rgba(127,127,127,.06)); }
.evidence-list { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
.evidence-item { height: auto; min-height: var(--n-height); max-width: 100%; white-space: normal; overflow-wrap: anywhere; line-height: 1.4; }
.basic-settings { margin-top: 12px; padding-top: 11px; border-top: 1px solid var(--rt-border); }
.mode-controls { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin: 7px 0 5px; }
.mode-buttons { display: inline-flex; gap: 5px; flex-wrap: wrap; }
.language-select { width: min(280px, 100%); }
.advanced-toggle { margin-top: 9px; padding-top: 5px; border-top: 1px dashed var(--rt-border); }
.advanced { margin-top: 8px; padding-top: 12px; border-top: 1px solid var(--rt-border); }
.advanced-divider { height: 1px; background: var(--rt-border); margin: 15px 0; }
.scope-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.scope-head h4 { margin: 0 0 2px; font-size: 14px; }
.hint { font-size: 12px; line-height: 1.5; }
.scope-tabs { display: flex; gap: 4px; }
.scope-picker { display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: 9px; margin-top: 10px; font-size: 12px; }
.row-search { display: flex; gap: 6px; margin-top: 10px; }
.row-results { display: flex; flex-direction: column; gap: 5px; margin-top: 8px; max-height: 250px; overflow: auto; }
.row-option { display: flex; flex-direction: column; gap: 4px; text-align: left; padding: 8px 9px; border: 1px solid var(--rt-border); border-radius: 7px; background: transparent; color: inherit; cursor: pointer; }
.row-option:hover, .row-option.selected { border-color: var(--rt-primary, #18a058); background: var(--rt-primary-bg, rgba(24,160,88,.06)); }
.row-option:disabled { cursor: not-allowed; opacity: .65; }
.row-option-head, .row-meta { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; font-size: 11px; color: var(--rt-text3); }
.row-option-text, .row-original { font-size: 13px; line-height: 1.55; overflow-wrap: anywhere; }
.row-speaker { color: var(--rt-text2); }
.focus-row { margin-top: 10px; padding: 10px; border: 1px solid var(--rt-border); border-radius: 8px; background: var(--rt-bg-soft, rgba(127,127,127,.06)); }
.row-original { margin-top: 5px; }
.scope-state { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; margin-top: 11px; }
.state-item { display: flex; flex-direction: column; gap: 3px; padding: 8px 9px; border: 1px solid var(--rt-border); border-radius: 7px; min-width: 0; }
.state-item span { font-size: 11px; color: var(--rt-text3); }
.state-item b { font-size: 12px; overflow-wrap: anywhere; }
.state-item b.primary { color: var(--rt-primary, #18a058); }
.state-item b.warning { color: var(--rt-warning, #f0a020); }
.scope-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; margin-top: 9px; }
.scope-error { margin-top: 8px; display: flex; flex-direction: column; gap: 6px; }
.preview-lead { margin-bottom: 10px; }
.preview-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 7px; }
.preview-metrics > div { display: flex; flex-direction: column; gap: 3px; padding: 9px; border: 1px solid var(--rt-border); border-radius: 7px; }
.preview-metrics span { font-size: 11px; color: var(--rt-text3); }
.preview-metrics b { font-size: 17px; font-variant-numeric: tabular-nums; }
.history-warning { display: block; margin-top: 9px; font-size: 12px; }
.preview-samples { margin-top: 13px; }
.preview-sample { display: flex; align-items: flex-start; gap: 6px; padding: 7px 0; border-bottom: 1px dashed var(--rt-border); font-size: 12px; line-height: 1.55; overflow-wrap: anywhere; }
.modal-actions { display: flex; justify-content: flex-end; gap: 8px; }
@media (max-width: 900px) {
  .facts-grid, .scope-state, .preview-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 560px) {
  .facts-grid, .scope-state, .preview-metrics { grid-template-columns: minmax(0, 1fr); }
  .scope-picker { grid-template-columns: minmax(0, 1fr); }
}
</style>
