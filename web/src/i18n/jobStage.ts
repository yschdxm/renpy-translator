import { tr, uiLocale } from './index'
import { jobNumber } from './jobTitle'

const STAGE_KEYS: Record<string, string> = {
  '正在统计原游戏文件': '游戏文件',
  '正在写入新版对话': '对话',
  '正在写入新版界面文本': '保存',
  '正在核对翻译层条目': '翻译表匹配',
  '正在整理复核记录': '保存',
  '正在整理剧情节点': '剧情分支图',
  '正在整理剧情连线': '剧情分支图',
  '正在整理场景数据': '场景',
  '正在整理场景连线': '场景',
  '正在核对翻译表条目': '翻译表匹配',
  '正在删除项目文件': '删除项目',
  '正在解析剧情脚本': '扫描源码',
  '正在定位字符串上下文': '扫描源码',
  '正在扫描翻译模板': '扫描源码',
  '正在核验源码': '扫描源码',
  '正在反编译脚本': '扫描源码',
  '正在校验源码位置': '扫描源码',
  '正在解析翻译文件': '扫描源码',
  '正在扫描角色定义': '重新提取角色',
  '正在匹配说话人': '重新提取角色',
  '正在整理角色': '重新提取角色',
  '正在匹配界面文本出处': '翻译表匹配',
  '正在整理语言样本': '项目语言',
  '正在离线检测原文语言': '项目语言',
  '正在复制附加资源': '复制',
  '正在还原 Android 资源': '复制',
  '正在解压原游戏包': '解包',
  '正在解压项目包': '解包',
  '正在解压游戏文件': '解包',
  '正在解压 SDK': '解包',
  '正在解包游戏资源': '解包',
  '正在读取嵌套包': '解包',
  '正在检查归档条目': '校验',
  '正在核对失败记录': '校验',
  '正在核对撤销分组': '校验',
  '正在统计游戏文件': '游戏文件',
  '正在备份原始脚本': '存储与备份',
  '正在备份当前项目': '存储与备份',
  '正在打包项目': '导出项目包',
  '正在扫描内嵌插值文本': '扫描内嵌文本',
  '正在扫描模块内嵌文本': '扫描内嵌文本',
  '正在合并内嵌文本': '扫描内嵌文本',
  '正在核对内嵌文本': '扫描内嵌文本',
  '正在保存内嵌文本选择': '保存',
  '正在保存角色结果': '保存',
  '正在写入内嵌翻译表': '保存',
  '正在更新失败暂存记录': '保存',
  '正在保存审查结果': '保存',
  '正在撤销内嵌文本处理': '撤销',
  '正在检查人名数据状态': '人名审查',
  '正在按新请求重新核验人名数据': '人名审查',
  '正在读取人名变更': '人名审查',
  '正在核对人名建议': '人名审查',
  '正在核对人名模板': '人名审查',
  '正在核验人名关联': '人名审查',
  '正在匹配人名': '人名审查',
  '正在统计角色提及': '人名审查',
  '正在整理审查结果': '人名审查',
  '正在汇总审查分类': '人名审查',
  '正在读取审查文本': '人名审查',
  '正在收集剧情事件': '剧情分支图',
  '正在收集剧情地点': '剧情分支图',
  '正在收集界面导航': '剧情分支图',
  '正在映射剧情节点': '剧情分支图',
  '正在映射剧情连线': '剧情分支图',
  '正在聚合剧情场景': '剧情分支图',
  '正在合成场景缩略图': '场景',
  '正在整理场景缩略图': '场景',
  '正在索引图像变换': '场景',
  '正在索引图像定义': '场景',
  '正在索引场景图片': '场景',
  '正在收集引擎立绘': '引擎渲染（实验）',
  '正在收集渲染截图': '引擎渲染（实验）',
  '正在运行引擎渲染': '引擎渲染（实验）',
  '正在渲染引擎立绘': '引擎渲染（实验）',
  '正在合并同场关系': '人物关系图谱',
  '正在整理人物关系': '人物关系图谱',
  '正在统计角色同场关系': '人物关系图谱',
  '正在整理阵营': '阵营',
  '正在整理角色资料': '角色',
  '正在匹配角色立绘': '角色',
  '正在解析角色立绘': '角色',
  '正在分析角色': '角色分析',
  '正在合并角色分析': '角色分析',
  '正在补充分析': '角色分析',
  '正在统计角色台词': '台词数',
  '正在更新角色台词数': '台词数',
  '正在统计项目台词词频': '角色语料',
  '正在去重和抽样': '自动抽样台词',
  '正在翻译人名': '翻译人名',
  '正在自动重试': '重试',
  '正在重试': '重试',
  '正在处理拆分批次': '批次',
  '正在继承对话翻译': '对话',
  '正在读取对话翻译': '对话',
  '正在继承界面翻译': '翻译',
  '正在读取界面翻译': '翻译',
  '已核验人名关联': '人名审查',
  '角色与疑似新名审查': '角色与新名建议',
  '已跳过，角色已处理': '已跳过',
  '本地规则初筛（不调用模型）': '本地规则',
  'AI 初审': 'AI 智能审查',
  'AI 精审': 'AI 深度审查',
  '灰区复核': '重新核验',
  '规则分流': '规则匹配',
  '保存判定': '保存',
  '粗筛': 'AI 智能审查',
  '精审·双跑': 'AI 深度审查',
  '精审·决胜': '重新核验',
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
  '正在打包': '导出游戏',
  '正在打包导出结果': '导出游戏',
  '正在解压原包': '解包',
  '正在核对原包': '校验',
  '正在合并原包': '复制',
  '正在还原游戏原始文件': '恢复',
  '正在核对脚本': '校验',
  '正在记录游戏目录校验值': '校验',
  '正在记录导出快照校验值': '校验',
  '正在核对游戏目录': '校验',
  '正在核对导出快照': '校验',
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
  const tail = raw.slice(bare.length)
  const review = /^(本地规则初筛（不调用模型）|AI 初审|灰区复核|AI 精审|内嵌文本) · (规则分流|保存判定|粗筛|精审·双跑|精审·决胜)(?:（批）|·第 (\d+) 票)?$/.exec(bare)
  if (review) {
    const unit = review[3] ? ' ' + jobNumber(review[3]) : bare.endsWith('（批）') ? ' · ' + tr('批次') : ''
    return tr(STAGE_KEYS[review[1]] || review[1]) + ' · ' + tr(STAGE_KEYS[review[2]]) + unit + tail
  }
  if (bare === '正在读取 SDK 归档') return tr('解包') + ' · SDK' + tail
  if (bare === '正在复制 SDK 文件') return tr('复制') + ' · SDK' + tail
  if (bare === '正在生成 SDK 翻译模板') return tr('任务准备中') + ' · SDK' + tail
  const tool = /^正在(检查|校验|解压) (RAPT|JDK|Android SDK(?: Platform| Build-Tools)?|APK|(?:intellij-core|kotlin-compiler)\.(?:pom|jar))$/.exec(bare)
  if (tool) return tr(tool[1] === '解压' ? '解包' : '校验') + ' ' + tool[2] + tail
  const platform = /^正在(生成|打包) (PC|macOS|Android)(?: 模板)?$/.exec(bare)
  if (platform) return tr(platform[1] === '生成' ? '任务准备中' : '按平台打包') + ' · ' + platform[2] + tail
  if (bare === '正在运行 RAPT 和 Gradle') return 'RAPT / Gradle · ' + tr('运行中') + tail
  if (bare === '正在准备 Android 签名') return 'Android · ' + tr('任务准备中') + tail
  if (bare === '正在准备 RAPT') return 'RAPT · ' + tr('任务准备中') + tail
  if (bare === '正在签名 APK') return 'apksigner · ' + tr('运行中') + tail
  if (bare === '正在校验 APK 签名') return tr('校验') + ' · apksigner' + tail
  if (bare === '正在组装应用壳' || bare === '正在保留 macOS 应用壳') return tr('复制') + ' · macOS' + tail
  if (bare === '正在复制游戏文件') return tr('复制') + ' · ' + tr('游戏文件') + tail
  if (bare === '正在复制字体') return tr('复制') + ' · ' + tr('字体') + tail
  if (/^正在复制 Android SDK (Platform|Build-Tools)$/.test(bare)) return tr('复制') + raw.slice('正在复制'.length)
  if (bare === '正在复制 Android 资源') return tr('复制') + ' · Android' + tail
  if (bare === '正在写入资源分卷') return tr('导出') + ' · Android' + tail
  if (bare === '正在打包资源分卷') return tr('导出') + ' · ZIP' + tail
  return tr(raw)
}

/** 进度事件储存原值。只解读已知格式，角色名和附带的文件名按原值显示。 */
export function jobStage(stage: string | null | undefined): string {
  if (!stage || uiLocale.value === 'zh-Hans') return stage ?? ''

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
      + (step ? ' · ' + jobStage(step) : '')
  }
  const named = /^正在(翻译\+分析|翻译|分析)\.\.\. \((\d+)\/(\d+)\) ([\s\S]+)$/.exec(stage)
  if (named) {
    const [, action, done, total, name] = named
    return `${tr(action)}… (${jobNumber(done)}/${jobNumber(total)}) ${name}`
  }
  const reviewBatch = /^(.+?)（第 (\d+) 批完成）$/.exec(stage)
  if (reviewBatch) return jobStage(reviewBatch[1]) + ' · ' + tr('批次') + ' ' + jobNumber(reviewBatch[2])
  const counted = /^(.+?) (\([\d.]+(?:\/[\d.]+)? (?:MiB|KiB|B|s)\)|\(\d+\/\d+\)|\d+\/\d+)$/.exec(stage)
  if (counted) return `${stageLabel(counted[1])} ${counted[2]}`
  return stageLabel(stage)
}
