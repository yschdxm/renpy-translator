import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'
import { createPinia, setActivePinia } from 'pinia'
import { dark, light, scales, shade } from '../src/theme/tokens'
import { buildOverrides } from '../src/theme/overrides'
import { useThemeStore } from '../src/theme/theme'

/** jsdom 没有 matchMedia：按给定偏好打桩，返回 change 监听器以便模拟系统切换 */
function stubMatchMedia(prefersDark: boolean) {
  const listeners: Array<(e: { matches: boolean }) => void> = []
  window.matchMedia = ((query: string) => ({
    matches: prefersDark,
    media: query,
    onchange: null,
    addEventListener: (_type: string, cb: (e: { matches: boolean }) => void) => { listeners.push(cb) },
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia
  return listeners
}

describe('设计 token', () => {
  it('深浅两套色板的键完全一致（漏一个键就是切主题时缺色）', () => {
    expect(Object.keys(light).sort()).toEqual(Object.keys(dark).sort())
  })

  it('色值只允许 #hex 或 rgba()；阴影是只含 rgba() 的 box-shadow', () => {
    for (const p of [dark, light]) {
      for (const [k, v] of Object.entries(p)) {
        if (k.startsWith('shadow')) {
          expect(v, k).toMatch(/^[\d\s.a-z]+rgba\([^)]+\)$/)
          expect(v, k).not.toContain('#')
        } else {
          expect(v, k).toMatch(/^(#[0-9a-f]{6}|rgba\([^)]+\))$/i)
        }
      }
    }
  })

  it('shade：向白/黑混合，非 hex 原样返回', () => {
    expect(shade('#000000', 0.5)).toBe('#808080')
    expect(shade('#ffffff', -0.5)).toBe('#808080')
    expect(shade('#63e2b7', 0)).toBe('#63e2b7')
    expect(shade('rgba(0,0,0,0.5)', 0.2)).toBe('rgba(0,0,0,0.5)')
  })

  it('尺度：间距/圆角/字号/外壳尺寸/字体栈齐全', () => {
    expect(scales.space[4]).toBe('16px')
    expect(scales.radius.md).toBe('6px')
    expect(scales.fontSize.md).toBe('14px')
    expect(scales.headerH).toBe('56px')
    expect(scales.siderW).toBe('220px')
    expect(scales.statusbarH).toBe('28px')
    expect(scales.fontSans).toContain('Microsoft YaHei UI')
    expect(scales.fontMono).toContain('Consolas')
  })
})

describe('组件覆盖 buildOverrides', () => {
  it('主色与主色上的文字色跟着色板走', () => {
    const o = buildOverrides(light, false)
    expect(o.common?.primaryColor).toBe(light.primary)
    expect(o.common?.bodyColor).toBe(light.surface0)
    expect(o.Button?.textColorPrimary).toBe(light.primaryFg)
    expect(o.DataTable?.tdTextColor).toBe(light.text1)
  })

  it('深浅两套覆盖的组件与键完全一致', () => {
    const d = buildOverrides(dark, true) as Record<string, object>
    const l = buildOverrides(light, false) as Record<string, object>
    expect(Object.keys(l).sort()).toEqual(Object.keys(d).sort())
    for (const k of Object.keys(l)) {
      expect(Object.keys(l[k]).sort(), k).toEqual(Object.keys(d[k]).sort())
    }
  })
})

describe('主题状态 useThemeStore', () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.removeAttribute('data-theme')
    document.documentElement.style.cssText = ''
    setActivePinia(createPinia())
  })

  it('默认跟随系统：系统暗色 → dark，并把色板写成 --rt-* 变量', () => {
    stubMatchMedia(true)
    const theme = useThemeStore()
    expect(theme.mode).toBe('system')
    expect(theme.resolved).toBe('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.documentElement.style.getPropertyValue('--rt-surface0')).toBe(dark.surface0)
    expect(document.documentElement.style.getPropertyValue('--rt-space-4')).toBe('16px')
    expect(document.documentElement.style.getPropertyValue('--rt-sider-w')).toBe('220px')
  })

  it('手动切到浅色：生效主题、data-theme、变量与持久化一起变', async () => {
    stubMatchMedia(true)
    const theme = useThemeStore()
    theme.setMode('light')
    await nextTick()  // 变量写入 <html> 走 watch 的 pre 队列
    expect(theme.resolved).toBe('light')
    expect(theme.palette).toBe(light)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(document.documentElement.style.getPropertyValue('--rt-surface0')).toBe(light.surface0)
    expect(localStorage.getItem('rt.theme')).toBe('light')
  })

  it('跟随系统时，系统偏好变化会切换生效主题', async () => {
    const listeners = stubMatchMedia(false)
    const theme = useThemeStore()
    expect(theme.resolved).toBe('light')
    listeners.forEach((cb) => cb({ matches: true }))
    await nextTick()
    expect(theme.resolved).toBe('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('手动锁定后系统偏好变化不生效', () => {
    const listeners = stubMatchMedia(true)
    const theme = useThemeStore()
    theme.setMode('light')
    listeners.forEach((cb) => cb({ matches: false }))
    expect(theme.resolved).toBe('light')
  })

  it('项目继承外层实际主题；切换只交给外层，跨窗通知不回写存储', async () => {
    stubMatchMedia(true)
    const host = { mode: 'system', resolved: 'light', setMode: vi.fn() }
    vi.stubGlobal('parent', { rtWorkspaceTheme: host })
    vi.stubGlobal('frameElement', Object.assign(document.createElement('iframe'), { name: 'editor' }))
    window.frameElement!.setAttribute('data-sid', 's')
    const write = vi.spyOn(Storage.prototype, 'setItem')
    const theme = useThemeStore()
    try {
      expect(theme.resolved).toBe('light')
      expect(document.documentElement.style.getPropertyValue('--rt-font-sans')).toBe(scales.fontSans)
      theme.setMode('dark')
      expect(host.setMode).toHaveBeenCalledWith('dark')
      host.mode = host.resolved = 'dark'
      window.dispatchEvent(new Event('rt:workspace-theme'))
      await nextTick()
      expect(theme.mode).toBe('dark')
      expect(document.documentElement.dataset.theme).toBe('dark')
      expect(write).not.toHaveBeenCalled()
    } finally {
      theme.$dispose()
      write.mockRestore()
      vi.unstubAllGlobals()
    }
  })

  it('重新打开时读取上次选择（优先于系统偏好）', () => {
    localStorage.setItem('rt.theme', 'light')
    stubMatchMedia(true)
    expect(useThemeStore().resolved).toBe('light')
  })

  it('toggle 在深浅之间切换', () => {
    stubMatchMedia(true)
    const theme = useThemeStore()
    theme.toggle()
    expect(theme.resolved).toBe('light')
    theme.toggle()
    expect(theme.resolved).toBe('dark')
  })

  it('localStorage 不可用时退化为跟随系统，不抛错', () => {
    stubMatchMedia(true)
    const get = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('denied') })
    const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('denied') })
    const theme = useThemeStore()
    expect(theme.mode).toBe('system')
    expect(() => theme.setMode('light')).not.toThrow()
    expect(theme.resolved).toBe('light')  // 本次会话内仍生效
    get.mockRestore()
    set.mockRestore()
  })
})
