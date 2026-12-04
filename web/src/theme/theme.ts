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
import { computed, ref, watch } from 'vue'
import { darkTheme, lightTheme, type GlobalTheme } from 'naive-ui'
import { dark, light, scales, type Palette } from './tokens'
import { buildOverrides } from './overrides'

export type ThemeMode = 'system' | 'dark' | 'light'
export type ResolvedTheme = 'dark' | 'light'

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
  const mode = ref<ThemeMode>(readMode())
  const systemDark = ref(
    typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: dark)').matches : true)

  if (typeof matchMedia === 'function') {
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (e) => {
      systemDark.value = e.matches
    })
  }

  const resolved = computed<ResolvedTheme>(() =>
    mode.value === 'system' ? (systemDark.value ? 'dark' : 'light') : mode.value)
  const palette = computed<Palette>(() => (resolved.value === 'dark' ? dark : light))
  const naiveTheme = computed<GlobalTheme>(() =>
    resolved.value === 'dark' ? darkTheme : lightTheme)
  const themeOverrides = computed(() => buildOverrides(palette.value, resolved.value === 'dark'))

  const root = document.documentElement
  applyScales(root)
  watch([resolved, palette], ([theme, p]) => applyPalette(root, theme, p), { immediate: true })

  function setMode(m: ThemeMode) {
    mode.value = m
    try { localStorage.setItem(STORAGE_KEY, m) } catch { /* 写不进去不影响本次会话 */ }
  }

  /** 在当前两种主题间切换（跟随系统时按当前实际主题取反） */
  function toggle() {
    setMode(resolved.value === 'dark' ? 'light' : 'dark')
  }

  return { mode, resolved, palette, naiveTheme, themeOverrides, setMode, toggle }
})
