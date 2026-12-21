/** 任务 kind 的展示与导航元数据（任务中心 / 错误块 / 状态栏共用）
 *
 * 精确表优先，其次前缀规则；未知 kind 原样显示、不给「打开页面」
 * （避免瞎猜导航）。可重新发起的 kind 单列白名单——重发=按原语义
 * 提交原任务编号，禁止客户端重建范围。 */

export interface KindMeta {
  label?: string
  route?: string
}

const EXACT: Record<string, KindMeta> = {
  'project.create': { label: '创建项目', route: '/projects' },
  'project.import': { label: '导入项目', route: '/projects' },
  'project.update': { label: '更新版本', route: '/projects' },
  'project.delete': { label: '删除项目', route: '/projects' },
  'project.export-zip': { label: '导出项目包', route: '/projects' },
  'texts.translate-all.dialogue': { label: '对话翻译', route: '/dialogue' },
  'texts.translate-all.ui': { label: 'UI 字符串翻译', route: '/strings' },
  'texts.translate-page.dialogue': { label: '翻译本页（对话）', route: '/dialogue' },
  'texts.translate-page.ui': { label: '翻译本页（字符串）', route: '/strings' },
  'names.review': { label: '人名关联审查', route: '/names' },
  'names.refresh-characters': { label: '刷新角色列表', route: '/names' },
  'embedded.scan': { label: '内嵌提取审查', route: '/strings' },
  'embedded.auto': { label: '扫描内嵌文本', route: '/strings' },
  'ui.hints-rebuild': { label: '重建字符串上下文', route: '/strings' },
  'export.game': { label: '导出游戏', route: '/export' },
  'settings.sdk-download': { label: 'SDK 下载', route: '/settings' },
}

/** 前缀规则（mode 藏在 kind 尾部的、实验图谱类） */
function byPrefix(kind: string): KindMeta | undefined {
  if (kind.startsWith('names.translate-all.')) {
    return { label: '人名翻译与分析', route: '/names' }
  }
  if (kind.startsWith('texts.failed-retry.')) {
    const ct = kind.endsWith('.ui') ? 'ui' : 'dialogue'
    return { label: '失败条目重试', route: ct === 'ui' ? '/strings' : '/dialogue' }
  }
  if (kind.startsWith('graph.story')) return { label: '剧情分支图', route: '/story-graph' }
  if (kind.startsWith('graph.relation')) return { label: '人物关系图谱', route: '/relations' }
  return undefined
}

export function jobKindMeta(kind: string): KindMeta {
  return EXACT[kind] ?? byPrefix(kind) ?? {}
}

/** 可重新发起的白名单：返回发起函数，不在白名单返回 null */
export type ReissueFn = () => Promise<unknown>

export function jobReissue(
  kind: string,
  post: <T>(url: string, data?: unknown) => Promise<T>,
  job?: { id: string; status?: string; payload?: Record<string, unknown> | null },
): ReissueFn | null {
  if (!job?.id || job.payload?.resume_version !== 1 ||
      !['failed', 'interrupted'].includes(job.status || '') ||
      !/^(texts\.translate-(all|page)\.(dialogue|ui)|names\.translate-all\.(name|both|analyze))$/.test(kind)) return null
  return () => post(`/api/jobs/${encodeURIComponent(job.id)}/resume`)
}

export function needsNewSelection(kind = '') {
  return /^(texts\.translate-(all|page)|names\.translate-all)\./.test(kind)
}

/** 格式化任务中心/进度弹窗的结构化结果摘要（审查统计与翻译统计）。 */
export function formatJobSummary(result: Record<string, unknown> | null | undefined): string {
  if (!result || typeof result !== 'object') return ''
  const num = (k: string) => (typeof result[k] === 'number' ? (result[k] as number) : null)
  // 审查类任务汇总：人工跳过、缓存复用、实际送审、明确、待判断、失败
  const sent = num('sent')
  if (sent !== null) {
    const parts: string[] = []
    const manual = num('manual_skipped')
    const cached = num('cache_reused')
    const decided = num('decided')
    const manualNeeded = num('manual_needed')
    const failed = num('failed')
    if (manual) parts.push(`人工跳过 ${manual}`)
    if (cached) parts.push(`缓存复用 ${cached}`)
    parts.push(`送审 ${sent}`)
    if (decided !== null) parts.push(`明确 ${decided}`)
    if (manualNeeded !== null) parts.push(`待判断 ${manualNeeded}`)
    if (failed) parts.push(`失败 ${failed}`)
    return parts.join(' · ')
  }
  const translated = num('translated')
  const total = num('total')
  if (translated !== null && total !== null) {
    const stashed = num('stashed') ?? 0
    return stashed
      ? `成功 ${translated}/${total} · 待重试 ${stashed}`
      : `成功 ${translated}/${total}`
  }
  return ''
}
