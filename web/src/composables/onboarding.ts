import { tr } from '../i18n'
/** 首启动线与下一步算法（纯函数，可单测；数据全部来自已有 session/stats）
 *
 * 下一步顺序由业务动线决定（人名杠杆最大），**不由百分比决定**——
 * 人名永远是最低百分比，但不先定人名，对话翻译的不一致成本更高。
 */

export interface CountLike {
  total: number
  translated: number
}

export interface SessionLike {
  hasTranslator: boolean
  currentProject: string
  stats: {
    dialogue?: CountLike
    ui?: CountLike
    names?: CountLike
  }
}

export type NextStep = 'model' | 'project' | 'names' | 'ui' | 'dialogue'
  | 'markup' | 'export' | 'done'

export interface StepMeta {
  key: NextStep
  title: string
  desc: string
  cta: string
  route?: string
}

export const NEXT_STEP_META: Record<NextStep, StepMeta> = {
  model: {
    key: 'model', get title() { return tr('配置 AI 模型') },
    get desc() { return tr('翻译质量与成本都由它决定；DeepSeek / GPT / Claude 等，填 API Key 即可。') },
    get cta() { return tr('配置模型') }, route: '/settings?new=1',
  },
  project: {
    key: 'project', get title() { return tr('新建项目') },
    get desc() { return tr('选择游戏文件夹或上传 zip，自动解包、反编译、保存。') },
    get cta() { return tr('新建项目') }, route: '/projects?dialog=create',
  },
  names: {
    key: 'names', get title() { return tr('人名与角色') },
    get desc() { return tr('人名将用于之后的所有对话翻译，先确定主要角色译名可显著减少不一致。') },
    get cta() { return tr('去翻译人名') }, route: '/names',
  },
  ui: {
    key: 'ui', get title() { return tr('UI 字符串') },
    get desc() { return tr('菜单、按钮等界面文字，量小见效快。') },
    get cta() { return tr('去翻译字符串') }, route: '/strings',
  },
  dialogue: {
    key: 'dialogue', get title() { return tr('对话翻译') },
    get desc() { return tr('建议先试译 10 条确认效果，再批量推进，避免一次性消耗大量 token。') },
    get cta() { return tr('去翻译对话') }, route: '/dialogue',
  },
  markup: {
    key: 'markup', get title() { return tr('修订标记违规译文') },
    get desc() { return tr('有译文破坏了占位标记/标签，导出会保留这些条目的原文——先修掉再导出。') },
    get cta() { return tr('去导出页处理') }, route: '/export',
  },
  export: {
    key: 'export', get title() { return tr('导出游戏') },
    get desc() { return tr('全部就绪。导出前会自动校验标记与未翻译条目。') },
    get cta() { return tr('去导出') }, route: '/export',
  },
  done: {
    key: 'done', get title() { return tr('本项目已完成') },
    get desc() { return tr('全部译文就绪、可导出成品；出新版游戏时可用「更新版本」增量升级。') },
    get cta() { return tr('打开导出目录') },
  },
}

/** 计算下一步：model → project → names → ui → dialogue → markup → export → done */
export function nextStep(s: SessionLike, markupCount = 0): NextStep {
  if (!s.hasTranslator) return 'model'
  if (!s.currentProject) return 'project'
  const n = s.stats.names
  if (n?.total && n.translated < n.total) return 'names'
  const u = s.stats.ui
  if (u?.total && u.translated < u.total) return 'ui'
  const d = s.stats.dialogue
  if (d?.total && d.translated < d.total) return 'dialogue'
  if (markupCount > 0) return 'markup'
  return 'export'
}

export interface ChecklistItem {
  key: string
  title: string
  desc: string
  done: boolean
}

export function checklistRoute(key: string): string {
  if (key === 'project') return '/projects'
  if (key === 'trial') return '/dialogue'
  return NEXT_STEP_META[key as NextStep]?.route ?? '/overview'
}

/** 建项前展示完整流程，建项后跳过没有对应文本的步骤。 */
export function projectChecklist(s: SessionLike, hasPackages: boolean): ChecklistItem[] {
  const items: ChecklistItem[] = [
    { key: 'model', get title() { return tr('配置 AI 模型') }, get desc() { return tr('选择服务商，填写密钥和模型名称，测试连接后保存。') }, done: s.hasTranslator },
    { key: 'project', get title() { return tr('打开或新建项目') }, get desc() { return tr('选择原游戏目录或 ZIP。已有项目包可在项目库导入。') }, done: !!s.currentProject },
  ]
  const { names, ui, dialogue } = s.stats
  if (!s.currentProject || names?.total) items.push({
    key: 'names', get title() { return tr('确认人名与角色') }, get desc() { return tr('先统一角色译名，后续对话会沿用这些名字。') },
    done: !!names?.total && names.translated >= names.total,
  })
  if (!s.currentProject || ui?.total) items.push({
    key: 'ui', get title() { return tr('翻译 UI 字符串') }, get desc() { return tr('先处理菜单和按钮，检查常用词是否一致。') },
    done: !!ui?.total && ui.translated >= ui.total,
  })
  if (!s.currentProject || dialogue?.total) items.push({
    key: 'trial', get title() { return tr('试译对话') }, get desc() { return tr('先试译几条，确认语气、称呼和费用后再批量翻译。') },
    done: (dialogue?.translated ?? 0) > 0,
  })
  items.push({
    key: 'export', get title() { return tr('导出并试运行') }, get desc() { return tr('检查标记和字体，导出后启动游戏，核对菜单和首段对话。') },
    done: hasPackages,
  })
  return items
}

// ---- 关闭状态（localStorage；单机工具，不跨设备同步） ----

const dismissedKey = (project: string) => `rt.onboarding.${project}.dismissed`

export function isChecklistDismissed(project: string): boolean {
  try { return localStorage.getItem(dismissedKey(project)) === '1' } catch { return false }
}

export function setChecklistDismissed(project: string, value: boolean): void {
  try {
    if (value) localStorage.setItem(dismissedKey(project), '1')
    else localStorage.removeItem(dismissedKey(project))
  } catch { /* 隐私模式等：忽略 */ }
}
