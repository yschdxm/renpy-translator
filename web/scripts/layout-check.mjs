#!/usr/bin/env node
/**
 * 列表末行可见性回归检查（issue #6：窗口最大化后 50 行列表最后一行只露一条）
 *
 * 背景：sticky 的参考矩形是滚动容器的「内容盒」（不含 padding），分页吸底
 * 一旦用非零 bottom，滚到最底时就会被永久上推并压住表格尾部。这里用真实
 * 浏览器量几何，逐页断言「最后一行完整可见、分页器在状态栏之上」。
 *
 * 用法（需先启动隔离服务，并指定有列表数据的测试项目）：
 *   node scripts/layout-check.mjs [baseUrl] --project=sample [--channel=msedge|chrome|]
 *   node scripts/layout-check.mjs [baseUrl] --fixture --names-only
 *   npm run check:layout -- http://127.0.0.1:7861 --project=sample
 *
 * 浏览器：默认走本机已装的 Edge（channel=msedge，免下载浏览器）；传
 * --channel= 用 playwright-core 自带的 Chromium（需 npx playwright install）。
 */
import { chromium } from 'playwright-core'

const args = process.argv.slice(2)
const base = (args.find((a) => a.startsWith('http')) || 'http://127.0.0.1:7861').replace(/\/$/, '')
const channelArg = args.find((a) => a.startsWith('--channel='))
const channel = channelArg ? channelArg.split('=')[1] : (process.platform === 'win32' ? 'msedge' : '')

// 仅对隔离样本校验。每个页面等待其独有的控件、数据或空状态。
const ROUTES = {
  '/projects': '重命名',
  '/preferences': '重新运行向导',
  '/logs': '跟随最新日志',
  '/jobs': '关闭进度框不会停止任务，历史记录在刷新后仍然保留',
  '/translation': '风格指南',
  '/overview': '最近任务',
  '/project-language': '项目语言与翻译层',
  '/settings': '已激活',
  '/paths': '数据目录',
  '/fonts': '添加字体',
  '/font-config': '默认替换字体',
  '/schedule': '还没有定时任务',
  '/backups': '没有符合条件的原游戏备份',
  '/mcp-access': '启用',
  '/prompts': '全部恢复默认',
  '/sponsor': '请作者喝杯奶茶',
  '/export': '开始导出',
  '/story-graph': '尚未构建剧情图',
  '/relations': '尚未生成人物关系图谱',
}
const PAGES = ['/strings', '/dialogue', '/glossary', '/names']
if (args.includes('--fixture')) PAGES.push('/usage')
// 1707×900 ≈ 2560×1380 最大化（150% 缩放）；1280×800 常见窗口；1100×700 = run.py 的 min_size
const VIEWPORTS = [
  { width: 1707, height: 900 },
  { width: 1426, height: 862 },
  { width: 1318, height: 862 }, // 1318 × 893 桌面窗口扣除标题栏
  { width: 1280, height: 800 },
  { width: 1100, height: 700 },
]

/** 在页面里量几何：滚到最底后各元素的上下边与遮挡判定 */
function measure() {
  const raf = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))
  // 页面骨架（PageShell）：head 工具栏 / body 唯一滚动区 / foot 分页条；状态栏在流内
  const sc = document.querySelector('.page-shell__body')
  const pager = document.querySelector('.page-shell__foot')
  const head = document.querySelector('.page-shell__head')
  const bar = document.querySelector('.app-statusbar')
  const rows = document.querySelectorAll('.n-data-table-tbody .n-data-table-tr, .usage-requests tbody tr')
  if (!sc || !pager || !head || !bar || !rows.length) return { skip: '页面缺少骨架槽位/状态栏/数据行' }
  const box = (el) => { const b = el.getBoundingClientRect(); return { top: b.top, bottom: b.bottom } }
  sc.scrollTop = sc.scrollHeight
  return raf().then(() => {
    const last = rows[rows.length - 1]
    const lb = box(last)
    const pb = box(pager)
    const bb = box(bar)
    // 最后一行中心点实际命中谁：被分页器/状态栏盖住时命中的是它们
    // （只看这两类遮挡物——升级后的更新日志弹窗等模态层与布局无关）
    const lrect = last.getBoundingClientRect()
    const hit = document.elementFromPoint((lrect.left + lrect.right) / 2, (lb.top + lb.bottom) / 2)
    const cover = hit && hit.closest('.page-shell__foot, .app-statusbar')
    return {
      rows: rows.length,
      overflow: head.scrollWidth > head.clientWidth + 1,
      scrolledToEnd: sc.scrollTop >= sc.scrollHeight - sc.clientHeight - 1,
      lastRowBottom: lb.bottom,
      pagerTop: pb.top,
      pagerBottom: pb.bottom,
      headBottom: box(head).bottom,
      headTop: box(head).top,
      statusBarTop: bb.top,
      lastRowNotCovered: !cover,
    }
  })
}

async function checkGameExport(page) {
  const view = page.locator('.export-view')
  const review = view.locator('.review')
  const action = review.getByRole('button')
  await review.getByText('sample-translated.zip').waitFor({ timeout: 9000 })
  const platform = view.locator('input[value="platform"]')
  await platform.focus()
  await page.keyboard.press('Space')
  if (!await action.isDisabled()) throw new Error('平台未选时可以提交')
  const pc = view.locator('.platforms .n-checkbox').filter({ hasText: 'Windows' })
  const android = view.locator('.platforms .n-checkbox').filter({ hasText: 'Android' })
  await pc.click()
  await android.click()
  await view.locator('.android summary').click()
  await view.getByRole('textbox', { name: 'applicationId' }).fill('org.example.sample')
  if (!await action.isEnabled() || !await review.getByText('Android', { exact: true }).isVisible()
      || !await review.getByText('PC', { exact: true }).isVisible()) throw new Error('成品列表未跟随平台选择')
  if (await page.locator('.page-shell__body, .export-view .n-card, .export-view .n-radio-group')
    .evaluateAll(els => els.some(el => el.scrollWidth > el.clientWidth + 1)))
    throw new Error('导出设置横向越界')
  // 只检查按钮能否点击，不提交导出或下载 SDK。
  await action.click({ trial: true, timeout: 5000 })
  await android.click()
  await pc.click()
  if (!await action.isDisabled() || await view.locator('.android').count() || await review.getByText('sample-translated.zip').count())
    throw new Error('清空平台后回退到了单包导出或保留了 Android 表单')
  await view.locator('input[value="original"]').check()
  await review.getByText('sample-translated.zip').waitFor()
}

const qualityPages = { '/names': 'name', '/strings': 'ui', '/dialogue': 'dialogue', '/export': 'ui', '/overview': 'name' }
const qualityWidths = [1100, 1280, 1707]
let qualityChecks = 0

async function checkQuality(page, path, theme, width) {
  // 这些场景只读。即使界面误发保存或重译，也不允许请求到达服务端。
  const mutations = /\/api\/sessions\/[^/]+\/(quality|texts|names)\//
  const unexpected = []
  const guard = route => {
    const request = route.request()
    if (request.method() === 'GET') return route.fallback()
    unexpected.push(request.method() + ' ' + new URL(request.url()).pathname)
    return route.abort()
  }
  await page.route(mutations, guard)
  try {
    await inspectQuality(page, path, theme, width)
    if (path === '/export') {
      await page.getByRole('button', { name: '逐条修订', exact: true }).click()
      const conflict = page.getByRole('dialog', { name: '修订同名冲突', exact: true })
      await conflict.getByText('Harbor 61', { exact: true }).waitFor()
      const input = conflict.getByRole('textbox', { name: '条目译文 #61', exact: true })
      await conflict.locator('.selection-bar').getByRole('checkbox').click()
      await conflict.getByRole('button', { name: 'AI 重译 (1)', exact: true }).waitFor()
      await input.fill('暂存的同名条目')
      if (!await conflict.getByRole('button', { name: 'AI 重译' }).isDisabled()) {
        throw new Error('同名冲突草稿允许直接重译')
      }
      await input.press('Escape')
      const prompt = page.locator('.n-dialog').filter({ hasText: '放弃未保存的修改' })
      await prompt.getByRole('button', { name: '继续编辑', exact: true }).click()
      await prompt.waitFor({ state: 'hidden' })
      if (await input.inputValue() !== '暂存的同名条目') throw new Error('同名冲突关闭丢失草稿')
      await conflict.getByRole('button', { name: '取消', exact: true }).click()
      if (await input.inputValue() !== '港口 %dHP') throw new Error('取消未恢复条目原译文')
      await input.press('Escape')
      await conflict.waitFor({ state: 'hidden' })
    }
  } finally {
    await page.unroute(mutations, guard)
  }
  if (unexpected.length) throw new Error('检查期间意外写入或重译：' + unexpected.join(', '))
  qualityChecks++
}

async function selectQualityRule(page, label) {
  const rule = page.locator('.quality-modal .n-select')
  await rule.click()
  await page.locator('.n-base-select-option').getByText(label, { exact: true }).click()
  await rule.getByText(label, { exact: true }).waitFor()
}

