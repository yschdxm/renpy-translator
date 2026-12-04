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

const browser = await chromium.launch(channel ? { channel } : {})
let failed = 0
let checked = 0
for (const vp of VIEWPORTS) {
  const ctx = await browser.newContext({ viewport: vp })
  const page = await ctx.newPage()
  for (const path of PAGES) {
    const label = `${path} @ ${vp.width}×${vp.height}`
    try {
      await page.goto(base + path, { waitUntil: 'domcontentloaded' })
      await page.waitForSelector('.n-data-table-tbody .n-data-table-tr', { timeout: 20000 })
      // 升级后的更新日志等模态层：Esc 关掉（不点「知道了」，避免写回服务端状态）
      await page.keyboard.press('Escape')
      const m = await page.evaluate(measure)
      if (m.skip) { console.log(`  跳过 ${label}：${m.skip}`); continue }
      checked++
      const problems = []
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
      if (problems.length) {
        failed++
        console.log(`✗ ${label}（${m.rows} 行）：${problems.join('；')}`)
      } else {
        console.log(`✓ ${label}（${m.rows} 行，末行底边 ${m.lastRowBottom.toFixed(0)} ≤ 分页器顶边 ${m.pagerTop.toFixed(0)} ≤ 状态栏顶边 ${m.statusBarTop.toFixed(0)}）`)
      }
    } catch (e) {
      failed++
      console.log(`✗ ${label}：${e.message.split('\n')[0]}`)
    }
  }
  await ctx.close()
}
await browser.close()
console.log(failed ? `\n${failed} 项未通过（共检查 ${checked} 项）` : `\n全部通过（共检查 ${checked} 项）`)
process.exit(failed ? 1 : 0)
