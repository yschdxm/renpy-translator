/** 设计 token：全站唯一的色值与尺度来源（图表也走这里，见 components/graph-theme.ts）
 *
 * 命名按语义（surface/text/state），不按色值——新增颜色一律走这里，页面只
 * 允许组合 token，不允许再造灰阶。深浅两套主题键集合完全一致（theme.ts 有
 * 键对齐断言），值不同。
 *
 * 主色是蓝色（与应用图标同色系）：暗色用亮蓝配深色文字，亮色用深蓝配白字，
 * 两边都保证对比度。语义色与主色错开色相——成功=绿、提示=青、警告=琥珀、
 * 错误=红，避免「完成」看起来像主操作。
 *
 * scales 是与主题无关的尺度：间距、圆角、字号、字体栈、外壳尺寸、层级。
 */

/** 语义色板（深浅两套键相同） */
export interface Palette {
  // 表面：页面底 → 卡片/表头/侧栏 → 弹窗/浮层/顶栏 → hover/选中底
  surface0: string
  surface1: string
  surface2: string
  surface3: string
  /** 选中项底色（带主色倾向，区别于普通 hover） */
  surfaceActive: string
  // 描边
  border: string
  borderStrong: string
  // 表单控件（输入框/选择器/复选框）的底与描边——比卡片略深一档，聚焦时靠描边区分
  inputBg: string
  inputBorder: string
  // 文字
  text1: string
  text2: string
  text3: string
  textDisabled: string
  /** 提示气泡：两套主题都用高对比的反色底 */
  tooltipBg: string
  tooltipFg: string
  // 主色
  primary: string
  primaryHover: string
  primaryPressed: string
  /** 主色实底上的文字色 */
  primaryFg: string
  /** 主色淡底（选中项、徽标底、强调块） */
  primaryBg: string
  // 语义色（与 n-tag/n-button 的 type 同名）
  info: string
  infoBg: string
  success: string
  successBg: string
  warning: string
  warningBg: string
  error: string
  errorBg: string
  // 其他
  /** 键盘焦点环 */
  focus: string
  /** 行内标记高亮（diff/mark 底色） */
  mark: string
  markFg: string
  /** 源码着色的语法色 */
  syntaxKeyword: string
  syntaxString: string
  syntaxNumber: string
  syntaxFunc: string
  /** 模态遮罩 */
  overlay: string
  shadowSm: string
  shadowMd: string
  shadowLg: string
  scrollbar: string
  scrollbarHover: string
}

export const dark: Palette = {
  surface0: '#0e0f13',
  surface1: '#16171c',
  surface2: '#1d1f25',
  surface3: '#262830',
  surfaceActive: 'rgba(88, 166, 255, 0.14)',
  border: 'rgba(255, 255, 255, 0.09)',
  borderStrong: 'rgba(255, 255, 255, 0.16)',
  inputBg: '#101116',
  inputBorder: 'rgba(255, 255, 255, 0.14)',
  text1: '#ecedf1',
  text2: '#a7adb8',
  text3: '#727987',
  textDisabled: 'rgba(255, 255, 255, 0.28)',
  tooltipBg: '#2f323b',
  tooltipFg: '#ecedf1',
  primary: '#58a6ff',
  primaryHover: '#79b8ff',
  primaryPressed: '#388bfd',
  primaryFg: '#04162d',
  primaryBg: 'rgba(88, 166, 255, 0.14)',
  info: '#56d4dd',
  infoBg: 'rgba(86, 212, 221, 0.12)',
  success: '#56d364',
  successBg: 'rgba(86, 211, 100, 0.12)',
  warning: '#e3b341',
  warningBg: 'rgba(227, 179, 65, 0.12)',
  error: '#ff7b72',
  errorBg: 'rgba(255, 123, 114, 0.12)',
  focus: 'rgba(88, 166, 255, 0.45)',
  mark: '#ffca28',
  markFg: '#000000',
  syntaxKeyword: '#ff7b72',
  syntaxString: '#a5d6ff',
  syntaxNumber: '#79c0ff',
  syntaxFunc: '#d2a8ff',
  overlay: 'rgba(0, 0, 0, 0.55)',
  shadowSm: '0 1px 2px rgba(0, 0, 0, 0.35)',
  shadowMd: '0 8px 24px rgba(0, 0, 0, 0.45)',
  shadowLg: '0 18px 48px rgba(0, 0, 0, 0.55)',
  scrollbar: 'rgba(255, 255, 255, 0.16)',
  scrollbarHover: 'rgba(255, 255, 255, 0.28)',
}

