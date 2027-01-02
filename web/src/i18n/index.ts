import { computed, ref, shallowRef } from 'vue'

type Messages = Record<string, string>
type LanguagePreferences = { ui_locale?: string; default_target?: string }
const packs = import.meta.glob<Messages>('./locales/*.json', { import: 'default' })
const messages = shallowRef<Messages>({})
const preferredTarget = ref('ui')
export const uiLocale = ref('zh-Hans')
export const defaultTarget = computed(() =>
  preferredTarget.value === 'ui' ? uiLocale.value : preferredTarget.value)
export const rtl = computed(() => ['ar', 'fa', 'he', 'ur'].includes(uiLocale.value))

function supported(locale: string) {
  return locale === 'zh-Hans' || ('./locales/' + locale + '.json') in packs
}

export function detectLanguage(preferences: readonly string[]): string {
  for (const raw of preferences) {
    const [base, ...parts] = raw.toLowerCase().replaceAll('_', '-').split('-')
    if (base === 'zh') {
      if (parts.includes('hans')) return 'zh-Hans'
      return parts.some(p => ['hant', 'hk', 'tw', 'mo', 'cht'].includes(p)) ? 'zh-Hant' : 'zh-Hans'
    }
    const aliases: Record<string, string> = { nb: 'no', nn: 'no', tl: 'fil', iw: 'he', in: 'id' }
    const key = aliases[base] || base
    if (supported(key)) return key
  }
  return 'en'
}

let pending = 0
type DisplayLanguage = { locale: string; target: string; pack: Messages }
declare global {
  interface Window { rtDisplayLanguage?: DisplayLanguage }
}
let published: DisplayLanguage | undefined
let nativeLocale = ''
let nativeBridge: typeof window.pywebview

function display(value: DisplayLanguage) {
  const { locale, target, pack } = value
  const changed = published?.locale !== locale
  published = value
  preferredTarget.value = target
  if (!changed) return
  uiLocale.value = locale
  messages.value = pack
  document.title = tr("Ren'Py 翻译工具")
  document.documentElement.lang = locale
  document.documentElement.dir = rtl.value ? 'rtl' : 'ltr'
}

/** 同源项目页只接收显示信息，不重复读取偏好、加载语言包或设置桌面标题。 */
export function followWorkspaceLanguage() {
  function update() {
    const value = window.parent.rtDisplayLanguage
    if (value) display(value)
  }
  update()
  window.addEventListener('rt:display-language', update)
  return () => window.removeEventListener('rt:display-language', update)
}

export function applyPreferences(values: LanguagePreferences, systemLocale = 'zh-Hans') {
  const selected = values.ui_locale === 'system' ? systemLocale : values.ui_locale
  const locale = selected && supported(selected) ? selected : 'zh-Hans'
  const target = values.default_target && supported(values.default_target) ? values.default_target : 'ui'
  const generation = ++pending
  function publish(pack: Messages) {
    if (generation !== pending) return
    const changed = published?.locale !== locale || published.target !== target
    const value = { locale, target, pack }
    display(value)
    if (window.parent !== window) return
    // 原生桥可能在首次语言同步后才注入。重复聚焦无需再次调用 set_title。
    const bridge = window.pywebview
    if (bridge?.api?.set_ui_locale && (bridge !== nativeBridge || nativeLocale !== locale)) {
      nativeBridge = bridge
      nativeLocale = locale
      void bridge.api.set_ui_locale(locale)?.catch(() => {
        if (nativeBridge === bridge && nativeLocale === locale) nativeLocale = ''
      })
    }
    if (!changed) return
    window.rtDisplayLanguage = value
    for (const frame of document.querySelectorAll<HTMLIFrameElement>('iframe[data-sid]')) {
      frame.contentWindow?.dispatchEvent(new Event('rt:display-language'))
    }
    // 仅供主脚本尚未加载时的首屏使用。实际语言仍由服务端偏好决定。
    try { localStorage.setItem('rt.bootLocale', locale) } catch { /* 存储不可用 */ }
  }
  if (published?.locale === locale) publish(published.pack)
  else if (locale === 'zh-Hans') publish({})
  else return packs['./locales/' + locale + '.json']().then(publish)
}

/** 仅传入界面文案，项目名、用户输入、代码与游戏文本始终按原值显示。 */
export function tr(text: string): string {
  const key = text.trim()
  const translated = messages.value[key]
  return typeof translated === 'string' ? text.replace(key, () => translated) : text
}

export function languageLabel(locale: string, native: string): string {
  const name = new Intl.DisplayNames([uiLocale.value], { type: 'language' }).of(locale)
  return name && name !== native ? name + ' · ' + native : native
}
