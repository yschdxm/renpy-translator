import { computed, ref } from 'vue'
import { languageLabel } from '../i18n'
import { api } from '../api/client'
import type { TranslationTarget } from '../lib/languageSwitch'

/** 偏好与建项共用服务端语言目录。重新打开弹窗时只接收最近一次请求。 */
export function useTranslationTargets() {
  const targets = ref<TranslationTarget[]>([])
  const loading = ref(false)
  const failed = ref(false)
  const options = computed(() => targets.value.map(t => ({
    label: languageLabel(t.locale, t.native) + ' (' + t.locale + ')',
    value: t.locale,
  })))
  let request = 0
  async function load() {
    const seq = ++request
    loading.value = true
    failed.value = false
    targets.value = []
    try {
      const data = await api.get<{ targets: TranslationTarget[] }>('/api/projects/translation-targets')
      if (seq !== request) return
      if (Array.isArray(data?.targets) && data.targets.length) targets.value = data.targets
      else failed.value = true
    } catch {
      if (seq === request) failed.value = true
    } finally {
      if (seq === request) loading.value = false
    }
  }
  return { targets, options, loading, failed, load }
}
