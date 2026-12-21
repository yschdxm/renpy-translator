#!/usr/bin/env node
/**
 * 列表末行可见性回归检查（issue #6：窗口最大化后 50 行列表最后一行只露一条）
 *
 * 背景：sticky 的参考矩形是滚动容器的「内容盒」（不含 padding），分页吸底
 * 一旦用非零 bottom，滚到最底时就会被永久上推并压住表格尾部。这里用真实
 * 浏览器量几何，逐页断言「最后一行完整可见、分页器在状态栏之上」。
 *
 * 用法（需先启动服务并打开一个有列表数据的项目）：
 *   node scripts/layout-check.mjs [baseUrl] [--channel=msedge|chrome|]
 *   npm run check:layout -- http://127.0.0.1:7900
 *
 * 浏览器：默认走本机已装的 Edge（channel=msedge，免下载浏览器）；传
 * --channel= 用 playwright-core 自带的 Chromium（需 npx playwright install）。
 */
import { chromium } from 'playwright-core'

const args = process.argv.slice(2)
const base = (args.find((a) => a.startsWith('http')) || 'http://127.0.0.1:7900').replace(/\/$/, '')
const channelArg = args.find((a) => a.startsWith('--channel='))
const channel = channelArg ? channelArg.split('=')[1] : (process.platform === 'win32' ? 'msedge' : '')

// 有列表的四个页面；/names 用 DataTable 内置分页，其余用 .rt-page-pager
const PAGES = ['/strings', '/dialogue', '/glossary', '/names']
// 1707×900 ≈ 2560×1380 最大化（150% 缩放）；1280×800 常见窗口；1100×700 = run.py 的 min_size
const VIEWPORTS = [
  { width: 1707, height: 900 },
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
  const rows = document.querySelectorAll('.n-data-table-tbody .n-data-table-tr')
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

// 仅在 smoke.py 的合成项目上验证两次模型调用，不对已有数据执行清理。
async function checkDiagnostics(page) {
  page.setDefaultTimeout(8000)
  await page.goto(base + '/diagnostics', { waitUntil: 'domcontentloaded' })
  const details = page.locator('.inspector')
  await details.getByText('成功', { exact: true }).waitFor()
  await details.locator('pre').filter({ hasText: 'Harbor' }).first().waitFor()
  await page.locator('.ledger').getByText('失败', { exact: true }).click()
  await details.getByText('失败', { exact: true }).waitFor()
  await page.getByRole('button', { name: '每日用量' }).click()
  await page.getByText(/2 次（失败 1）/).waitFor()
  await page.getByRole('button', { name: '清空详情' }).click()
  await page.getByRole('button', { name: '取消', exact: true }).click()
  await details.getByText('失败', { exact: true }).waitFor()
  await page.goto(base + '/preferences', { waitUntil: 'domcontentloaded' })
  await page.getByText('应用错误日志', { exact: true }).waitFor()
  await page.getByText('导出脱敏诊断包', { exact: true }).first().waitFor()
}

const browser = await chromium.launch(channel ? { channel } : {})
let failed = 0
let checked = 0
let skipped = 0
const themes = ['light', 'dark']
const expected = VIEWPORTS.length * PAGES.length * themes.length
const scenarios = themes.flatMap(theme => VIEWPORTS.map(vp => ({ theme, vp })))
for (const { theme, vp } of scenarios) {
  const ctx = await browser.newContext({ viewport: vp, colorScheme: theme })
  const page = await ctx.newPage()
  for (const path of PAGES) {
    const label = `${path} @ ${vp.width}×${vp.height} ${theme}`
    try {
      await page.goto(base + path, { waitUntil: 'domcontentloaded' })
      await page.waitForSelector('.n-data-table-tbody .n-data-table-tr', { timeout: 20000 })
      // 升级后的更新日志等模态层：Esc 关掉（不点「知道了」，避免写回服务端状态）
      await page.keyboard.press('Escape')
      if (await page.locator('html').getAttribute('data-theme') !== theme) throw new Error('主题未生效')
      await page.keyboard.press('Tab')
      if (!await page.evaluate(() => document.activeElement !== document.body)) throw new Error('没有键盘焦点')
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
      if (!problems.length && args.includes('--fixture') && path === '/glossary') {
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
        await page.getByRole('button', { name: '新增术语' }).click()
        const form = page.getByPlaceholder('原文（必填）')
        await form.waitFor()
        await form.fill('unsaved')
        await page.mouse.click(5, 5)
        if (await form.inputValue() !== 'unsaved') throw new Error('遮罩点击丢失未保存编辑')
        await page.locator('.n-modal').getByRole('button', { name: '取消' }).click()
        await form.waitFor({ state: 'hidden' })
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
  if (args.includes('--fixture') && vp.width === 1280) {
    try {
      await checkDiagnostics(page)
      console.log('✓ 诊断与日志设置', theme)
    } catch (e) {
      failed++
      console.log('✗ 诊断与日志设置', theme, e.message.split('\n').slice(0, 4).join(' '))
    }
  }
  await ctx.close()
}
await browser.close()
console.log('布局检查', { expected, checked, skipped, failed })
process.exitCode = !expected || checked !== expected || skipped || failed ? 1 : 0
