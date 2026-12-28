import { tr, uiLocale } from './index'
import { jobNumber } from './jobTitle'

const STAGE_KEYS: Record<string, string> = {
  '正在翻译': '翻译',
  '正在保存': '保存',
  '正在解析源码': '扫描源码',
  '正在扫描源码中的内嵌文本': '扫描内嵌文本',
  '正在备份原始游戏': '备份原游戏',
  '正在校验原游戏备份': '校验',
  '正在计算原游戏备份校验值': '校验',
  '正在解压原游戏备份': '解包',
  '正在备份项目数据': '为项目补备份',
  '正在导入项目': '导入项目',
  '正在下载 SDK': 'SDK 下载',
  '正在校验导出结果': '编译校验',
  '人名初审': 'AI 智能审查',
  '人名精审': 'AI 深度审查',
  '人名独立核实': '重新核验',
  '单条精审': 'AI 核对本条',
  '人名审查完成': '已完成',
}

function stageLabel(raw: string) {
  const bare = raw.replace(/(?:\.{3}|…)$/, '')
  if (Object.hasOwn(STAGE_KEYS, bare)) return tr(STAGE_KEYS[bare]) + raw.slice(bare.length)
  return tr(raw)
}

/** 进度事件储存原值。只解读已知格式，角色名和附带的文件名按原值显示。 */
export function jobStage(stage: string | null | undefined): string {
  if (!stage || uiLocale.value === 'zh-Hans') return stage ?? ''

  const processed = /^已处理 (\d+)\/(\d+)，成功 (\d+)，待重试 (\d+)(?:（第 (\d+) 批 · (\d+) 条）)?$/.exec(stage)
  if (processed) {
    const [, done, total, success, retry, batch, size] = processed
    const counts = `${tr('已处理')} ${jobNumber(done)}/${jobNumber(total)} · ${tr('成功')} ${jobNumber(success)} ${tr('· 待重试')} ${jobNumber(retry)}`
    return batch ? `${counts} (${tr('批次')} ${jobNumber(batch)} · ${jobNumber(size)} ${tr('条')})` : counts
  }
  const verified = /^已核验 (\d+)\/(\d+)（第 (\d+) 批）$/.exec(stage)
  if (verified) {
    const [, done, total, batch] = verified
    return `${tr('校验')} ${jobNumber(done)}/${jobNumber(total)} (${tr('批次')} ${jobNumber(batch)})`
  }
  const named = /^正在(翻译\+分析|翻译|分析)\.\.\. \((\d+)\/(\d+)\) ([\s\S]+)$/.exec(stage)
  if (named) {
    const [, action, done, total, name] = named
    return `${tr(action)}… (${jobNumber(done)}/${jobNumber(total)}) ${name}`
  }
  const counted = /^(.+?) (\(\d+\/\d+(?: (?:MiB|B))?\)|\d+\/\d+)$/.exec(stage)
  if (counted) return `${stageLabel(counted[1])} ${counted[2]}`
  return stageLabel(stage)
}
