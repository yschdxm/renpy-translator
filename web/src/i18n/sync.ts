import { api } from '../api/client'
import { nativeReady } from '../api/native'
import type { Defaults, Setup } from '../composables/preferences'
import { applyPreferences, detectLanguage } from './index'

type Runtime = { runtime_locale?: string }
type Report = (error: unknown) => void

// 启动、窗口重新激活和保存共用顺序，避免较早的请求覆盖新选择。
let pending = Promise.resolve()
function inOrder<T>(run: () => Promise<T>): Promise<T> {
  const result = pending.then(run)
  pending = result.then(() => {}, () => {})
  return result
}

async function sync(values: Defaults, system: string, runtime = system) {
  let locale = system
  if (values.ui_locale === 'system' && system) {
    if (!(await nativeReady())) locale = detectLanguage(navigator.languages)
    if (locale !== runtime) {
      await api.post('/api/preferences/runtime-locale', { locale })
    }
  }
  await applyPreferences(values, locale)
}

/** 打开表单只读取设置，等待前一个页面实例已提交的修改，不重新切换界面语言。 */
export function readPreferences() {
  return inOrder(() => api.get<Setup & Runtime>('/api/preferences'))
}

export function loadPreferences(report: Report) {
  return inOrder(async () => {
    const setup = await api.get<Setup & Runtime>('/api/preferences')
    // 语言加载失败时仍要让用户进入首次向导，改选或重试。
    await sync(setup.values, setup.system_locale, setup.runtime_locale).catch(report)
    return setup
  })
}

export function savePreferences(values: Defaults, system: string) {
  return inOrder(async () => {
    // 排队期间表单会把其他页面已保存的更新检查开关同步到本次快照。
    const draft = { ...values, flags: { ...values.flags } }
    const saved = await api.put<Runtime>('/api/preferences', draft)
    // 跟随系统时 PUT 已重新检测桌面语言，表单打开后系统语言可能有变化。
    const desktop = draft.ui_locale === 'system' ? saved?.runtime_locale ?? system : system
    await sync(draft, desktop)
  })
}

/** 同一服务可能同时供桌面和独立浏览器使用，回到前台时重新核对运行时语言。 */
export function watchRuntimeLocale(report: Report) {
  const events = ['focus', 'languagechange', 'pywebviewready']
  function refresh() {
    void loadPreferences(report).catch(report)
  }
  for (const event of events) window.addEventListener(event, refresh)
  return () => {
    for (const event of events) window.removeEventListener(event, refresh)
  }
}
