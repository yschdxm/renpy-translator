import { computed, ref, type Ref } from 'vue'
import { useMessage } from 'naive-ui'
import { api, toastError, toastOk } from '../api/client'
import { tr } from '../i18n'

export function useTranslationOptions(isDialogue: Ref<boolean>) {
  const message = useMessage()
  // ---- 翻译模式（深度/轻量/纯批量 + 细粒度开关，存项目 meta） ----
  interface TranslateFlags {
    term_extract: boolean
    glossary: boolean
    names: boolean
    style_guide: boolean
    character_profile: 'full' | 'advice_only' | 'off'
    context: boolean
  }
  const optionsRevision = ref<number>()
  interface TranslateOptionsResponse {
    revision: number
    preset: string
    flags: TranslateFlags
    context_lines: number
  }
  const translatePreset = ref('deep')
  const translateFlags = ref<TranslateFlags>({
    term_extract: true, glossary: true, names: true, style_guide: true,
    character_profile: 'full', context: true,
  })
  const contextLines = ref(3)
  const loaded = ref(false)
  const writing = ref(false)
  const savingOptions = computed(() => writing.value || !loaded.value)

  const contextLinesLabel = computed(() => isDialogue.value ? tr('参考台词数') : tr('参考文本数'))
  const batchLinesLabel = computed(() => isDialogue.value ? tr('每批句数') : tr('每批条数'))

  const presetLabels: Record<string, string> = {
    deep: '深度', light: '轻量', bulk: '纯批量', custom: '自定义',
  }
  const presetHints: Record<string, string> = {
    deep: '全效果：人物特征 + 术语提取 + 风格指南 + 上下文（质量优先）',
    light: '人名表 + 术语表 + 内置 UI 字符串参考 + 翻译建议',
    bulk: '纯批量：无任何附加效果（最快最省）',
    custom: '自定义：手动微调了开关',
  }
  const presetOptions = computed(() => [
    { get label() { return tr('深度') }, value: 'deep' },
    { get label() { return tr('轻量') }, value: 'light' },
    { get label() { return tr('纯批量') }, value: 'bulk' },
    ...(translatePreset.value === 'custom'
      ? [{ get label() { return tr('自定义') }, value: 'custom' }] : []),
  ])
  const profileOptions = [
    { get label() { return tr('全量') }, value: 'full' },
    { get label() { return tr('仅翻译建议') }, value: 'advice_only' },
    { get label() { return tr('关闭') }, value: 'off' },
  ]

  let epoch = 0
  function accept(data: TranslateOptionsResponse) {
    if (optionsRevision.value !== undefined && data.revision < optionsRevision.value) return
    optionsRevision.value = data.revision
    translatePreset.value = data.preset
    translateFlags.value = data.flags
    if (typeof data.context_lines === 'number') contextLines.value = data.context_lines
    loaded.value = true
  }

  async function loadTranslateOptions() {
    if (writing.value) return
    const ticket = ++epoch
    try {
      const data = await api.get<TranslateOptionsResponse>('/api/current/translate-options')
      if (ticket === epoch) accept(data)
    } catch (e) { if (ticket === epoch) toastError(message, e) }
  }

  async function update(change: {preset?:string; flags?:Record<string,boolean|string>; context_lines?:number}) {
    if (savingOptions.value) return
    epoch++
    writing.value = true
    let reload = false
    try {
      const data = await api.put<TranslateOptionsResponse>('/api/current/translate-options',
        { expected_revision: optionsRevision.value, ...change })
      accept(data)
      if (change.preset) toastOk(message, tr('翻译模式：') + tr(presetLabels[change.preset] || change.preset))
    } catch (e) {
      toastError(message, e)
      reload = true
    } finally {
      writing.value = false
      if (reload) {
        loaded.value = false
        await loadTranslateOptions()
      }
    }
  }

  function applyPreset(v: string) {
    if (v !== 'custom') return update({preset:v})
  }

  function setFlag(key: keyof TranslateFlags, value: boolean | string) {
    return update({flags:{[key]:value}})
  }

  function setContextLines(value: number | null) {
    if (value === null) return
    const next = Math.max(0, Math.trunc(value))
    if (next !== contextLines.value) return update({context_lines:next})
  }

  return { translatePreset, translateFlags, contextLines, savingOptions, contextLinesLabel,
    batchLinesLabel, presetHints, presetOptions, profileOptions, loadTranslateOptions,
    applyPreset, setFlag, setContextLines }
}
