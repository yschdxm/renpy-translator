/** 主题状态：深 / 浅两套，可跟随系统或手动锁定
 *
 * - mode：用户选择（system | dark | light），持久化在 localStorage['rt.theme']
 * - resolved：实际生效的主题（system 时跟随 prefers-color-scheme）
 * - palette / naiveTheme / themeOverrides：给组件与图表用的当前主题值
 *
 * 切换时把 palette 与 scales 写成 --rt-* CSS 变量挂到 <html>（data-theme 同步），
 * 样式块与内联样式只读这些变量——hex 只允许存在于 theme/tokens.ts。
 * 首屏闪烁由 index.html 的内联脚本兜底（它只读 localStorage 与系统偏好，不依赖本 store）。
 */
import { defineStore } from 'pinia'
import { computed, onScopeDispose, ref, watch } from 'vue'
import { darkTheme, lightTheme, type GlobalTheme } from 'naive-ui'
import { dark, light, scales, type Palette } from './tokens'
import { buildOverrides } from './overrides'

export type ThemeMode = 'system' | 'dark' | 'light'
export type ResolvedTheme = 'dark' | 'light'

declare global {
  interface Window {
    rtWorkspaceTheme?: { readonly mode: ThemeMode; readonly resolved: ResolvedTheme; setMode(m: ThemeMode): void }
  }
}

const STORAGE_KEY = 'rt.theme'

function readMode(): ThemeMode {
  try {
    const v = localStorage.getItem(STORAGE_KEY)
    if (v === 'dark' || v === 'light' || v === 'system') return v
  } catch { /* 隐私模式等读不到：按系统 */ }
  return 'system'
}

/** 尺度与主题无关，只写一次 */
function applyScales(root: HTMLElement) {
  for (const [k, v] of Object.entries(scales.space)) root.style.setProperty(`--rt-space-${k}`, v)
  for (const [k, v] of Object.entries(scales.radius)) root.style.setProperty(`--rt-radius-${k}`, v)
  for (const [k, v] of Object.entries(scales.fontSize)) root.style.setProperty(`--rt-fs-${k}`, v)
  for (const [k, v] of Object.entries(scales.z)) root.style.setProperty(`--rt-z-${k}`, v)
  root.style.setProperty('--rt-font-sans', scales.fontSans)
  root.style.setProperty('--rt-font-mono', scales.fontMono)
  root.style.setProperty('--rt-header-h', scales.headerH)
  root.style.setProperty('--rt-sider-w', scales.siderW)
  root.style.setProperty('--rt-sider-collapsed-w', scales.siderCollapsedW)
  root.style.setProperty('--rt-statusbar-h', scales.statusbarH)
}

function applyPalette(root: HTMLElement, theme: ResolvedTheme, p: Palette) {
  root.dataset.theme = theme
  root.style.colorScheme = theme
  root.style.background = p.surface0
  for (const [k, v] of Object.entries(p)) root.style.setProperty(`--rt-${k}`, v)
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) meta.setAttribute('content', p.surface0)
}

export const useThemeStore = defineStore('theme', () => {
  // 嵌入页的 prefers-color-scheme 会受外层 color-scheme 影响。只由顶层解析系统偏好。
  const host = window.frameElement?.hasAttribute('data-sid') ? window.parent.rtWorkspaceTheme : undefined
  const mode = ref<ThemeMode>(host?.mode ?? readMode())
  const media = !host && typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)') : undefined
  const systemDark = ref(host ? host.resolved === 'dark' : media?.matches ?? true)

  const resolved = computed<ResolvedTheme>(() =>
    mode.value === 'system' ? (systemDark.value ? 'dark' : 'light') : mode.value)
  const palette = computed<Palette>(() => (resolved.value === 'dark' ? dark : light))
  const naiveTheme = computed<GlobalTheme>(() =>
    resolved.value === 'dark' ? darkTheme : lightTheme)
  const themeOverrides = computed(() => buildOverrides(palette.value, resolved.value === 'dark'))

  const root = document.documentElement
  applyScales(root)
  watch([resolved, palette], ([theme, p]) => applyPalette(root, theme, p), { immediate: true })

  if (host) {
    const follow = () => {
      systemDark.value = host.resolved === 'dark'
      mode.value = host.mode
    }
    window.addEventListener('rt:workspace-theme', follow)
    onScopeDispose(() => window.removeEventListener('rt:workspace-theme', follow))
  } else {
    const shared = { get mode() { return mode.value }, get resolved() { return resolved.value }, setMode }
    window.rtWorkspaceTheme = shared
    const onSystem = (e: MediaQueryListEvent) => { systemDark.value = e.matches }
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY || e.key === null) mode.value = readMode()
    }
    media?.addEventListener('change', onSystem)
    window.addEventListener('storage', onStorage)
    watch([mode, resolved], () => {
      for (const frame of document.querySelectorAll<HTMLIFrameElement>('iframe[data-sid]')) {
        frame.contentWindow?.dispatchEvent(new Event('rt:workspace-theme'))
      }
    })
    onScopeDispose(() => {
      media?.removeEventListener('change', onSystem)
      window.removeEventListener('storage', onStorage)
      if (window.rtWorkspaceTheme === shared) delete window.rtWorkspaceTheme
    })
  }

  function setMode(m: ThemeMode) {
    if (host) return host.setMode(m)
    mode.value = m
    try { localStorage.setItem(STORAGE_KEY, m) } catch { /* 写不进去不影响本次会话 */ }
  }

  /** 在当前两种主题间切换（跟随系统时按当前实际主题取反） */
  function toggle() {
    setMode(resolved.value === 'dark' ? 'light' : 'dark')
  }

  return { mode, resolved, palette, naiveTheme, themeOverrides, setMode, toggle }
})
