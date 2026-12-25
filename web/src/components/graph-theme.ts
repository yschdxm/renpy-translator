/** 图可视化统一主题：从当前主题 palette 派生（深浅两套）
 *
 *  GT / CATEGORY_META / FACTION_PALETTE 都是响应式对象，主题切换时原地更新；
 *  图页监听 useThemeStore().resolved 后重绘（setOption 重建），模板里的图例
 *  直接跟着响应式刷新。色值只来自 theme/tokens.ts，不在这里另造一套。
 */
import { tr } from '../i18n'
import { reactive, watch } from 'vue'
import { dark, type Palette } from '../theme/tokens'
import { useThemeStore } from '../theme/theme'

function graphTokens(p: Palette) {
  return {
    bg: p.surface0,
    card: p.surface1,
    border: p.borderStrong,
    borderLight: p.border,
    primary: p.primary,      // 入口/全译
    info: p.info,            // menu 分支/选中
    warning: p.warning,      // 条件分支/部分译
    error: p.error,          // 未决跳转
    muted: p.text3,          // call 边/次级
    ending: p.warning,       // 结局（描边用同色相的深一档）
    text: p.text1,
    text2: p.text2,
    text3: p.text3,
    track: p.surface3,       // 进度条轨道/头像底
    radius: '8px',
    shadow: p.shadowSm,
    shadowHover: p.shadowMd,
  }
}

type GraphTokens = ReturnType<typeof graphTokens>

/** 关系分类配色：暗色背景上的高辨识度版本；亮色用同色相的深一档 */
const CATEGORY_COLORS = {
  dark: {
    family: '#f17c67', romantic: '#f759ab', friendly: '#63e2b7', hostile: '#9254de',
    master_servant: '#d3a637', work: '#70c0e8', other: '#8a8a95', cooccur: '#4c4c55',
  },
  light: {
    family: '#e0563c', romantic: '#e0409a', friendly: '#0a9d76', hostile: '#7a3fd0',
    master_servant: '#b3861a', work: '#2b7fd4', other: '#6b7482', cooccur: '#b8bec9',
  },
} as const

const CATEGORY_LABELS: Record<string, string> = {
  family: '亲属', romantic: '恋爱', friendly: '友好', hostile: '敌对',
  master_servant: '主从', work: '职业', other: '其他', cooccur: '共同出场',
}

const FACTION_COLORS = {
  dark: [
    '#70c0e8', '#63e2b7', '#f2c97d', '#f759ab', '#9254de', '#2ab0a5',
    '#e88080', '#a0845e', '#7f8c9b', '#c687e0', '#4fc3f7', '#d4b445',
  ],
  light: [
    '#2b7fd4', '#0a9d76', '#c08a1e', '#e0409a', '#7a3fd0', '#1f9a90',
    '#d64545', '#8a6a3f', '#5f6c7b', '#a85fc8', '#2a9bd6', '#b89a2e',
  ],
} as const

export const GT: GraphTokens = reactive(graphTokens(dark)) as GraphTokens

export const CATEGORY_META = reactive<Record<string, { color: string; label: string }>>(
  Object.fromEntries(Object.entries(CATEGORY_LABELS).map(([k, label]) =>
    [k, { color: CATEGORY_COLORS.dark[k as keyof typeof CATEGORY_COLORS.dark], get label() { return tr(label) } }])))

export const FACTION_PALETTE = reactive<string[]>([...FACTION_COLORS.dark])

// 图页 chunk 懒加载时 pinia 已就绪；拿不到 store 就保持暗色默认值
try {
  const theme = useThemeStore()
  watch(() => theme.palette, (p) => {
    const isDark = theme.resolved === 'dark'
    Object.assign(GT, graphTokens(p))
    for (const k of Object.keys(CATEGORY_LABELS)) {
      CATEGORY_META[k].color = CATEGORY_COLORS[isDark ? 'dark' : 'light'][k as keyof typeof CATEGORY_COLORS.dark]
    }
    FACTION_PALETTE.splice(0, FACTION_PALETTE.length, ...FACTION_COLORS[isDark ? 'dark' : 'light'])
  }, { immediate: true })
} catch { /* 无 pinia 环境（单测等）：保持暗色 */ }

export interface SceneSpeaker { variable: string; name: string; hasAvatar: boolean }
