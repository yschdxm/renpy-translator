import { computed, getCurrentInstance, onActivated, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import { useSessionStore } from '../stores/session'
import { tr } from '../i18n'
import { ruleLabels, type QualityKind, type QualityRow } from '../lib/quality'
import { useReviewDraft } from './useReviewDraft'

// 每次只为已确认版本请求一条临时草稿。没有后台 job_id，停用即停止排队，
// 仅将编辑中的译文存入私有草稿，不进入任务结果或失败重发队列。
export function useQualityReview(props: { kind: QualityKind }, changed: () => void) {
  const session = useSessionStore()
  const message = useMessage()
  const active = ref(true)
  const visible = ref(false)
  const failed = ref(false)
  const modelRevision = ref('')
  const checked = ref(0)
  function clearFilter() {
    ignored.value = false
    filter.value = ''
  }
  const loading = ref(false)
  const busy = ref(false)
  const stopping = ref(false)
  const progress = ref('')
  const discard = ref(false)
  const rows = ref<QualityRow[]>([])
  const drafts = useReviewDraft(() => props.kind === 'name' ? 'quality.names' : 'quality.' + props.kind,
    rows, r => r.draft !== r.translation,
    ({ id, original, translation, draft, speaker, file, line, origin, revision, issues, reasons,
       ignored, error, conflict }) => ({
      id, original, translation, draft, speaker, file, line, origin, revision, issues, reasons,
      ignored, error, conflict,
    }))
  const selected = ref<number[]>([])
  const page = ref(1)
  const size = 12
  const filter = ref('')
  const ignored = ref(false)
  const scoped = computed(() => rows.value.filter(r => r.ignored === ignored.value))
  const rules = computed(() => [...new Set([...scoped.value.flatMap(r => r.issues), ...(filter.value ? [filter.value] : [])])])
  const options = computed(() => [{ value: '', label: tr('全部') }, ...rules.value.map(code => ({
    value: code, label: tr(ruleLabels[code]),
  }))])
  const filtered = computed(() => scoped.value.filter(r => !filter.value || r.issues.includes(filter.value)))
  const shown = computed(() => filtered.value.slice((page.value - 1) * size, page.value * size))
  const dirty = computed(() => rows.value.some(r => r.draft !== r.translation))
  const protectedReview = computed(() => active.value && visible.value && (busy.value || dirty.value))
  const chosen = computed(() => {
    const ids = new Set(selected.value)
    return filtered.value.filter(r => ids.has(r.id) && !r.stale && !r.grouped && r.draft === r.translation)
  })
  const confirmSelection = computed(() => {
    const snapshot = chosen.value
    const model = modelRevision.value
    return () => {
      if (model && model === modelRevision.value && chosen.value === snapshot && session.hasTranslator) {
        return suggest(snapshot, model)
      }
    }
  })
  let epoch = 0
  let project = ''
  let controller: AbortController | undefined
  let pendingLeave: ((allow: boolean) => void) | undefined
  function valid(token: number) {
    return token === epoch && visible.value && project === session.currentProject
  }
  function resolveDiscard(allow: boolean) {
    discard.value = false
    pendingLeave?.(allow)
    pendingLeave = undefined
  }
  function close(allowLeave = false) {
    resolveDiscard(allowLeave)
    ++epoch
    controller?.abort()
    modelRevision.value = ''
    visible.value = busy.value = loading.value = stopping.value = false
    drafts.detach()
    selected.value = []
    progress.value = ''
  }
  function confirmDiscard() {
    drafts.discard()
    close(true)
  }
  function cancelDiscard() {
    resolveDiscard(false)
  }
  function requestClose() {
    if (busy.value && !stopping.value) return
    if (protectedReview.value) discard.value = true
    else close()
  }
  // 返回键也要等待同一个确认框。再次导航时仅保留最后一次离开请求。
  if (getCurrentInstance()?.appContext.config.globalProperties.$router) {
    onBeforeRouteLeave(() => {
      if (!protectedReview.value) return true
      if (busy.value && !stopping.value) return false
      pendingLeave?.(false)
      discard.value = true
      return new Promise<boolean>(resolve => { pendingLeave = resolve })
    })
  }
  function beforeUnload(event: BeforeUnloadEvent) {
    event.preventDefault()
    event.returnValue = true
  }
  watch(protectedReview, (protect, _, onCleanup) => {
    if (!protect) return
    window.addEventListener('beforeunload', beforeUnload)
    onCleanup(() => window.removeEventListener('beforeunload', beforeUnload))
  }, { flush: 'sync' })
  watch([() => session.currentProject, () => props.kind], () => close(), { flush: 'sync' })
  onBeforeUnmount(close)
  onDeactivated(() => {
    cancelDiscard()
    active.value = false
    if (progress.value) stopping.value = true
    if (!busy.value && !dirty.value) close()
  })
  onActivated(() => { active.value = true })
  watch([filter, ignored], () => { page.value = 1; selected.value = [] })
  watch(ignored, () => { filter.value = '' })
  watch(filtered, items => { page.value = Math.max(1, Math.min(page.value, Math.ceil(items.length / size))) })

  async function load() {
    if (busy.value || loading.value || !session.currentProject) return
    const token = ++epoch
    controller = new AbortController()
    project = session.currentProject
    if (!visible.value) {
      clearFilter()
      page.value = 1
      checked.value = 0
    }
    visible.value = loading.value = true
    failed.value = false
    modelRevision.value = ''
    selected.value = []
    try {
      const data = await api.get<{ rows: QualityRow[]; checked?: number; project: string; model_revision: string }>(
        '/api/current/quality/' + props.kind, controller.signal)
      if (!valid(token)) return
      if (data.project !== project) { failed.value = true; return }
      checked.value = data.checked ?? data.rows.length
      const sourceKey = (r: QualityRow) => r.origin ?? JSON.stringify([r.id, r.original, r.speaker, r.file, r.line])
      const previous = new Map(drafts.previous().map(r => [sourceKey(r), r]))
      const fresh = data.rows.map(row => {
        const local = previous.get(sourceKey(row))
        if (!local || row.ignored || row.grouped) return { ...row, draft: row.translation }
        previous.delete(sourceKey(row))
        return { ...row, draft: local.draft, conflict: local.conflict || local.revision !== row.revision }
      })
      // 已修复或来源变化的条目只保留旧草稿供复制，不能写到新条目上。
      rows.value = [...Array.from(previous.values(), r => ({ ...r, stale: true })), ...fresh]
      modelRevision.value = data.model_revision || ''
    } catch (e) {
      if (valid(token)) { failed.value = true; toastError(message, e) }
    } finally {
      if (valid(token)) loading.value = false
    }
  }

  function post(row: QualityRow, action: string, model?: string) {
    return api.post<{ row: QualityRow | null; draft: string }>(
      '/api/current/quality/' + props.kind + '/' + row.id, {
        project, revision: row.revision, action,
        ...(action === 'suggest' ? { model_revision: model } : {}),
        translation: action === 'save' ? row.draft : '',
      })
  }
  function select(row: QualityRow, value: boolean) {
    selected.value = selected.value.filter(id => id !== row.id)
    if (value) selected.value.push(row.id)
  }
  function reportError(row: QualityRow, error: unknown) {
    const code = (error as { code?: string } | null)?.code
    if (code === 'SCOPE_CHANGED') {
      modelRevision.value = ''
      selected.value = []
    } else if (code === 'QUALITY_CONFLICT') {
      row.stale = true
      toastError(message, tr('选中条目已变化，请刷新后重新选择'))
    } else if (code === 'QUALITY_INVALID') {
      toastError(message, tr('校验失败'))
    } else {
      toastError(message, error)
    }
  }
  async function revise(row: QualityRow, action: 'save' | 'ignore' | 'restore') {
    const token = epoch
    if (!valid(token) || loading.value || busy.value || row.stale || !rows.value.includes(row)) return
    busy.value = true
    try {
      const result = await post(row, action)
      if (!valid(token)) return
      row.conflict = row.uncertain = false
      select(row, false)
      if (result.row) Object.assign(row, result.row, { draft: result.row.translation })
      else rows.value = rows.value.filter(r => r !== row)
      if (action === 'save') {
        if (result.row) message.warning(tr('已保存，但仍未通过校验，请继续修订'))
        else toastOk(message, tr('已保存，校验通过'))
      }
      changed()
    } catch (e) {
      if (valid(token)) reportError(row, e)
    } finally {
      if (valid(token)) busy.value = false
    }
  }

  async function suggest(snapshot: QualityRow[], model: string) {
    const token = epoch
    if (!valid(token) || loading.value || busy.value || !snapshot.length) return
    busy.value = true
    stopping.value = false
    try {
      for (const [index, row] of snapshot.entries()) {
        if (stopping.value || !valid(token) || !session.hasTranslator || model !== modelRevision.value) break
        progress.value = (index + 1) + '/' + snapshot.length
        select(row, false)
        let result
        try {
          result = await post(row, 'suggest', model)
        } catch (e) {
          if (valid(token)) {
            row.uncertain = true
            reportError(row, e)
          }
          break
        }
        if (!valid(token)) break
        row.draft = result.draft
        row.uncertain = false
      }
    } finally {
      if (valid(token)) { busy.value = false; progress.value = '' }
    }
  }
  return {
    session, active, visible, failed, checked, loading, busy, stopping, progress, discard, modelRevision,
    selected, page, size, filter, ignored, options, filtered, shown, chosen, confirmSelection,
    rows, load, requestClose, select, revise, confirmDiscard, cancelDiscard, clearFilter,
    pendingDraft: drafts.pending,
  }
}
