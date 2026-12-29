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
  if (bare.startsWith('正在下载 ')) return tr('下载') + raw.slice('正在下载'.length)
  return tr(raw)
}

/** 进度事件储存原值。只解读已知格式，角色名和附带的文件名按原值显示。 */
export function jobStage(stage: string | null | undefined): string {
  if (!stage || uiLocale.value === 'zh-Hans') return stage ?? ''

  const tool = /^正在(?:检查|校验) (RAPT|JDK|Android SDK|APK)(?:\.{3}|…)$/.exec(stage)
  if (tool) return tr('校验') + ' ' + tool[1] + '…'
  const action = stage.replace(/\.{3}$/, '…')
  if (action === '正在运行 RAPT 和 Gradle…') return 'RAPT / Gradle · ' + tr('运行中')
  if (action === '正在准备 Android 签名…') return 'Android · ' + tr('任务准备中')
  if (action === '正在准备 RAPT…') return 'RAPT · ' + tr('任务准备中')
  if (action === '正在打包 Android…') return tr('按平台打包') + ' · Android'
  if (action === '正在签名 APK…') return 'apksigner · ' + tr('运行中')

  const processed = /^已处理 (\d+)\/(\d+)，成功 (\d+)，待重试 (\d+)(?:（第 (\d+) 批(?: · (\d+) 条|，成功 (\d+)\/(\d+))）)?$/.exec(stage)
  if (processed) {
    const [, done, total, success, retry, batch, size, saved, requested] = processed
    const counts = `${tr('已处理')} ${jobNumber(done)}/${jobNumber(total)} · ${tr('成功')} ${jobNumber(success)} ${tr('· 待重试')} ${jobNumber(retry)}`
    if (saved) return `${counts} (${tr('批次')} ${jobNumber(batch)} · ${tr('成功')} ${jobNumber(saved)}/${jobNumber(requested)})`
    return batch ? `${counts} (${tr('批次')} ${jobNumber(batch)} · ${jobNumber(size)} ${tr('条')})` : counts
  }
  const verified = /^已核验 (\d+)\/(\d+)（第 (\d+) 批(?:，成功 (\d+)\/(\d+)，累计未译出 (\d+) 条)?）$/.exec(stage)
  if (verified) {
    const [, done, total, batch, saved, requested, retry] = verified
    const prefix = `${tr('校验')} ${jobNumber(done)}/${jobNumber(total)} (${tr('批次')} ${jobNumber(batch)}`
    return saved ? `${prefix} · ${tr('成功')} ${jobNumber(saved)}/${jobNumber(requested)}) ${tr('· 待重试')} ${jobNumber(retry)}` : prefix + ')'
  }
  const batch = /^(自动重试)?第 (\d+) 批，(?:(?:开始(翻译|重试) )?(\d+) 条|成功 (\d+)\/(\d+))$/.exec(stage)
  if (batch) {
    const [, retry, n, action, count, saved, total] = batch
    const prefix = `${retry ? tr('重试') + ' · ' : ''}${tr('批次')} ${jobNumber(n)} · `
    return prefix + (count ? `${tr(action || '翻译')} ${jobNumber(count)}` : `${tr('成功')} ${jobNumber(saved)}/${jobNumber(total)}`)
  }
  const completed = /^已完成 (\d+)\/(\d+)$/.exec(stage)
  if (completed) return `${tr('已完成')} ${jobNumber(completed[1])}/${jobNumber(completed[2])}`
  const role = /^角色 (\d+)\/(\d+) · (#\d+) · (仅翻译|仅分析|翻译并分析)(?: · (.+))?$/.exec(stage)
  if (role) {
    const [, index, total, id, action, step] = role
    return `${tr('角色')} ${jobNumber(index)}/${jobNumber(total)} · ${id} · ${tr(action === '翻译并分析' ? '翻译+分析' : action)}`
      + (step ? ' · ' + stageLabel(step) : '')
  }
  const named = /^正在(翻译\+分析|翻译|分析)\.\.\. \((\d+)\/(\d+)\) ([\s\S]+)$/.exec(stage)
  if (named) {
    const [, action, done, total, name] = named
    return `${tr(action)}… (${jobNumber(done)}/${jobNumber(total)}) ${name}`
  }
  const counted = /^(.+?) (\([\d.]+(?:\/[\d.]+)? (?:MiB|KiB|B)\)|\(\d+\/\d+\)|\d+\/\d+)$/.exec(stage)
  if (counted) return `${stageLabel(counted[1])} ${counted[2]}`
  return stageLabel(stage)
}
