import { tr, uiLocale } from './index'
import { jobKindMeta } from '../lib/jobMeta'

type TitledJob = { kind?: string | null; label?: string | null }
type FixedTitle = string | [action: string, scope: string]

// 只有服务端生成的 kind + 标题组合才是界面文案。
const EXACT: Record<string, Record<string, FixedTitle>> = {
  'backup.verify': { '校验原游戏备份': ['校验', '原游戏备份'] },
  'embedded.scan': {
    '扫描内嵌文本': '扫描内嵌文本', '提取内嵌文本': '提取内嵌文本',
    'AI 初审': ['预筛', '内嵌文本'], 'AI 精审': ['AI 深度审查', '内嵌文本'], '灰区复核': ['重新核验', '内嵌文本'],
    '应用内嵌文本': ['应用', '内嵌文本'], '撤销内嵌文本处理': ['撤销处理', '内嵌文本'],
    '内嵌文本智能审查': ['AI 智能审查', '内嵌文本'], '内嵌文本深度审查': ['AI 深度审查', '内嵌文本'],
    '内嵌文本单条核对': ['AI 核对本条', '内嵌文本'],
  },
  'graph.story-build': { '构建剧情图': '构建剧情图', '增量更新剧情图': ['更新版本', '剧情分支图'] },
  'graph.relations-build': { '构建人物关系图谱': 'AI 生成关系图谱' },
  'names.prepare': { '准备人名数据': ['正在准备任务', '人名'], '重新扫描人名数据': ['重新扫描', '人名'] },
  'names.refresh-characters': { '重新提取角色': '重新提取角色' },
  'names.review': {
    '人名关联审查': '人名关联审查', '撤销人名审查变更': ['撤销修改', '人名'],
    '人名智能审查': ['AI 智能审查', '人名'], '人名深度审查': ['AI 深度审查', '人名'],
    '人名单条核对': ['AI 核对本条', '人名'],
  },
  'ui.hints-rebuild': { '重建界面文本出处': '重建字符串上下文' },
}

const SUFFIX_TITLES: Record<string, [prefix: string, key: string, closing?: string]> = {
  'backup.attach': ['备份原游戏 ', '备份原游戏'],
  'embedded.auto': ['自动扫描内嵌文本 · ', '扫描内嵌文本'],
  'export.game': ['导出游戏（', '导出游戏', '）'],
  'names.prepare': ['重新扫描人名数据（', '重新扫描', '）'],
  'project.create': ['创建项目 ', '创建项目'],
  'project.delete': ['删除项目 ', '删除项目'],
  'project.export-zip': ['导出项目包 ', '导出项目包'],
  'project.import': ['导入项目 ', '导入项目'],
  'project.update': ['更新项目 ', '更新版本'],
  'settings.sdk-download': ["下载 Ren'Py SDK ", 'SDK 下载'],
}

export function jobNumber(value: string) {
  return new Intl.NumberFormat(uiLocale.value).format(BigInt(value))
}

function qualifiedTitle(action: string, ...details: string[]) {
  const fullWidth = ['ja', 'zh-Hant'].includes(uiLocale.value)
  return fullWidth
    ? `${tr(action)}（${details.join('，')}）`
    : `${tr(action)} (${details.join(', ')})`
}

function textTitle(kind: string, label: string) {
  const typed = /^texts\.(translate-all|translate-page|failed-retry)\.(dialogue|ui)$/.exec(kind)
  if (!typed) return
  const [, operation, content] = typed
  const category = content === 'dialogue' ? '对话' : '字符串'
  const scoped = /^(全部翻译|翻译选中|翻译本页|失败条目重试)（(对话|字符串)，(\d+) 条）$/.exec(label)
  if (scoped && scoped[2] === category) {
    const [, action, , count] = scoped
    const expected = action === '翻译本页' ? 'translate-page' : action === '失败条目重试' ? 'failed-retry' : 'translate-all'
    if (operation === expected) return qualifiedTitle(action, tr(category), `${jobNumber(count)} ${tr('条')}`)
  }
  if (operation !== 'translate-all') return
  const filtered = /^(翻译当前筛选|重试原任务未完成条目)（(\d+) 条）$/.exec(label)
  if (filtered) {
    const action = filtered[1] === '翻译当前筛选' ? filtered[1] : '重试未完成条目'
    return qualifiedTitle(action, `${jobNumber(filtered[2])} ${tr('条')}`)
  }
  const character = /^翻译角色台词（([\s\S]+)，(\d+) 条）$/.exec(label)
  if (character) return qualifiedTitle('翻译指定角色', character[1], `${jobNumber(character[2])} ${tr('条')}`)
}

const NAME_TITLES: Record<string, [full: string, category: string, selectedAction: string]> = {
  'names.translate-all.both': ['全部翻译+分析', '人名', '翻译+分析'],
  'names.translate-all.name': ['全部翻译', '人名', '翻译选中'],
  'names.translate-all.analyze': ['全部分析', '角色', '仅分析'],
}

function nameTitle(kind: string, label: string) {
  if (!Object.hasOwn(NAME_TITLES, kind)) return
  const [action, category, selectedAction] = NAME_TITLES[kind]
  if (label === `${action}（${category}）`) return qualifiedTitle(action, tr(category))
  const selected = /^选中(.+)（(人名|角色)） · (\d+) 人$/.exec(label)
  if (selected && selected[1] === action.slice(2) && selected[2] === category) {
    return qualifiedTitle(selectedAction, tr(category), `${jobNumber(selected[3])} ${tr('人')}`)
  }
}

export function jobTitle(job: TitledJob | null | undefined): string {
  const kind = job?.kind ?? ''
  const label = job?.label
  if (!label) return jobKindMeta(kind).label || tr('任务')
  if (uiLocale.value === 'zh-Hans') return label
  if (kind === 'backup.verify' && label.startsWith('校验原游戏备份 · ')) {
    return qualifiedTitle('校验', tr('原游戏备份'), label.slice('校验原游戏备份 · '.length))
  }

  const suffix = Object.hasOwn(SUFFIX_TITLES, kind) ? SUFFIX_TITLES[kind] : undefined
  if (suffix) {
    const [prefix, action, closing] = suffix
    if (label.startsWith(prefix) && (!closing || label.endsWith(closing))) {
      const name = label.slice(prefix.length, closing ? -closing.length : undefined)
      if (name) return qualifiedTitle(action, name)
    }
  }

  const titles = Object.hasOwn(EXACT, kind) ? EXACT[kind] : undefined
  if (titles && Object.hasOwn(titles, label)) {
    const title = titles[label]
    return typeof title === 'string' ? tr(title) : qualifiedTitle(title[0], tr(title[1]))
  }
  return textTitle(kind, label) ?? nameTitle(kind, label) ?? label
}