// 用同一组跨页数据验证两个工作区。只模拟读取和预览，不创建审查任务。
async function inspectWorkspace(page, path, theme, width) {
  const names = path === '/names'
  const domain = names ? 'names' : 'embedded'
  const title = names ? '人名关联审查' : '内嵌文本审查'
  const endpoint = '**/api/sessions/*/' + domain + '/review/page'
  const snippet = '**/api/sessions/*/embedded/snippet?*'
  const preview = '**/api/sessions/*/review/ai'
  const rows = Array.from({ length: 32 }, (_, i) => {
    const id = i + 1
    const text = 'Welcome to the harbor, Anna! ' + id
    const file = 'game/harbor.rpy'
    return names ? {
      key: 'ui-' + id, fingerprint: 'row-' + id, status: 'bind', confidence: 'high', original: text,
      before: '欢迎来到港口，安娜！', raw: '欢迎来到港口，安娜！', after: text, kind: 'ui', file, line: id,
      candidates: [], links: [], context: [], hits: [],
    } : { id, file, line: id, text, raw: text, ai_keep: 1, ai_reason: '对话框中的显示文字', status: 'pending' }
  })
  const tab = names ? 'ready' : 'keep'
  const requests = []
  await page.route(endpoint, route => {
    const { page: num, selection, tab: requested } = route.request().postDataJSON()
    const counts = names ? { ready: rows.length, check: 1 } : { [tab]: rows.length }
    if (names && requested === 'check') {
      const raw = '😀 安娜 [安娜] 安娜'
      return route.fulfill({ json: {
        tab: 'check', counts, page: 1, total: 1, chosen: [], proposed: {},
        rows: [{
          ...rows[0], original: 'Welcome!', raw, before: raw, after: raw, status: 'uncertain',
          confidence: 'rule', positions: [], reason_codes: ['reverse_only'],
          reverse_spans: [{ start: 2, end: 4, text: '安娜' }, { start: 10, end: 12, text: '安娜' }],
        }],
      } })
    }
    return route.fulfill({ json: {
      tab, counts, role_issues: 0, discovery_words: 0, page: num, total: rows.length, selected: 0, proposed: {},
      rows: rows.slice((num - 1) * 30, num * 30),
      chosen: selection ? (names ? rows : rows.map(r => String(r.id))) : [],
    } })
  })
  await page.route(snippet, route => route.fulfill({ json: { lines: [{ no: 1, text: 'text "Welcome to the harbor, Anna!"', is_target: true }] } }))
  await page.route(preview, route => {
    requests.push(route.request().postDataJSON())
    return route.fulfill({ json: { total: 2, count: 2, manual: 0, cached: 0, digest: 'fixture' } })
  })
  try {
    await page.getByRole('button', { name: title, exact: true }).click()
    const modal = page.locator('.rt-review-workspace')
    const bar = modal.locator('.selection-bar')
    const box = bar.getByRole('checkbox')
    await modal.locator('.entry').nth(29).waitFor()
    await box.click()
    await bar.getByText('已选 30 条（跨页）').waitFor()
    await modal.locator('.list-foot').getByText('2', { exact: true }).click()
    await modal.locator('.entry').nth(2).waitFor({ state: 'detached' })
    if (await box.isChecked()) throw new Error(title + ' 本页选区误含其他页')
    await bar.getByRole('button', { name: '全选筛选结果' }).click()
    await bar.getByText('已选 32 条（跨页）').waitFor()
    await bar.getByRole('button', { name: '清空选择' }).click()
    await box.click()
    await bar.getByText('已选 2 条（跨页）').waitFor()
    const layout = await modal.evaluate(el => {
      const search = el.querySelector('.row-controls > .list-search')
      const scope = el.querySelector('.row-controls > .review-scope')
      if (!search || !scope || !el.querySelector('.detail > .example')) return false
      const box = search.getBoundingClientRect()
      return Math.abs(box.width - 320) < 2 && Math.abs(scope.getBoundingClientRect().width - 190) < 2 &&
        !el.querySelector('.list-head > button')
    })
    if (!layout) throw new Error(title + ' 搜索、筛选、详情或批量操作位置不统一')
    const fits = await modal.evaluate(el => {
      const rect = el.getBoundingClientRect()
      const footer = el.querySelector('.review-actions').getBoundingClientRect()
      return rect.bottom - footer.bottom < 4 && rect.top >= -1 && rect.bottom <= innerHeight + 1 && el.scrollWidth <= el.clientWidth + 1 &&
        ['.list-foot', '.review-actions', '.selection-bar', '.detail', '.queue'].every(selector => {
          const item = el.querySelector(selector)
          const bounds = item.getBoundingClientRect()
          return bounds.height > 12 && bounds.bottom <= rect.bottom + 1 && item.scrollWidth <= item.clientWidth + 1
        })
    })
    if (!fits) throw new Error(title + ' 操作区越界或被遮挡')
    if (width === 1100 && process.env.RT_LAYOUT_SHOTS === '1') {
      await page.locator('.n-message').first().waitFor({ state: 'hidden', timeout: 12000 })
      await modal.screenshot({ path: 'notes/review-' + theme + '-' + domain + '.png', animations: 'disabled' })
    }
    await modal.getByRole('button', { name: names ? 'AI 自动审查' : 'AI 智能审查' }).click()
    const dialog = page.locator('.rt-review-preview')
    await dialog.getByText('实际送审 2 条', { exact: true }).waitFor()
    const keys = names ? ['ui-31', 'ui-32'] : ['31', '32']
    if (requests.length !== 1 || requests[0].scope !== 'selected' || requests[0].digest ||
        JSON.stringify(requests[0].keys) !== JSON.stringify(keys)) throw new Error(title + ' 预览范围错误')
    await dialog.getByRole('button', { name: '取消' }).click()
    await dialog.waitFor({ state: 'hidden' })
    if (names) {
      await modal.locator('nav button').filter({ hasText: '需要判断' }).click()
      const checkMarks = async selector => {
        const marks = modal.locator(selector + ' .nh-state-pending')
        await marks.nth(1).waitFor()
        if ((await marks.allTextContents()).join('|') !== '安娜|安娜') throw new Error('译名高亮位置错误 ' + selector)
      }
      await checkMarks('.entry')
      await checkMarks('.detail .example')
      await modal.getByRole('button', { name: '手动关联', exact: true }).click()
      await checkMarks('.position-text')
      await modal.locator('.position-editor').getByRole('button', { name: '取消', exact: true }).click()
    }
    await page.keyboard.press('Escape')
    await modal.waitFor({ state: 'hidden' })
    console.log('✓', title, width, theme)
  } finally {
    for (const url of [endpoint, snippet, preview]) await page.unroute(url)
  }
}

