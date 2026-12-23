import { tr } from '../i18n'
import { ref, watch, type Ref } from 'vue'
import {
  buildPromptExport, parsePromptImport, type PromptItem, type PromptScope,
} from '../components/prompt/promptUtils'

/** JSON 仅在本地读写。旧版文件对应简中，跨语言复用应显式复制为草稿。 */
export function usePromptTransfer(
  selected: Ref<PromptItem | null>, locale: Ref<string>, apply: (text: string) => void,
) {
  const show = ref(false)
  const raw = ref('')
  const error = ref('')
  const fileInput = ref<HTMLInputElement | null>(null)
  let fileSeq = 0
  watch([show, selected, locale], () => {
    fileSeq++
    raw.value = ''
    error.value = ''
  }, { flush: 'sync' })

  function update(text: string) {
    fileSeq++
    raw.value = text
    error.value = ''
  }

  async function readFile(event: Event) {
    const input = event.target as HTMLInputElement
    const file = input.files?.[0]
    if (!file) return
    input.value = ''
    const seq = ++fileSeq
    try {
      const text = await file.text()
      if (seq === fileSeq) update(text)
    } catch {
      if (seq === fileSeq) error.value = tr('读取文件失败，请重试或直接粘贴 JSON')
    }
  }

  function submit() {
    if (!selected.value) return
    const parsed = parsePromptImport(raw.value, selected.value)
    if (!parsed.ok) {
      error.value = parsed.error
      return
    }
    const { template_locale = 'zh-Hans' } = JSON.parse(raw.value)
    if (typeof template_locale !== 'string' || !template_locale.trim()) {
      error.value = tr('请选择支持的语言')
      return
    }
    if (!selected.value.id.startsWith('target.') && template_locale !== locale.value) {
      error.value = tr('模板语言不匹配，请切换至文件对应的语言（') + template_locale + tr('）再导入。')
      return
    }
    show.value = false
    apply(parsed.text)
  }

  function download(p: PromptItem, text: string, scope: PromptScope) {
    const payload = { ...buildPromptExport(p, text, scope), template_locale: locale.value }
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${p.id.replace(/[^a-zA-Z0-9_-]/g, '_')}-${locale.value}-v${payload.version}.json`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  }

  return { show, raw, error, fileInput, update, readFile, submit, download }
}
