import { afterEach, describe, expect, it } from 'vitest'
import { applyPreferences, tr } from '../src/i18n'
import { jobActivityLabel } from '../src/i18n/jobActivityLabels'
import { jobStage } from '../src/i18n/jobStage'
import { jobTitle } from '../src/i18n/jobTitle'

const locales = Object.keys(import.meta.glob('../src/i18n/locales/*.json'))
  .map(path => path.split('/').at(-1)!.slice(0, -5))

afterEach(() => applyPreferences({ ui_locale: 'zh-Hans' }))

describe('saved job titles', () => {
  it('keeps the original Simplified Chinese title and covers all 40 other locale packs', async () => {
    const text = { kind: 'texts.translate-all.ui', label: '全部翻译（字符串，921 条）' }
    const names = { kind: 'names.translate-all.both', label: '全部翻译+分析（人名）' }
    expect(jobTitle(text)).toBe(text.label)
    expect(jobTitle(names)).toBe(names.label)
    expect(locales).toHaveLength(40)

    for (const locale of locales) {
      await applyPreferences({ ui_locale: locale })
      expect(jobTitle(text), locale).toContain(tr('全部翻译'))
      expect(jobTitle(text), locale).toContain(tr('字符串'))
      expect(jobTitle(text), locale).toContain(new Intl.NumberFormat(locale).format(921))
      expect(jobTitle(text), locale).not.toBe(text.label)
      expect(jobTitle(names), locale).toContain(tr('全部翻译+分析'))
      expect(jobTitle(names), locale).toContain(tr('人名'))
      expect(jobTitle(names), locale).not.toBe(names.label)
      for (const label of ['思考', '思考摘要', '模型思考中', '生成中', '正在接收响应', '调用工具', '重试中']) {
        expect(jobActivityLabel(label, locale), `${locale}: ${label}`).toBeTruthy()
      }
    }
  })

  it.each([
    ['texts.translate-page.dialogue', '翻译本页（对话，28 条）', 'Translate this page (Dialogue, 28 entries)'],
    ['texts.translate-all.ui', '翻译选中（字符串，12 条）', 'Translate selected (Strings, 12 entries)'],
    ['texts.translate-all.ui', '翻译当前筛选（17 条）', 'Translate filtered results (17 entries)'],
    ['texts.translate-all.dialogue', '翻译角色台词（取消，开始（测试），27 条）', 'Translate by character (取消，开始（测试）, 27 entries)'],
    ['texts.translate-all.dialogue', '重试原任务未完成条目（2 条）', 'Retry unfinished entries (2 entries)'],
    ['texts.failed-retry.ui', '失败条目重试（字符串，99 条）', 'Retry failed entries (Strings, 99 entries)'],
    ['names.translate-all.analyze', '全部分析（角色）', 'Analyze all (Character)'],
    ['names.translate-all.both', '选中翻译+分析（人名） · 3 人', 'Translate and analyze (Names, 3 characters)'],
    ['project.create', '创建项目 取消 $&', 'Create Project (取消 $&)'],
    ['export.game', '导出游戏（翻译（测试））', 'Export Game (翻译（测试）)'],
    ['names.review', '人名关联审查', 'Review name links'],
  ])('localizes the saved label of %s while preserving dynamic data', async (kind, label, expected) => {
    await applyPreferences({ ui_locale: 'en' })
    expect(jobTitle({ kind, label })).toBe(expected)
  })

  it('preserves custom titles and uses type or task labels for records without a title', async () => {
    await applyPreferences({ ui_locale: 'en' })
    expect(jobTitle({ kind: 'project.create', label: '取消' })).toBe('取消')
    expect(jobTitle({ kind: 'custom', label: '全部翻译（字符串，921 条）' })).toBe('全部翻译（字符串，921 条）')
    expect(jobTitle({ kind: 'texts.translate-all.ui', label: '全部翻译（对话，921 条）' })).toBe('全部翻译（对话，921 条）')
    expect(jobTitle({ kind: 'texts.translate-all.dialogue', label: '自定义翻译（对话，921 条）' })).toBe('自定义翻译（对话，921 条）')
    expect(jobTitle({ kind: 'project.create', label: '' })).toBe('Create Project')
    expect(jobTitle(undefined)).toBe('Task')
  })

  it('localizes known progress formats while preserving names and unknown stages', async () => {
    await applyPreferences({ ui_locale: 'en' })
    expect(jobStage('已处理 4/10，成功 3，待重试 1')).toBe('Processed 4/10 · Success 3 · Retry pending 1')
    expect(jobStage('已核验 4/10（第 2 批）')).toBe('Validate 4/10 (Batch 2)')
    expect(jobStage('正在翻译+分析... (1/3) 暂停 · 跳过')).toBe('Translate and analyze… (1/3) 暂停 · 跳过')
    expect(jobStage('正在解析源码... (4/10)')).toBe('Scan source code... (4/10)')
    expect(jobStage('正在校验原游戏备份… (1/3 MiB)')).toBe('Validate… (1/3 MiB)')
    expect(jobStage('模拟阶段')).toBe('模拟阶段')
    expect(jobStage(null)).toBe('')
  })
})
