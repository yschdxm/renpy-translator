import { computed, onBeforeUnmount, onDeactivated, onMounted, ref, watch, type Ref } from 'vue'
import { tr } from '../i18n'
import { savePreferences } from '../i18n/sync'
import type { Defaults, Setup } from './preferences'

function snapshot(p: Defaults): Defaults {
  return { ...p, flags: { ...p.flags }, ui_locale: p.ui_locale ?? 'system', default_target: p.default_target ?? 'ui' }
}

/** 仅跟踪偏好接口的字段。主题由本机保存，数据目录始终单独确认。 */
export function usePreferenceAutosave(
  setup: Setup, wizard: Ref<boolean>, saved: (enabled: boolean) => void, report: (error: unknown) => void,
) {
  const baseline = ref(snapshot(setup.values))
  const values = ref(snapshot(setup.values))
  const saving = ref(false)
  const failed = ref(false)
  const hasSaved = ref(false)
  const invalid = computed(() => values.value.history == null)
  // PUT 可能已经成功，后续的运行时同步或语言包加载才失败。
  // 这种情况下即使用户改回原值，也需要重新提交才能确认两端一致。
  const uncertain = ref(false)
  const changed = () => uncertain.value || JSON.stringify(values.value) !== JSON.stringify(baseline.value)
  const status = computed(() => {
    if (wizard.value) return ''
    if (failed.value) return tr('偏好保存失败')
    if (saving.value) return tr('正在保存偏好…')
    if (changed()) return tr('未保存')
    return hasSaved.value ? tr('已保存偏好') : tr('自动保存已开启')
  })

  let timer: ReturnType<typeof setTimeout> | undefined
  let request: Promise<boolean> | undefined
  let syncing = false
  let submitting: Defaults | undefined
  let revision = 0

  function syncAutoCheck(event: Event) {
    // “关于”已写入此开关，不要触发整份偏好回写或让旧响应恢复旧值。
    const enabled = (event as CustomEvent<boolean>).detail
    syncing = true
    baseline.value.auto_check = values.value.auto_check = enabled
    if (submitting) submitting.auto_check = enabled
    syncing = false
  }

  async function submit() {
    const draft = snapshot(values.value)
    submitting = draft
    const edit = revision
    saving.value = true
    failed.value = false
    try {
      await savePreferences(draft, setup.system_locale)
      baseline.value = draft
      uncertain.value = false
      hasSaved.value = true
      if (!wizard.value) saved(draft.auto_check)
      return true
    } catch (error) {
      uncertain.value = true
      // 已有更新的草稿排队时让它继续提交，不给旧草稿展示重试入口。
      if (edit === revision) {
        failed.value = true
        report(error)
      }
      return false
    } finally {
      submitting = undefined
      saving.value = false
      request = undefined
    }
  }

  // 向导即使没有修改也要提交一次，服务端以此标记首次设置完成。
  async function flush(complete = false): Promise<boolean> {
    clearTimeout(timer)
    timer = undefined
    if (request) {
      const ok = await request
      if (failed.value) return false
      // 每次成功的 PUT 都会标记向导完成。仅当它已保存当前草稿时复用结果。
      if (complete && ok && !request && !changed()) return true
      return flush(complete)
    }
    if (invalid.value) return false
    if (!complete && (wizard.value || (!changed() && !failed.value))) return true
    request = submit()
    return request
  }

  watch(values, () => {
    if (wizard.value || syncing) return
    revision++
    clearTimeout(timer)
    failed.value = false
    timer = setTimeout(() => void flush(), 400)
  }, { deep: true, flush: 'sync' })

  function leave() {
    if (!wizard.value && timer !== undefined) void flush()
  }
  function beforeUnload(event: BeforeUnloadEvent) {
    if (!saving.value && !failed.value && !changed()) return
    event.preventDefault()
    event.returnValue = true
  }
  onMounted(() => {
    window.addEventListener('rt:auto-check', syncAutoCheck)
    window.addEventListener('beforeunload', beforeUnload)
  })
  onDeactivated(leave)
  onBeforeUnmount(() => {
    leave()
    clearTimeout(timer)
    window.removeEventListener('rt:auto-check', syncAutoCheck)
    window.removeEventListener('beforeunload', beforeUnload)
  })
  function reset() {
    values.value = snapshot(baseline.value)
    failed.value = uncertain.value
  }
  return { baseline, values, status, saving, failed, invalid, flush, reset }
}