export const light: Palette = {
  surface0: '#f4f5f7',
  surface1: '#ffffff',
  surface2: '#ffffff',
  surface3: '#eef0f3',
  surfaceActive: 'rgba(9, 105, 218, 0.10)',
  border: 'rgba(15, 23, 42, 0.09)',
  borderStrong: 'rgba(15, 23, 42, 0.18)',
  inputBg: '#ffffff',
  inputBorder: 'rgba(15, 23, 42, 0.16)',
  text1: '#1b1f26',
  text2: '#566070',
  text3: '#78808f',
  textDisabled: 'rgba(27, 31, 38, 0.30)',
  tooltipBg: '#1b1f26',
  tooltipFg: '#ffffff',
  primary: '#0969da',
  primaryHover: '#218bff',
  primaryPressed: '#0757b8',
  primaryFg: '#ffffff',
  primaryBg: 'rgba(9, 105, 218, 0.10)',
  info: '#0b7f8c',
  infoBg: 'rgba(11, 127, 140, 0.10)',
  success: '#1a7f37',
  successBg: 'rgba(26, 127, 55, 0.10)',
  warning: '#9a6700',
  warningBg: 'rgba(154, 103, 0, 0.10)',
  error: '#cf222e',
  errorBg: 'rgba(207, 34, 46, 0.08)',
  focus: 'rgba(9, 105, 218, 0.40)',
  mark: '#ffe58a',
  markFg: '#1b1f26',
  syntaxKeyword: '#cf222e',
  syntaxString: '#0a3069',
  syntaxNumber: '#0550ae',
  syntaxFunc: '#8250df',
  overlay: 'rgba(15, 23, 42, 0.45)',
  shadowSm: '0 1px 2px rgba(15, 23, 42, 0.06)',
  shadowMd: '0 8px 24px rgba(15, 23, 42, 0.10)',
  shadowLg: '0 18px 48px rgba(15, 23, 42, 0.16)',
  scrollbar: 'rgba(15, 23, 42, 0.18)',
  scrollbarHover: 'rgba(15, 23, 42, 0.32)',
}

/** 与主题无关的尺度。字体只用系统字体栈（不打包字体文件，离线便携版零体积）。 */
export const scales = {
  space: { 1: '4px', 2: '8px', 3: '12px', 4: '16px', 5: '20px', 6: '24px', 8: '32px' },
  radius: { sm: '4px', md: '6px', lg: '10px', xl: '14px' },
  fontSize: { xs: '12px', sm: '13px', md: '14px', lg: '16px', xl: '20px', '2xl': '24px' },
  /** 拉丁走 Segoe UI，中文落到系统黑体（雅黑/苹方/鸿蒙/Noto），都不打包 */
  fontSans:
    '"Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "PingFang SC", '
    + '"HarmonyOS Sans SC", "Noto Sans CJK SC", "Hiragino Sans GB", system-ui, sans-serif',
  fontMono:
    '"Cascadia Mono", Consolas, "SF Mono", "Noto Sans Mono CJK SC", monospace',
  // 外壳尺寸（AppShell 与页面骨架共用，改这里即全局生效）
  headerH: '56px',
  siderW: '220px',
  siderCollapsedW: '64px',
  statusbarH: '28px',
  // 层级（naive 弹出层自带 1000+，不与这里冲突）
  z: { sticky: '20', header: '30', statusbar: '40', drawer: '60' },
} as const

/** 兼容旧引用：默认导出暗色板（图表等处若直接 import t，应改为按主题取 palette） */
export const t = dark

/** 十六进制颜色向白/黑混合：amount>0 提亮，<0 压暗（用于派生 hover/pressed） */
export function shade(hex: string, amount: number): string {
  const m = /^#([0-9a-f]{6})$/i.exec(hex)
  if (!m) return hex
  const n = parseInt(m[1], 16)
  const mix = (c: number) => {
    const target = amount > 0 ? 255 : 0
    const v = Math.round(c + (target - c) * Math.min(Math.abs(amount), 1))
    return Math.max(0, Math.min(255, v))
  }
  const r = mix((n >> 16) & 255)
  const g = mix((n >> 8) & 255)
  const b = mix(n & 255)
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1)}`
}