async function inspectQuality(page, path, theme, width) {
  const kind = qualityPages[path]
  const trigger = page.locator('[data-quality="' + kind + '"]')
  const modal = page.locator('.quality-modal')
  const list = modal.locator('.quality-list')
  const rows = list.locator('.quality-row')
  const first = rows.first()
  const entry = first.getByRole('textbox', { name: /^修订译文 #\d+$/ })
  const button = name => modal.getByRole('button', { name, exact: true })
  const shot = async state => {
    if (width === 1100 && process.env.RT_LAYOUT_SHOTS === '1') {
      await modal.screenshot({ path: 'notes/quality-' + theme + '-' + state + '.png', animations: 'disabled' })
    }
  }
  await trigger.waitFor({ timeout: 8000 })
  if (path === '/overview' && !/14$/.test(await trigger.innerText())) throw new Error('概览未显示 14 个异常译名')
  await trigger.click()
  await first.waitFor({ timeout: 6000 })
  await page.waitForFunction(() => document.querySelector('.quality-modal')?.contains(document.activeElement), null, { timeout: 2500 })
  for (const key of ['Shift+Tab', 'Tab']) {
    await page.keyboard.press(key)
    if (!await modal.evaluate(el => el.contains(document.activeElement))) throw new Error('焦点离开译文检查')
  }
  await page.mouse.click(4, 4)
  await first.waitFor()
  if (kind === 'name') {
    if (await rows.count() !== 12) throw new Error('质量列表首页条数异常')
    const draft = '首页临时草稿'
    const pager = modal.locator('.n-pagination')
    const retranslate = button('AI 重译 (1)')
    await entry.fill(draft)
    await pager.getByText('2', { exact: true }).click()
    await rows.nth(2).waitFor({ state: 'detached' })
    if (await rows.count() !== 2) throw new Error('质量列表第二页条数异常')
    const choice = first.getByRole('checkbox', { name: /^AI 重译 #\d+$/ })
    await choice.click()
    await retranslate.waitFor()
    await pager.getByText('1', { exact: true }).click()
    await rows.nth(11).waitFor()
    if (await entry.inputValue() !== draft || !await retranslate.isVisible()) throw new Error('翻页丢失草稿或选区')
    await pager.getByText('2', { exact: true }).click()
    await rows.nth(2).waitFor({ state: 'detached' })
    if (!await choice.isChecked()) throw new Error('跨页选择未保留')
    await selectQualityRule(page, '疑似译注')
    await rows.nth(11).waitFor()
    if (await retranslate.count() || await entry.inputValue() !== draft) throw new Error('筛选未清空选区或丢失草稿')
    await first.getByRole('button', { name: '取消', exact: true }).click()
  }
  if (kind === 'ui') {
    const issue = rows.filter({ hasText: 'Harbor 61' })
    await issue.getByText('格式占位符异常', { exact: true }).waitFor()
    if (await issue.getByRole('button', { name: '忽略' }).count()) throw new Error('格式错误提供了忽略按钮')
  }
  await rows.last().getByRole('button', { name: '保存', exact: true }).scrollIntoViewIfNeeded()
  const fits = await modal.evaluate(el => {
    const list = el.querySelector('.quality-list')
    const last = list.lastElementChild.getBoundingClientRect()
    const rect = el.getBoundingClientRect()
    const area = list.getBoundingClientRect()
    const end = document.elementFromPoint(last.left + last.width / 2, last.bottom - 6)
    return rect.top >= -1 && rect.bottom <= innerHeight + 1 && list.scrollWidth <= list.clientWidth + 1
      && el.scrollWidth <= el.clientWidth + 1 && last.bottom <= area.bottom + 1 && list.contains(end)
  })
  if (!fits) throw new Error('译文检查窗口或末行越界、被遮挡')
  await entry.scrollIntoViewIfNeeded()
  if (path === '/dialogue') {
    await shot('long')
    const draft = '尚未保存的临时修订'
    await entry.fill(draft)
    const endpoint = '**/api/sessions/*/quality/dialogue'
    await page.route(endpoint, route => route.abort(), { times: 1 })
    await button('刷新').click()
    await modal.getByText('刷新失败，仍显示上次结果').waitFor()
    await shot('failure')
    const [refreshed] = await Promise.all([
      page.waitForResponse(r => /\/api\/sessions\/[^/]+\/quality\/dialogue$/.test(r.url()) && r.request().method() === 'GET'),
      button('刷新').click(),
    ])
    if (!refreshed.ok() || await refreshed.finished()) throw new Error('译文检查未成功刷新')
    await modal.locator('.quality-list[aria-busy="false"]').waitFor()
    await modal.getByText('刷新失败，仍显示上次结果').waitFor({ state: 'hidden' })
    if (await entry.inputValue() !== draft) throw new Error('刷新丢失草稿')
    await entry.press('Escape')
    const confirm = page.getByRole('dialog', { name: '放弃未保存的修改？', exact: true })
    const cancel = confirm.getByRole('button', { name: '继续编辑', exact: true })
    await cancel.waitFor()
    if (!await cancel.evaluate(el => el === document.activeElement)) throw new Error('放弃草稿时未聚焦继续编辑')
    await cancel.click()
    await confirm.waitFor({ state: 'hidden' })
    if (await entry.inputValue() !== draft) throw new Error('取消关闭丢失草稿')
    await first.getByRole('button', { name: '取消', exact: true }).click()
  }
  if (path === '/names') {
    await shot('list')
    await modal.getByText('已忽略', { exact: true }).click()
    await modal.getByText('当前筛选没有匹配的文本').waitFor()
    await shot('empty')
    await button('清除筛选').click()
    await rows.nth(11).waitFor()
  }
  await entry.press('Escape')
  await modal.waitFor({ state: 'hidden' })
  if (!await trigger.evaluate(el => el.contains(document.activeElement))) throw new Error('关闭后焦点未返回检查入口')
}

// 仅在 smoke.py 的合成项目上修改译文，每个主题使用独立的行。
async function checkDialogueEdit(page, theme) {
  const text = '校对样本-' + theme
  const original = theme === 'light' ? 'Welcome 1' : 'Welcome 2'
  const row = page.locator('tbody tr').filter({ has: page.getByText(original, { exact: true }) })
  await row.getByText('（点击输入译文）', { exact: true }).click()
  const modal = page.locator('.n-modal')
  await modal.locator('textarea').first().fill(text + '（译者注：样本）')
  await modal.getByRole('button', { name: '保存', exact: true }).click()
  await row.getByText(text + '（译者注：样本）', { exact: true }).waitFor()
  await page.locator('[data-quality="dialogue"]').click()
  const issues = page.locator('.quality-row')
  const issue = issues.filter({ hasText: original })
  await issue.getByText('疑似译注').waitFor()
  const editor = issue.getByRole('textbox', { name: /^修订译文 #\d+$/ })
  await editor.fill(text)
  // 两条对话都带译注，只有第 9 条超长。筛掉当前行再恢复，核对草稿仍在。
  await selectQualityRule(page, '译文过长')
  await issue.waitFor({ state: 'detached' })
  await issues.filter({ hasText: 'Welcome 9' }).getByText('译文过长', { exact: true }).waitFor()
  if (await issues.count() !== 1) throw new Error('超长译文筛选范围错误')
  await selectQualityRule(page, '全部')
  if (await editor.inputValue() !== text) throw new Error('切换规则丢失对话草稿')
  await issue.getByRole('button', { name: '保存', exact: true }).click()
  await issue.waitFor({ state: 'hidden' })
  await page.keyboard.press('Escape')
  await modal.waitFor({ state: 'hidden' })
  await row.getByText(text, { exact: true }).waitFor()
  await page.reload({ waitUntil: 'domcontentloaded' })
  await row.getByText(text, { exact: true }).click()
  await modal.locator('textarea').first().fill('不应保存')
  await modal.getByRole('button', { name: '取消', exact: true }).click()
  await modal.waitFor({ state: 'hidden' })
  await row.getByText(text, { exact: true }).waitFor()
}

async function checkTranslationSelection(page, path, full = true) {
  const names = path === '/names'
  const unit = names ? '人' : '条'
  const english = await page.locator('html').getAttribute('lang') === 'en'
  const selected = count => page.locator('.selection-count').getByText(english
    ? `${names ? 'Characters' : 'Entries'} selected (all pages): ${count}`
    : `已选 ${count} ${unit}（跨页）`, { exact: true })
  const pager = page.locator('.page-shell__foot')
  const first = page.locator('tbody .n-checkbox').first()
  // measure() 已滚到底部，先让第一行回到视口，避免把浏览器自动滚动当成工具栏跳动。
  await page.locator('.page-shell__body').evaluate(el => { el.scrollTop = 0 })
  await first.scrollIntoViewIfNeeded()
  const tableY = () => page.evaluate(async () => {
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    return ['.page-shell__body', 'thead'].map(selector => document.querySelector(selector).getBoundingClientRect().top)
  })
  if (names) {
    const layout = await page.evaluate(() => {
      const [primary, next] = Array.from(document.querySelectorAll('.page-toolbar__actions button'))
        .filter(b => !b.closest('[inert]')).map(el => el.getBoundingClientRect())
      const table = document.querySelector('.n-data-table').getBoundingClientRect()
      const cell = document.querySelector('tbody tr td:last-child')
      const actions = cell.getBoundingClientRect()
      const buttons = Array.from(cell.querySelectorAll('button')).map(b => b.getBoundingClientRect())
      return { gap: next.left - primary.right, dy: Math.abs(primary.top - next.top),
        overflow: Math.max(actions.right - table.right, ...buttons.map(b =>
          Math.max(actions.left - b.left, b.right - actions.right))) }
    })
    if (!english && (layout.gap > 12 || layout.gap < 0 || layout.dy > 1)) {
      throw new Error('人名批量翻译和导出未紧邻 ' + JSON.stringify(layout))
    }
    if (layout.overflow > 1) throw new Error('人名操作列被截断 ' + layout.overflow)
  }
  const initialY = await tableY()
  await first.click()
  await selected(1).waitFor()
  const checkStable = async action => {
    const y = await tableY()
    if (y.some((pos, i) => Math.abs(pos - initialY[i]) > 1)) {
      throw new Error(path + ' ' + action + '表格位置跳动 ' + initialY + ' → ' + y)
    }
  }
  await checkStable('勾选后')
  if (names) {
    const inline = await selected(1).evaluate(label => {
      const primary = document.querySelector('.page-toolbar__actions .batch-primary button')
      const text = label.getBoundingClientRect()
      const button = primary?.getBoundingClientRect()
      return button && text.width > 0 && text.top >= button.top - 1 && text.bottom <= button.bottom + 1
        && !document.querySelector('.page-toolbar__meta')
    })
    if (!inline) throw new Error('人名多选计数未与翻译按钮同行')
  }
  await first.click()
  await selected(1).waitFor({ state: 'hidden' })
  await checkStable('取消后')
  if (!full) return
  await first.click()
  await selected(1).waitFor()
  await pager.getByText('2', { exact: true }).first().click()
  await page.locator('tbody .n-data-table-tr').nth(15).waitFor({ state: 'detached' })
  await first.click()
  await selected(2).waitFor()
  if (path === '/glossary') {
    await page.getByRole('button', { name: '删除所选条目' }).click()
    const dialog = page.locator('.n-dialog')
    await dialog.getByText(/永久删除所选条目/).waitFor()
    await dialog.getByRole('button', { name: '取消' }).click()
    await dialog.waitFor({ state: 'hidden' })
    await selected(2).waitFor()
  } else if (names) {
    await page.locator('.page-toolbar__actions').getByRole('button', { name: '更多', exact: true }).first().hover()
    await page.getByText('清除翻译', { exact: true }).waitFor()
    await page.getByText('清除分析', { exact: true }).click()
    const dialog = page.locator('.n-dialog').filter({ hasText: '清除分析（2 人）' })
    await dialog.getByRole('button', { name: '取消' }).click()
    await dialog.waitFor({ state: 'hidden' })
    await selected(2).waitFor()
    await page.getByRole('button', { name: '翻译选中（2）' }).hover()
    for (const label of ['翻译并分析选中角色', '仅翻译选中人名', '仅分析选中角色']) {
      await page.getByText(label, { exact: true }).waitFor()
    }
  } else {
    await page.getByRole('button', { name: '翻译选中（2）' }).click()
    const confirm = page.locator('.n-dialog').filter({ hasText: '保留已有译文' })
    await confirm.getByRole('button', { name: '开始翻译' }).waitFor()
    await confirm.getByRole('button', { name: '取消' }).click()
    await confirm.waitFor({ state: 'hidden' })
    await selected(2).waitFor()
    // 阻塞创建响应，验证进度提示先于 job_id，且不实际创建翻译任务。
    if (path === '/dialogue') {
      const endpoint = '**/api/sessions/*/texts/dialogue/translate-selected'
      let release
      const waiting = new Promise(resolve => { release = resolve })
      let calls = 0
      await page.route(endpoint, async route => {
        calls++
        await waiting
        await route.fulfill({ json: { job_id: null, message: '测试范围为空' } })
      })
      const preparing = page.getByText('正在准备任务', { exact: true })
      try {
        await page.getByRole('button', { name: '翻译选中（2）' }).click()
        await confirm.getByRole('button', { name: '开始翻译' }).click()
        await preparing.waitFor({ timeout: 3000 })
        await page.getByRole('button', { name: '收起进度' }).click()
        await preparing.waitFor({ state: 'hidden' })
        await page.getByRole('button', { name: '任务准备中' }).click()
        await preparing.waitFor({ timeout: 3000 })
      } finally {
        release()
      }
      await page.getByText('测试范围为空', { exact: true }).waitFor()
      await preparing.waitFor({ state: 'hidden' })
      await page.unroute(endpoint)
      if (calls !== 1) throw new Error('启动请求重复或未发出')
    }
  }
  const cancel = page.getByRole('button', { name: '取消选择（Esc）' })
  await cancel.click()
  await page.locator('thead .n-checkbox').first().click()
  await selected(15).waitFor()
  await page.getByTitle('全选筛选结果 / 清除').hover()
  await page.getByText('全选筛选结果', { exact: true }).click()
  await selected(65).waitFor()
  await page.locator('thead .n-checkbox').first().click()
  await selected(50).waitFor()
  await page.keyboard.press('Escape')
  await cancel.waitFor({ state: 'hidden' })
  if (names) await page.getByRole('button', { name: '全部翻译+分析' }).waitFor()
}

async function checkCacheSetting(page) {
  await page.goto(base + '/settings', { waitUntil: 'domcontentloaded' })
  const card = page.locator('.n-card').filter({ hasText: 'cache-fixture' })
  const modal = page.locator('.n-modal')
  async function edit() {
    await card.getByRole('button', { name: '编辑' }).click()
    await modal.getByText('高级设置', { exact: true }).click()
    await modal.getByText(/最低长度/).waitFor()
    return modal.getByRole('switch')
  }
  const toggle = await edit()
  const old = await toggle.getAttribute('aria-checked')
  if (!['true', 'false'].includes(old)) throw Error('未读取到缓存开关状态')
  await toggle.click()
  await modal.getByRole('button', { name: '保存', exact: true }).click()
  await modal.waitFor({ state: 'hidden' })
  await page.reload({ waitUntil: 'domcontentloaded' })
  const saved = await edit()
  if (await saved.getAttribute('aria-checked') !== String(old === 'false')) throw Error('显式缓存未持久化')
  await modal.getByRole('button', { name: '取消', exact: true }).click()
}

async function checkDiagnostics(page) {
  page.setDefaultTimeout(8000)
  await page.goto(base + '/diagnostics', { waitUntil: 'domcontentloaded' })
  await page.waitForURL('**/usage')
  // 用量页由 KeepAlive 保留，上一次检查结束时仍按失败状态筛选。
  await page.locator('.usage').getByRole('combobox', { name: '状态', exact: true }).selectOption('')
  await page.locator('.event-timeline .timeline-event:not(.failed)').first().click()
  const details = page.locator('.request-detail-modal .inspector')
  await details.getByText('成功', { exact: true }).waitFor()
  await details.getByText(/缓存写入 18.*输出中思考 6/).first().waitFor()
  await details.locator('pre').filter({ hasText: 'Harbor' }).first().waitFor()
  await page.mouse.click(4, 4)
  await details.getByText('成功', { exact: true }).waitFor()
  await page.keyboard.press('Escape')
  await details.waitFor({ state: 'hidden' })
  await page.locator('.usage-requests tbody').getByText('失败', { exact: true }).click()
  await details.getByText('失败', { exact: true }).waitFor()
  await page.locator('.request-detail-modal .n-base-close').click()
  await details.waitFor({ state: 'hidden' })
  await page.getByRole('button', { name: '清空详情' }).click()
  await page.getByRole('button', { name: '取消', exact: true }).click()
  await page.locator('.usage-requests tbody tr[aria-selected=true]').getByText('失败', { exact: true }).waitFor()
  await page.goto(base + '/logs', { waitUntil: 'domcontentloaded' })
  const search = page.getByPlaceholder('搜索日志')
  await search.fill('rt-never-matches-fixture')
  await search.press('Enter')
  await page.getByText('没有匹配的日志', { exact: true }).waitFor()
  await search.fill('project.export-zip')
  await search.press('Enter')
  await page.locator('.log-row').filter({ hasText: 'project.export-zip' }).first().click()
  await page.locator('.log-detail').getByText(/project\.export-zip/).first().waitFor()
  await page.locator('.event-timeline .timeline-event').first().waitFor()
  await page.getByRole('button', { name: '日志设置', exact: true }).click()
  const settings = page.locator('.rt-log-settings')
  await settings.getByText('日志保留天数', { exact: true }).waitFor()
  const days = settings.locator('input').first()
  const nextDays = (await days.inputValue()) === '31' ? '32' : '31'
  await days.fill(nextDays)
  await days.press('Enter')
  await settings.getByRole('button', { name: '保存' }).click()
  await page.getByText('日志保留天数：' + nextDays + ' 天', { exact: true }).waitFor()
  await page.reload()
  await page.getByText('日志保留天数：' + nextDays + ' 天', { exact: true }).waitFor()
  await page.getByRole('button', { name: '日志设置', exact: true }).click()
  await page.getByText('导出脱敏诊断包', { exact: true }).first().waitFor()
}

// smoke.py 的两个本地发送中仅成功请求上报缓存。验证新入口，不改动价格。
async function checkUsage(page) {
  page.setDefaultTimeout(6000)
  const panel = page.locator('.usage')
  const summary = panel.locator('.overview')
  await summary.getByText('30.0%', { exact: true }).waitFor()
  await summary.getByText('可计量 1/2', { exact: true }).waitFor()
  await summary.getByText(/含失败 1 次/).waitFor()
  const canvas = panel.locator('.usage-chart canvas').first()
  await canvas.waitFor()
  const firstCanvas = await canvas.elementHandle()
  const type = panel.getByLabel('趋势分组')
  for (const group of ['token', 'project', 'model']) {
    await type.selectOption(group)
    await panel.locator('.trend-legend button').first().waitFor()
    await canvas.hover()
  }
  const timeline = panel.locator('.event-timeline')
  await timeline.getByRole('button', { name: '放大' }).click()
  await timeline.getByRole('button', { name: '缩小' }).click()
  await timeline.getByRole('button', { name: '重置' }).click()
  for (const [name, bucket] of [['月','month'], ['年','year'], ['小时','hour']]) {
    const response = page.waitForResponse(r => r.url().includes('/api/usage/report?') && r.url().includes('bucket=' + bucket) && r.ok())
    await panel.getByRole('button', { name, exact: true }).click()
    await response
    await panel.getByRole('button', { name, exact: true, pressed: true }).waitFor()
  }
  if (!await firstCanvas.evaluate(node => node.isConnected)) throw new Error('视图切换重建了图表')
  await panel.locator('.filters select').first().selectOption('1')
  await panel.getByRole('button', { name: '趋势读数' }).press('Enter')
  await panel.getByRole('table', { name: '趋势读数' }).getByRole('button').first().press('Enter')
  const undo = panel.getByRole('button', { name: '撤销筛选' })
  await undo.waitFor()
  if (page.viewportSize().width === 1100) {
    const follow = panel.getByRole('checkbox', { name: '跟随最新' })
    const body = panel.locator('.page-shell__body')
    await panel.locator('th.cost button').click()
    await panel.locator('th.cost[aria-sort="descending"]').waitFor()
    await follow.check()
    await body.evaluate(el => { el.scrollTop = 0 })
    const poll = await page.waitForRequest(r => r.url().includes('/api/usage/report?'))
    if (!poll.url().includes('sort=cost') || !(await poll.response())?.ok()) {
      throw new Error('跟随最新未按当前排序刷新')
    }
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    if (await body.evaluate(el => el.scrollTop !== 0)) throw new Error('轮询抢走了用量页滚动位置')
    await follow.uncheck()
  }
  await undo.click()
  await panel.getByRole('combobox', { name: '状态', exact: true }).selectOption('error')
  await panel.getByText(/可查看 1 条明细/).waitFor()
  await panel.locator('.usage-requests tbody').getByText('失败', { exact: true }).waitFor()
  const open = panel.getByRole('button', { name: '配置价格' })
  await open.click()
  const form = page.locator('.n-modal .usage-prices')
  const input = form.getByLabel('普通输入', { exact: true })
  await input.fill('0.0123')
  await form.getByRole('switch', { name: '分时计价' }).click()
  await form.getByLabel('时段 1 开始').fill('22:30')
  await form.getByLabel('时段 1 结束').fill('06:00')
  await form.getByLabel('时段 1 普通输入').fill('0.001')
  await form.getByLabel('时间基准').selectOption('480')
  if (!await form.getByRole('button', { name: '保存价格' }).isEnabled()) throw new Error('有效跨午夜时段未通过校验')
  await page.mouse.click(5, 5)
  if (!await form.isVisible()) throw new Error('价格弹窗被遮罩关闭')
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: '继续编辑', exact: true }).click()
  if (await input.inputValue() !== '0.0123') throw new Error('取消关闭后价格草稿丢失')
  await page.keyboard.press('Escape')
  await page.getByRole('button', { name: '放弃并关闭' }).click()
  await form.waitFor({ state: 'hidden' })
  await page.waitForFunction(() => document.activeElement?.textContent?.trim() === '配置价格')
}

// 仅在 smoke.py 的隔离样本执行写入，验证真实模板目录、预览与历史恢复。
async function checkProjectMenu(page) {
  // Leave the library via the sidebar so its instance really stays in KeepAlive.
  await page.goto(base + '/projects', { waitUntil: 'domcontentloaded' })
  const opts = { timeout: 8000 }
  await page.getByText('项目管理', { exact: true }).first().waitFor(opts)
  await page.keyboard.press('Escape')
  for (let visit = 0; visit < 2; visit++) {
    await page.locator('.app-sider .n-menu-item-content').filter({ hasText: '偏好设置' }).first().click(opts)
    await page.waitForURL('**/preferences', opts)
    await page.locator('.bar button[aria-label="切换项目"]').click(opts)
    await page.locator('.picker').getByText('新建项目', { exact: true }).click(opts)
    const form = page.locator('.n-modal').filter({ has: page.locator('#create-target-locale') })
    await form.waitFor(opts)
    await form.getByText('取消', { exact: true }).click(opts)
    await form.waitFor({ ...opts, state: 'hidden' })
  }
}

async function checkPrompts(page, theme) {
  const search = page.getByPlaceholder('搜索名称 / 分类 / 场景')
  const editor = page.getByRole('textbox', { name: '提示词正文编辑区' })
  const button = name => page.getByRole('button', { name, exact: true })
  await search.fill('protected.translation')
  await page.locator('.prompts-item').filter({ hasText: '批翻译提交工具' }).click()
  if (await editor.isEditable() || await button('保存（全局）').isEnabled()) throw new Error('只读保护失效')
  await search.fill('name_advice.batch')
  await page.locator('.prompts-item').filter({ hasText: '人名与疑似新名建议' }).click()
  const highlights = page.locator('.prompt-hl__body .hl-anchor')
  await highlights.first().waitFor()
  if (await highlights.evaluateAll(nodes => nodes.some(node =>
    node.textContent === 'action' && node.previousSibling?.textContent?.endsWith('allowed_')))) {
    throw new Error('部分字段被错误高亮')
  }
  await search.fill('retry.must_fix')
  await page.locator('.prompts-item').filter({ hasText: '标记校验重试' }).click()
  if (!(await editor.inputValue()).startsWith('【必须修正】')) throw new Error('纠正指令首行留白')
  await search.fill('name_review.positions')
  await page.locator('.prompts-item').filter({ hasText: '逐处位置指令' }).click()
  if (await editor.isEditable()) throw new Error('协议编辑未锁定')
  await button('解锁高级编辑').click()
  if (!(await editor.isEditable()) || !(await button('保存（全局）').isEnabled())) {
    throw new Error('有效协议被误拦截')
  }
  await editor.fill('缺少协议字段')
  if (await button('保存（全局）').isEnabled()) throw new Error('无效协议可保存')
  await button('撤销修改').click()
  await search.fill('name.user')
  await page.locator('.prompts-item').filter({ hasText: '人名翻译' }).click()
  const draft = '合成样例-' + theme + ' [[name]]'
  await editor.fill(draft)
  await button('预览请求').click()
  await page.locator('.prompt-preview__msg').filter({ hasText: draft.replace('[[name]]', 'Ada') }).waitFor()
  const save = async () => {
    const reload = page.waitForResponse(r => r.url().endsWith('/api/prompts') && r.ok())
    await button('保存（全局）').click()
    await reload
    await page.getByText('未保存', { exact: true }).first().waitFor({ state: 'hidden' })
  }
  await save()
  await editor.fill('第二稿 [[name]]')
  await save()
  await page.getByText('历史记录', { exact: true }).last().click()
  await page.locator('.prompt-history__item').filter({ hasText: draft }).first()
    .getByText('恢复到草稿', { exact: true }).click()
  if (await editor.inputValue() !== draft || !(await button('撤销修改').isEnabled())) {
    throw new Error('历史恢复未保留为草稿')
  }
  await button('撤销修改').click()
  if (await editor.inputValue() !== '第二稿 [[name]]') throw new Error('恢复草稿意外落盘')
  await button('恢复默认').click()
  const reset = page.waitForResponse(r => r.url().endsWith('/api/prompts/name.user/reset') && r.ok())
  await page.locator('.n-popconfirm__action button').last().click()
  await reset
}

async function checkNamesGeometry(page, english, wide) {
  const variable = 'main_character_id'
  await page.route('**/api/sessions/*/names', async route => {
    const response = await route.fetch()
    const data = await response.json()
    data.rows.find(row => row.variable === 'a1').variable = variable
    await route.fulfill({ response, json: data })
  })
  await page.goto(base + '/names', { waitUntil: 'domcontentloaded' })
  await page.locator(`html[lang="${english ? 'en' : 'zh-Hans'}"]`).waitFor()
  const row = page.locator('tbody tr').filter({ hasText: variable })
  await row.waitFor()
  // 端口切换时先关闭提示，等遮罩退场再测量表格，避免点击触发自动滚动。
  const portNotice = page.locator('.n-modal').filter({ hasText: /端口已更换|Port changed/ })
  if (await portNotice.isVisible()) {
    await portNotice.locator('.n-button--primary-type').click()
    await page.locator('.n-modal-mask').waitFor({ state: 'hidden' })
  }
  await page.evaluate(() => document.fonts.ready)
  const issues = await row.evaluate((row, { english, wide, variable }) => {
    const issues = []
    const rect = el => el.getBoundingClientRect()
    const center = el => (rect(el).top + rect(el).bottom) / 2
    const textRects = el => {
      const range = document.createRange()
      range.selectNodeContents(el)
      return Array.from(range.getClientRects())
    }
    const lines = el => new Set(textRects(el).map(r => r.top)).size
    const check = (condition, message) => { if (!condition) issues.push(message) }
    const head = document.querySelector('.page-shell__head')
    const body = document.querySelector('.page-shell__body')
    const toolbar = head.querySelector('.page-toolbar')
    const buttons = Array.from(toolbar.querySelectorAll('button:not([inert] button)'))
    check(head.scrollWidth <= head.clientWidth + 1, '页头横向溢出')
    check(body.scrollWidth <= body.clientWidth + 1, '横向滚动超出表格区域')
    if (wide) {
      const primary = buttons.find(button => button.textContent.includes('Translate and analyze all'))
      const refresh = buttons.find(button => button.getAttribute('aria-label') === 'Refresh')
      check(primary && refresh && Math.abs(center(primary) - center(refresh)) <= 1, '刷新与主操作不同行')
      check(primary && Math.abs(center(toolbar.querySelector('h2')) - center(primary)) <= 2, '标题与主操作未居中对齐')
      const placeholder = head.querySelector('.list-search .n-input__placeholder')
      check(placeholder.scrollWidth <= placeholder.clientWidth + 1, '搜索提示截断')
      const linesHeader = body.querySelector('th[data-col-key="lines"]')
      check(linesHeader && lines(linesHeader.querySelector('.n-data-table-th__title')) <= 2, '台词数表头超过两行')
      const variableCell = Array.from(row.cells).find(td => td.textContent.trim() === variable)
      check(variableCell && textRects(variableCell).every(r => r.right <= rect(variableCell).right)
        && !Array.from(variableCell.querySelectorAll('.n-ellipsis')).some(el => el.scrollWidth > el.clientWidth + 1), '变量名截断')
      const status = Array.from(row.querySelectorAll('.n-tag__content')).find(el => el.textContent === 'Not analyzed')
      check(status && status.scrollWidth <= status.clientWidth + 1 && rect(status).right <= rect(status.closest('td')).right, '分析状态截断')
      const action = row.querySelector('button:first-child .n-button__content')
      check(action && lines(action) === 1, '行内翻译按钮换行')
      const table = body.querySelector('.n-data-table')
      check(rect(row).right <= rect(table).right + 1,
        `宽屏需要横向滚动才能查看整行（${rect(row).width} / ${rect(table).width}px）`)
    }
    const editPrompt = english ? '(Click to enter a translated name)' : '（点击输入译名）'
    check(row.textContent.includes(editPrompt), '空译名编辑提示未本地化')
    return issues
  }, { english, wide, variable })
  if (issues.length) throw new Error(issues.join('；'))
  await checkTranslationSelection(page, '/names', false)

  await page.locator('thead .n-checkbox').first().click()
  await page.getByTitle(english ? 'Select all filtered results / Clear selection' : '全选筛选结果 / 清除').hover()
  await page.getByText(english ? 'Select all results' : '全选筛选结果', { exact: true }).click()
  await page.locator('.selection-count').getByText(english
    ? 'Characters selected (all pages): 65' : '已选 65 人（跨页）', { exact: true }).waitFor()
  if (await page.locator('.page-shell__head').evaluate(el => el.scrollWidth > el.clientWidth + 1)) {
    throw new Error('全选后页头横向溢出')
  }
  await page.keyboard.press('Escape')
  await page.locator('.selection-count strong').waitFor({ state: 'detached' })
  await page.locator('thead .n-checkbox--checked, tbody .n-checkbox--checked').first().waitFor({ state: 'detached' })
}

// 后台任务先收齐日志，再从任务中心打开。只模拟这次任务，不提交项目操作。
async function checkJobLog(page) {
  const job = { id: 'fixture-log', kind: 'embedded.scan', label: '扫描内嵌文本', status: 'running' }
  // The editor checks the session snapshot before requesting live jobs. The
  // same running fixture must exist in both responses for replay to start.
  await page.route('**/api/sessions/*', async route => {
    if (route.request().method() !== 'GET') return route.fallback()
    const response = await route.fetch()
    const session = await response.json()
    return route.fulfill({response, json:{...session, active_jobs:[...session.active_jobs,job]}})
  })
  await page.route('**/api/sessions/*/jobs?*', route => route.fulfill({
    json: route.request().url().includes('active=1') ? [job] : [],
  }))
  const logs = Array.from({ length: 30 }, (_, i) => {
    const text = i === 28 ? '扫描文件 ' + 'a'.repeat(140) : '规则分流 ' + (i + 1) + '/30 条'
    return { seq: i + 1, time: '12:00:10', category: 'stage', text }
  })
  await page.route('**/api/sessions/*/jobs/events/replay?*', route => {
    const cursor = new URL(route.request().url()).searchParams.get('cursor')
    if (cursor !== job.id + ':0') return route.fallback()
    return route.fulfill({ json: [{
      id: job.id, logs, next_seq: 31, more: false, gap: false,
      snapshot: { ...job, status: 'succeeded', last_seq: 31, progress: 1 },
    }] })
  })
  await Promise.all([
    page.waitForResponse(response => {
      const url = new URL(response.url())
      return response.ok() && /^\/api\/sessions\/[^/]+\/jobs\/events\/replay$/.test(url.pathname)
        && url.searchParams.get('cursor') === job.id + ':0'
    }),
    page.goto(base + '/overview', { waitUntil: 'domcontentloaded' }),
  ])
  const status = page.locator('.app-statusbar')
  await status.getByText('就绪', { exact: true }).waitFor()
  await status.getByRole('button', { name: '任务中心', exact: true }).click()
  const row = page.locator('.task-row').filter({ hasText: '扫描内嵌文本' })
  await row.getByText('完成', { exact: true }).waitFor()
  await row.getByText('详情', { exact: true }).click()
  const log = page.getByRole('log')
  await log.getByText('规则分流 30/30 条', { exact: true }).waitFor()
  await log.evaluate(async el => {
    await Promise.all(el.closest('.n-modal').getAnimations().map(a => a.finished))
    const rect = el.getBoundingClientRect()
    const last = el.lastElementChild.getBoundingClientRect()
    if (el.scrollHeight <= el.clientHeight || el.scrollWidth > el.clientWidth ||
        last.bottom > rect.bottom + 1 || last.top < rect.top)
      throw new Error('任务日志末行不可见或横向溢出')
    for (const time of el.querySelectorAll('time')) {
      const r = time.getBoundingClientRect()
      if (r.top < rect.top - 1 && r.bottom > rect.top + 1) throw new Error('首行时间被截断')
    }
  })
  await log.focus()
  await page.keyboard.press('Home')
  await page.waitForFunction(() => document.querySelector('[role="log"]').scrollTop === 0)
  if (!await log.evaluate(el => Math.abs(el.firstElementChild.getBoundingClientRect().top - el.getBoundingClientRect().top) < 1))
    throw new Error('按 Home 未显示完整首行')
}

// 项目页面必须由真实工作区绑定 sid，浏览器事件和网络拦截仍属于外层 Page。
const projectPages = new Set(['/overview', '/translation', '/project-language', '/strings', '/dialogue',
  '/names', '/glossary', '/font-config', '/export', '/story-graph', '/relations'])
async function workspacePage(context) {
  const host = await context.newPage()
  let view = host.mainFrame()
  let projectBase = ''
  let homeBase = ''
  const name = args.includes('--fixture') ? 'sample' : args.find(a => a.startsWith('--project='))?.slice(10)
  const homePath = path => homeBase && path === '/settings' ? '/models' : path
  async function goto(url, options) {
    const path = new URL(url).pathname
    if (host.url() === 'about:blank') {
      await host.goto(base + '/home/projects', options)
      await host.waitForFunction(() => !!window.rtWorkspace)
      await host.waitForURL('**/projects', options)
      homeBase = new URL(host.url()).pathname.startsWith('/home/') ? '/home' : ''
    }
    if (!projectPages.has(path)) {
      view = host.mainFrame()
      projectBase = ''
      // 刷新选中项目的主窗会自动恢复项目标签。先切换到主页，再验证主页地址。
      await host.evaluate(path => window.rtWorkspace.home(path), homePath(path))
      const target = path === '/diagnostics' ? '/usage' : homePath(path)
      await host.waitForURL(base + homeBase + target, options)
      await host.locator('.home-page').waitFor({ state: 'visible' })
      return
    }
    if (!name) throw new Error('请通过 --project=项目名 指定独立测试项目')
    await host.evaluate(([name, path]) => window.rtWorkspace.open(name, path), [name, path])
    const iframe = await host.waitForSelector('iframe[data-sid][data-project]:visible')
    if (await iframe.getAttribute('title') !== name) throw new Error('打开了其他项目')
    projectBase = '/p/' + encodeURIComponent(await iframe.getAttribute('data-project'))
    view = await iframe.contentFrame()
    await view.waitForURL(base + projectBase + path, options)
    await view.evaluate(() => window.focus())
  }
  const page = {
    goto,
    matchesRoute: path => new URL(view.url()).pathname ===
      (projectBase ? projectBase + path : homeBase + homePath(path)),
    reload: options => view === host.mainFrame() ? host.reload(options) : view.goto(view.url(), options),
    keyboard: host.keyboard,
    mouse: { async click(x, y) {
      const bounds = view === host.mainFrame() ? null : await (await view.frameElement()).boundingBox()
      await host.mouse.click(x + (bounds?.x || 0), y + (bounds?.y || 0))
    } },
  }
  for (const key of ['evaluate', 'getByPlaceholder', 'getByRole', 'getByText', 'getByTitle',
    'locator', 'url', 'waitForFunction', 'waitForSelector', 'waitForURL'])
    page[key] = (...args) => view[key](...args)
  for (const key of ['on', 'route', 'setDefaultTimeout', 'unroute', 'viewportSize', 'waitForRequest', 'waitForResponse'])
    page[key] = host[key].bind(host)
  return page
}

// 只量当前文档可见的页面，不能让隐藏的主页或缓存项目替代当前页通过断言。
async function checkPageShell(page, path) {
  const shell = page.locator('.page-shell:visible')
  await shell.locator('.page-shell__head .page-header__title:visible').first().waitFor()
  const error = await shell.evaluate(root => {
    const head = root.querySelector(':scope > .page-shell__head')
    const body = root.querySelector(':scope > .page-shell__body')
    if (!body || !head || !head.querySelector('.page-toolbar .page-header__title')?.textContent.trim())
      return '缺少固定工具栏、标题或滚动区'
    if (head.scrollWidth > head.clientWidth + 1 || body.scrollWidth > body.clientWidth + 1)
      return '页头或页面内容横向越界'
    const search = head.querySelector('.page-filters .list-search')
    if (search && search.closest('.page-filters').firstElementChild !== search && !search.closest('.page-filters > :first-child'))
      return '列表搜索应位于筛选行首'
    if (body.clientHeight < 80) return '内容区高度不足'
    const before = head.getBoundingClientRect()
    const top = body.scrollTop
    body.scrollTop = body.scrollHeight
    const after = head.getBoundingClientRect()
    body.scrollTop = top
    if (Math.abs(before.top - after.top) > 1 || after.bottom > body.getBoundingClientRect().top + 1)
      return '滚动时页头移位或遮挡内容'
    for (const button of head.querySelectorAll('button.page-refresh')) {
      if (!button.matches('.page-toolbar__actions > :last-child') || (!head.querySelector('[role="alert"]') && button.textContent.trim()))
        return '刷新应为工具栏末位图标按钮'
      if (!button.title || !button.getAttribute('aria-label')) return '刷新按钮缺少可访问名称'
    }
    return ''
  })
  if (error) throw new Error(path + ' ' + error)
  if (!['/preferences', '/sponsor'].includes(path)
      && !await shell.locator('.page-shell__head .page-refresh:visible').count())
    throw new Error(path + ' 缺少页级刷新')
}

async function checkPageForms(page, path, theme) {
  const actions = {
    '/projects': ['新建项目', '导入项目'], '/settings': ['新建配置'],
    '/backups': ['为项目补备份'], '/schedule': ['新建定时任务'],
  }
  for (const label of actions[path] || []) {
    const button = page.locator('.page-shell__head:visible').getByRole('button', { name: label, exact: true })
    await button.click()
    const modal = page.locator('.rt-form-modal:visible')
    try {
      await modal.locator('.n-card__footer').waitFor()
      await modal.evaluate(el => Promise.all(el.getAnimations().map(a => a.finished.catch(() => {}))))
      const bounded = await modal.evaluate(el => {
        const rect = el.getBoundingClientRect()
        const content = el.querySelector('.n-card-content')
        const footer = el.querySelector('.n-card__footer')
        const before = footer.getBoundingClientRect().top
        content.scrollTop = content.scrollHeight
        return rect.top >= -1 && rect.bottom <= innerHeight + 1 && rect.left >= -1 && rect.right <= innerWidth + 1
          && content.scrollWidth <= content.clientWidth + 1 && Math.abs(footer.getBoundingClientRect().top - before) < 1
      })
      if (!bounded) throw new Error(label + ' 表单溢出或操作区移位')
      if (process.env.RT_LAYOUT_SHOTS === '1' && theme === 'light')
        await modal.screenshot({ path: 'notes/form-' + label + '.png', animations: 'disabled' })
    } finally {
      if (await modal.isVisible()) await page.keyboard.press('Escape')
      await modal.waitFor({ state: 'hidden' })
    }
    if (!await button.isVisible()) throw new Error(label + ' 关闭后未返回原页面')
  }
}

const namesOnly = args.includes('--names-only')
if (namesOnly && !args.includes('--fixture')) throw new Error('--names-only 需要 --fixture 合成项目')
const browser = await chromium.launch(channel ? { channel } : {})
let failed = 0
if (args.includes('--fixture')) {
  for (const [locale, width, colorScheme] of [
    ['en-US', 1428, 'light'], ['en-US', 1100, 'dark'], ['zh-CN', 1100, 'light'],
  ]) {
    const ctx = await browser.newContext({ locale, viewport: { width, height: 862 }, colorScheme })
    const label = `/names ${locale} @ ${width} ${colorScheme}`
    try {
      await ctx.route('**/*', route => new URL(route.request().url()).origin === new URL(base).origin
        ? route.continue() : route.abort())
      const page = await workspacePage(ctx)
      page.setDefaultTimeout(9000)
      await checkNamesGeometry(page, locale === 'en-US', width === 1428)
      console.log('✓', label)
    } catch (e) {
      failed++
      console.log('✗', label, e.message.split('\n').slice(0, 5).join(' '))
    } finally {
      await ctx.close()
    }
  }
}
if (namesOnly) {
  await browser.close()
  process.exit(failed ? 1 : 0)
}
let checked = 0
let skipped = 0
const themes = ['light', 'dark']
const expected = VIEWPORTS.length * PAGES.length * themes.length
const scenarios = themes.flatMap(theme => VIEWPORTS.map(vp => ({ theme, vp })))
for (const { theme, vp } of scenarios) {
  const ctx = await browser.newContext({ viewport: vp, colorScheme: theme, locale: 'zh-CN' })
  const page = await workspacePage(ctx)
  const errors = []
  if (args.includes('--fixture')) {
    await ctx.route('**/*', (route) => new URL(route.request().url()).origin === new URL(base).origin
      ? route.continue() : route.abort())
    page.on('pageerror', (error) => errors.push(error.name + ' ' + new URL(page.url()).pathname))
    page.on('response', (response) => {
      if (response.status() >= 500) errors.push(response.status() + ' ' + new URL(response.url()).pathname)
    })
  }
  for (const path of PAGES) {
    const label = `${path} @ ${vp.width}×${vp.height} ${theme}`
    try {
      // 路由切换不沿用上一页为表格操作设置的 5 秒超时。
      await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 15000 })
      await page.waitForSelector(path === '/usage' ? '.usage-requests tbody tr' : '.n-data-table-tbody .n-data-table-tr', { timeout: 20000 })
      // 升级后的更新日志等模态层：Esc 关掉（不点「知道了」，避免写回服务端状态）
      await page.keyboard.press('Escape')
      if (await page.locator('html').getAttribute('data-theme') !== theme) throw new Error('主题未生效')
      // 使用两种页面共有的侧栏折叠按钮作为起点，验证真实 Tab 导航。
      const start = page.locator('.app-sider .sider-toggle:visible:enabled').first()
      await start.focus()
      await page.keyboard.press('Tab')
      if (!await start.evaluate(el => document.hasFocus() && document.activeElement !== el &&
          document.activeElement !== document.body && document.activeElement?.getClientRects().length > 0))
        throw new Error('Tab 未将焦点移到当前页面的下一个可见控件')
      if (args.includes('--fixture')) await checkPageShell(page, path)
      const m = await page.evaluate(measure)
      if (m.skip) { skipped++; console.log(`  跳过 ${label}：${m.skip}`); continue }
      checked++
      const problems = []
      if (m.overflow) problems.push('工具栏横向越界')
      if (!m.scrolledToEnd) problems.push('滚动容器无法滚到最底')
      if (m.lastRowBottom > m.pagerTop + 0.5) {
        problems.push(`最后一行被分页条压住 ${(m.lastRowBottom - m.pagerTop).toFixed(1)}px`)
      }
      if (m.lastRowBottom > m.statusBarTop + 0.5) {
        problems.push(`最后一行被状态栏压住 ${(m.lastRowBottom - m.statusBarTop).toFixed(1)}px`)
      }
      if (m.pagerBottom > m.statusBarTop + 0.5) {
        problems.push(`分页条压住状态栏 ${(m.pagerBottom - m.statusBarTop).toFixed(1)}px`)
      }
      if (m.headTop < -0.5 || m.headBottom > m.pagerTop + 0.5) {
        problems.push('工具栏在滚动到底时未完整可见')
      }
      if (!m.lastRowNotCovered) problems.push('最后一行中心点被分页条或状态栏遮挡')
      if (args.includes('--fixture') && qualityWidths.includes(vp.width) && qualityPages[path]) {
        page.setDefaultTimeout(6000)
        await checkQuality(page, path, theme, vp.width)
        if (path === '/names' || path === '/strings') await inspectWorkspace(page, path, theme, vp.width)
      }
      if (!problems.length && args.includes('--fixture') && path === '/glossary') {
        for (const label of ['提取来源', '录入方式']) {
          await page.locator('thead').getByText(label, { exact: true }).first().waitFor({ timeout: 5000 })
        }
        await checkTranslationSelection(page, path, vp.width === 1280)
        if (vp.width === 1280) {
          await page.locator('.page-shell__foot').getByText('1', { exact: true }).first().click()
          await page.locator('tbody .n-data-table-tr').nth(15).waitFor()
        }
        // 只操作隔离样本。验证受控分页、搜索回到第一页、键盘提交及遮罩保护。
        page.setDefaultTimeout(5000)
        const pager = page.locator('.page-shell__foot')
        await pager.getByText('2', { exact: true }).first().click()
        await page.waitForFunction(() => document.querySelectorAll('.n-data-table-tbody .n-data-table-tr').length === 15, null, { timeout: 5000 })
        const search = page.getByPlaceholder('搜索原文/译文', { exact: true })
        await search.fill('Example65')
        await search.press('Enter')
        await page.waitForFunction(() => document.querySelectorAll('.n-data-table-tbody .n-data-table-tr').length === 1, null, { timeout: 5000 })
        await page.getByText('Example65', { exact: true }).first().waitFor()
        await page.getByRole('button', { name: '添加', exact: true }).click()
        const form = page.getByPlaceholder('原文（必填）')
        await form.waitFor()
        await page.locator('.n-modal').getByText('提取来源', { exact: true }).waitFor()
        await form.fill('unsaved')
        await page.mouse.click(5, 5)
        if (await form.inputValue() !== 'unsaved') throw new Error('遮罩点击丢失未保存编辑')
        await page.locator('.n-modal').getByRole('button', { name: '取消' }).click()
        await form.waitFor({ state: 'hidden' })
        if (vp.width === 1426) {
          // 新建独立样本。清空后保留术语，删除后回到初始数据集。
          const probe = 'BatchProbe-' + theme
          await page.getByRole('button', { name: '添加', exact: true }).click()
          await form.fill(probe)
          const modal = page.locator('.n-modal')
          await modal.getByPlaceholder('译文', { exact: true }).fill('临时译文')
          await modal.getByRole('button', { name: '保存' }).click()
          await form.waitFor({ state: 'hidden' })
          await search.fill(probe)
          await search.press('Enter')
          const row = page.locator('tbody tr').filter({ hasText: probe })
          await row.getByText('临时译文', { exact: true }).first().waitFor()
          for (const [action, confirm] of [['清空所选译文', '确认清空'], ['删除所选条目', '确认删除']]) {
            await row.locator('.n-checkbox').click()
            await page.getByRole('button', { name: action, exact: true }).click()
            const dialog = page.locator('.n-dialog')
            await dialog.getByRole('button', { name: confirm, exact: true }).click()
            await dialog.waitFor({ state: 'hidden' })
            if (confirm === '确认清空') await row.getByText('（点击输入译文）').first().waitFor()
            else await page.getByText('暂无数据').waitFor()
          }
        }
      }
      if (path === '/usage') {
        if (m.rows !== 2) problems.push('用量明细应包含两次模拟发送')
        if (await page.locator('.page-shell__body').evaluate(el => el.scrollWidth > el.clientWidth + 1)) {
          problems.push('用量页横向越界')
        }
        await checkUsage(page)
      } else if (args.includes('--fixture') && vp.width !== 1280 && path !== '/glossary') {
        await checkTranslationSelection(page, path, false)
      } else if (args.includes('--fixture') && vp.width === 1280) {
        if (path === '/dialogue') await checkDialogueEdit(page, theme)
        if (path !== '/glossary') await checkTranslationSelection(page, path)
        const empty = { '/strings': '暂无文本', '/dialogue': '暂无文本', '/names': '暂无人名', '/glossary': '暂无数据' }
        const search = page.locator('.list-search input')
        await search.fill('rt-missing-fixture')
        await search.press('Enter')
        await page.getByText(empty[path], { exact: true }).waitFor({ timeout: 5000 })
        await search.fill('')
        await search.press('Enter')
        await page.locator('.n-data-table-tbody .n-data-table-tr').first().waitFor({ timeout: 5000 })
      }
      if (problems.length) {
        failed++
        console.log(`✗ ${label}（${m.rows} 行）：${problems.join('；')}`)
      } else {
        console.log(`✓ ${label}（${m.rows} 行，末行底边 ${m.lastRowBottom.toFixed(0)} ≤ 分页器顶边 ${m.pagerTop.toFixed(0)} ≤ 状态栏顶边 ${m.statusBarTop.toFixed(0)}）`)
      }
    } catch (e) {
      failed++
      console.log(`✗ ${label}：${e.message.split('\n').slice(0, 4).join(' ')}`)
    }
  }
  if (args.includes('--fixture') && [1100, 1280, 1707].includes(vp.width)) {
    try {
      await page.goto(base + '/export', { waitUntil: 'domcontentloaded' })
      page.setDefaultTimeout(6000)
      await checkQuality(page, '/export', theme, vp.width)
      await checkGameExport(page)
      await page.goto(base + '/overview', { waitUntil: 'domcontentloaded' })
      await checkQuality(page, '/overview', theme, vp.width)
      console.log('✓ 导出方式与平台预览', theme, vp.width)
    } catch (e) {
      failed++
      console.log('✗ 导出方式与平台预览', theme, vp.width, e.message.split('\n').slice(0, 4).join(' '))
    }
  }
  if (args.includes('--fixture') && vp.width === 1280) {
    try {
      await checkProjectMenu(page)
      console.log('✓ 标签栏重复进入缓存项目页并新建', theme)
      await checkDiagnostics(page)
      await checkCacheSetting(page)
      console.log('✓ 诊断与日志设置', theme)
    } catch (e) {
      failed++
      console.log('✗ 诊断与日志设置', theme, e.message.split('\n').slice(0, 4).join(' '))
    }
    for (const [path, text] of Object.entries(ROUTES)) {
      try {
        await page.goto(base + path, { waitUntil: 'domcontentloaded', timeout: 15000 })
        await page.getByText(text, { exact: true }).first().waitFor({ timeout: 8000 })
        await checkPageShell(page, path)
        await checkPageForms(page, path, theme)
        if (path === '/prompts') await checkPrompts(page, theme)
        if (!page.matchesRoute(path)) throw new Error('路由意外跳转')
        if (await page.locator('html').getAttribute('data-theme') !== theme) throw new Error('主题未生效')
        console.log('✓', path, theme)
      } catch (e) {
        failed++
        console.log('✗', path, theme, e.message.split('\n').slice(0, 3).join(' '))
      }
    }
  }
  if (errors.length) {
    failed++
    console.log('✗ 浏览器异常或服务器错误', theme, errors)
  }
  await ctx.close()
}
// 独立浏览器按自身语言协商，手动切换应同步重绘，保留当前项目的目标。
if (args.includes('--fixture')) {
  for (const colorScheme of themes) {
    const ctx = await browser.newContext({ locale: 'zh-CN', viewport: { width: 1100, height: 700 }, colorScheme })
    try {
      await ctx.route('**/*', route => new URL(route.request().url()).origin === new URL(base).origin
        ? route.continue() : route.abort())
      const page = await workspacePage(ctx)
      page.setDefaultTimeout(9000)
      await checkJobLog(page)
      console.log('✓ 任务中心长日志', colorScheme)
    } catch (e) {
      failed++
      console.log('✗ 任务中心长日志', colorScheme, e.message.split('\n').slice(0, 7).join(' '))
    } finally {
      await ctx.close()
    }
  }
  const german = await browser.newContext({ locale: 'de-DE', viewport: { width: 1100, height: 700 } })
  try {
    await german.route('**/*', route => new URL(route.request().url()).origin === new URL(base).origin
      ? route.continue() : route.abort())
    const page = await workspacePage(german)
    page.setDefaultTimeout(9000)
    await page.goto(base + '/export', { waitUntil: 'domcontentloaded' })
    await page.locator('html[lang="de"] .export-view').waitFor()
    await checkGameExport(page)
    console.log('✓ 德语长标签导出设置')
    await page.goto(base + '/font-config', { waitUntil: 'domcontentloaded' })
    const preview = page.locator('html[lang="de"] .font-previews').first()
    await preview.locator('[lang="en"] .font-preview__sample').filter({ hasText: /^Hello world$/ }).waitFor()
    const locales = await preview.locator('.font-preview').evaluateAll(nodes => nodes.map(n => n.lang).join(','))
    if (locales !== 'zh-Hans,en,de') throw new Error('项目字体样文语言不符 ' + locales)
    console.log('✓ 项目字体同时预览目标语言、游戏原文和界面语言')
  } catch (e) {
    failed++
    console.log('✗ 德语导出设置或字体预览', e.message.split('\n').slice(0, 4).join(' '))
  } finally {
    await german.close()
  }
  const ctx = await browser.newContext({ locale: 'en-US', viewport: { width: 1100, height: 700 } })
  try {
    await ctx.route('**/*', route => new URL(route.request().url()).origin === new URL(base).origin
      ? route.continue() : route.abort())
    const page = await workspacePage(ctx)
    page.setDefaultTimeout(9000)
    for (const path of ['/names', '/dialogue', '/strings', '/glossary']) {
      await page.goto(base + path, { waitUntil: 'domcontentloaded' })
      await page.locator('html[lang="en"][dir="ltr"]').waitFor()
      await page.locator('tbody .n-checkbox').first().waitFor()
      await checkTranslationSelection(page, path, false)
    }
    console.log('✓ 英文窄屏四页勾选与取消布局')
    for (const path of ['/fonts', '/font-config', '/export']) {
      await page.goto(base + path, { waitUntil: 'domcontentloaded' })
      await page.locator('html[lang="en"]').waitFor()
      const previews = page.locator(path === '/export'
        ? '[data-testid="export-font-check"] .font-previews' : '.font-previews').first()
      await previews.waitFor()
      await previews.scrollIntoViewIfNeeded()
      const expected = path === '/fonts' ? 'en' : 'zh-Hans,en'
      const actual = await previews.locator('.font-preview').evaluateAll(nodes => nodes.map(n => n.lang).join(','))
      if (actual !== expected) throw new Error(path + ' 字体样文语言不符 ' + actual)
      if (path === '/export') {
        await page.waitForFunction(() => {
          const imgs = [...document.querySelectorAll('[data-testid="export-font-check"] .font-preview img')]
          return imgs.length === 2 && imgs.every(i => i.complete && i.naturalWidth > 0)
            && imgs.map(i => new URL(i.src).searchParams.get('text')).join('|') === '天地玄黄 宇宙洪荒|Hello world'
        }, null, { timeout: 9000 })
      } else {
        await previews.locator('[lang="en"] .font-preview__sample').filter({ hasText: /^Hello world$/ }).waitFor()
      }
    }
    console.log('✓ 软件与项目字体样文、导出预警图片实际加载')
    await page.goto(base + '/preferences', { waitUntil: 'domcontentloaded' })
    await page.locator('html[lang="en"][dir="ltr"]').waitFor()
    await page.locator('.preferences').getByText('App Language', { exact: false }).first().waitFor()
    await page.getByRole('button', { name: 'User guide', exact: true }).click()
    await page.locator('.help-body').getByText(/interface language|system language/i).first().waitFor()
    await page.keyboard.press('Escape')
    await page.locator('.help-body').waitFor({ state: 'hidden' })
    const ui = page.locator('.preferences .n-select').first()
    await ui.click()
    await ui.locator('input').fill('العربية')
    await page.locator('.n-base-select-option').filter({ hasText: '(ar)' }).first().click()
    await page.locator('html[lang="ar"][dir="rtl"]').waitFor()
    await page.goto(base + '/usage', { waitUntil: 'domcontentloaded' })
    await page.reload({ waitUntil: 'domcontentloaded' })
    // 模拟请求在套件开头产生，RTL 复验可能已经跨过本地午夜。
    // 先验证刷新保留语言与方向，再显式选择覆盖样本日期的范围。
    const rtlUsage = page.locator('html[lang="ar"][dir="rtl"] .usage')
    if (args.includes('--fixture')) await rtlUsage.locator('.filters select').first().selectOption('7')
    await rtlUsage.locator('.usage-requests tbody tr').first().waitFor()
    if (await page.locator('.page-shell__body').evaluate(el => el.scrollWidth > el.clientWidth + 1))
      throw new Error('RTL 用量页横向越界')
    if (/[\u4e00-\u9fff]/.test(await page.locator('.usage-requests thead').innerText()))
      throw new Error('RTL 请求表头残留中文')
    await page.locator('.page-header button[aria-label]').click()
    const help = page.locator('.help-body')
    await help.waitFor()
    const body = await help.innerText()
    if (!/[\u0600-\u06ff]/u.test(body) || /[\u4e00-\u9fff]/u.test(body) || !body.includes('app.db'))
      throw new Error('用量帮助没有显示阿拉伯语手册第 19 章')
    if (await help.evaluate(el => getComputedStyle(el).direction !== 'rtl' || el.scrollWidth > el.clientWidth + 1))
      throw new Error('RTL 帮助方向错误或横向越界')
    await page.keyboard.press('Escape')
    await help.waitFor({ state: 'hidden' })
    console.log('✓ 系统语言 en-US → 手动 ar → 刷新保留 RTL 用量页和本地化帮助')
    await page.goto(base + '/export', { waitUntil: 'domcontentloaded' })
    await page.locator('html[lang="ar"][dir="rtl"] .export-view').waitFor()
    await checkGameExport(page)
    if (/[\u4e00-\u9fff]/.test(await page.locator('.modes').innerText()))
      throw new Error('RTL 导出方式残留中文')
    console.log('✓ RTL 导出方式与平台预览')
  } catch (e) {
    failed++
    console.log('✗ 语言切换', e.message.split('\n').slice(0, 5).join(' '))
  } finally {
    await ctx.close()
  }
}
await browser.close()
const expectedQuality = args.includes('--fixture') ? Object.keys(qualityPages).length * qualityWidths.length * themes.length : 0
if (qualityChecks !== expectedQuality) failed++
console.log('布局检查', { expected, checked, skipped, expectedQuality, qualityChecks, failed })
process.exitCode = !expected || checked !== expected || skipped || failed ? 1 : 0
