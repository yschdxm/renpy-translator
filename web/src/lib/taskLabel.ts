import { tr } from '../i18n'

const TASK_LABELS: Record<string, string> = {
  name: '人名翻译', name_analysis: '人物分析', ui: '字符串翻译',
  dialogue: '对话翻译', analysis: '分析', screener: '内嵌提取审查',
  name_review: '人名关联审查', name_advice: '人名建议', fragment: '片段审查', role: '角色审查',
  graph: '关系图谱', scene: '场景摘要', export_fix: '导出修复',
  style_guide: '风格指南', test: '连接测试', speaker_policy: '说话者策略',
  occurrence: '逐句审查', row: '逐行审查',
}

export function taskLabel(task: string) {
  return Object.hasOwn(TASK_LABELS, task) ? tr(TASK_LABELS[task]) : tr('其他')
}
