/** Only run against the isolated smoke fixture. Exercise the actual controls and popup. */
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'

const url = process.argv[2]
assert.match(url, /^http:\/\/127\.0\.0\.1:\d+$/)
const browser = await chromium.launch({channel: process.platform === 'win32' ? 'msedge' : undefined})
try {
  const context = await browser.newContext({locale:'zh-CN'})
  const errors = []
  context.on('page', p => p.on('pageerror', e => errors.push(e.message)))
  context.on('response', r => {
    if (r.status() >= 400) errors.push([r.status(),new URL(r.url()).pathname.replace(/sessions\/[^/]+/,'sessions/*')])
  })
  const page = await context.newPage()
  page.setDefaultTimeout(12000)
  const tab = (p, name) => p.locator('header.bar [role=tab]').filter({hasText:name})
  const frame = (p, name) => p.frameLocator('iframe[title="'+name+'"]')
  async function open(name) {
    await page.locator('.n-card').filter({hasText:name}).getByRole('button',{name:'打开',exact:true}).first().click()
    await frame(page,name).getByText('UI 字符串',{exact:true}).first().waitFor()
  }
  try {
    await page.goto(url)
    // Hold the lease until there is a visible response to the click.
    let resume
    const gate = new Promise(resolve => { resume = resolve })
    await page.route('**/api/sessions', async route => {
      await gate
      await route.continue()
    }, {times:1})
    const opening = open('sample')
    await page.locator('.project-loading').filter({hasText:'sample'}).waitFor()
    assert.equal(await page.locator('.slot.current').count(), 1)
    assert.equal(await page.locator('iframe').count(), 0)
    resume()
    await opening
    const notice = await page.locator('.n-message-container').first().boundingBox()
    const bar = await page.locator('header.bar').boundingBox()
    if (notice) assert.ok(notice.y >= bar.y + bar.height)
    await page.locator('.project-loading').waitFor({state:'detached'})
    assert.equal(new URL(page.url()).pathname, '/home/projects')
    // A copied project URL starts an independent workspace, resolves the catalog
    // entry by ID and restores the named subpage without any session in history.
    const project = await page.locator('iframe[title="sample"]').getAttribute('data-project')
    assert.ok(project)
    const direct = await context.newPage()
    direct.setDefaultTimeout(15000)
    await direct.goto(url + '/p/' + project + '/translation')
    const view = frame(direct,'sample')
    await view.getByRole('heading',{name:'翻译模式',exact:true}).waitFor()
    assert.equal(new URL(direct.url()).pathname, '/home/projects')
    const projectFrame = direct.frames().find(f => f !== direct.mainFrame())
    assert.equal(new URL(projectFrame.url()).pathname, '/p/' + project + '/translation')
    await view.getByRole('button',{name:'用量统计',exact:true}).click()
    await direct.waitForURL(url + '/home/usage?project=' + project)
    await direct.locator('header.bar .home[aria-selected=true]').waitFor()
    assert.equal(await direct.locator('.home-page .app-header').count(),0)
    assert.equal(await direct.getByText('任务中心',{exact:true}).count(),1)
    await direct.locator('.app-sider').getByText('任务中心',{exact:true}).click()
    await direct.waitForURL(url + '/home/jobs')
    await direct.getByRole('heading',{name:'任务中心',exact:true}).waitFor()
    await tab(direct,'sample').click()
    await view.locator('.app-header').getByText('任务中心',{exact:true}).click()
    const drawer = view.locator('.app-main .n-drawer')
    await drawer.waitFor()
    const header = await view.locator('.app-header').boundingBox()
    const mask = await view.locator('.n-drawer-mask').boundingBox()
    const panel = await drawer.boundingBox()
    assert.ok(mask && header && panel)
    assert.ok(header.y + header.height <= mask.y && header.y + header.height <= panel.y)
    await tab(direct,'主页').click()
    await direct.getByRole('heading',{name:'任务中心',exact:true}).waitFor()
    await tab(direct,'sample').click()
    await drawer.waitFor()
    await direct.keyboard.press('Control+j')
    await drawer.waitFor({state:'hidden'})
    assert.equal(await view.locator('.app-sider').getByText('任务中心',{exact:true}).count(),0)
    await view.locator('.app-header').getByText('任务中心',{exact:true}).click()
    await drawer.waitFor()
    await direct.close()
    await frame(page,'sample').getByText('UI 字符串',{exact:true}).first().click()
    await frame(page,'sample').getByText('Harbor 1',{exact:true}).first().waitFor()
    const editor = p => frame(p,'sample').locator('.n-modal textarea').first()
    const staged = 'fixture draft / 仅保留在编辑器'
    await frame(page,'sample').getByText('（点击输入译文）',{exact:true}).first().click()
    await editor(page).fill(staged)
    await tab(page,'主页').click()
    await open('second')
    assert.equal(await page.locator('iframe').count(),2)
    assert.equal(await page.locator('.slot button:not([role=tab])').count(),2)
    const inactive = await page.locator('.slot:not(.current)').evaluate(el => {
      const style = getComputedStyle(el)
      return [style.borderInlineEndStyle,style.borderInlineEndWidth,style.backgroundColor !== getComputedStyle(el.closest('.bar')).backgroundColor]
    })
    assert.deepEqual(inactive,['solid','1px',true])
    const source = page.locator('.slot.current')
    const sourceBox = await source.boundingBox()
    const grab = { x: sourceBox.x + 23, y: sourceBox.y + 11 }
    await page.mouse.move(grab.x,grab.y)
    await page.mouse.down()
    for (const [dx,dy] of [[47,3],[180,185],[80,99]]) {
      await page.mouse.move(grab.x+dx,grab.y+dy,{steps:3})
      const lifted = await page.locator('.slot.dragging').boundingBox()
      const placeholder = await page.locator('.tab-placeholder').boundingBox()
      assert.ok(Math.abs(lifted.x-sourceBox.x-dx)<1 && Math.abs(lifted.y-sourceBox.y-dy)<1)
      assert.ok(Math.abs(placeholder.x-sourceBox.x)<1 && Math.abs(placeholder.width-sourceBox.width)<1)
    }
    await page.keyboard.press('Escape')
    await page.mouse.up()
    await page.locator('.tab-placeholder').waitFor({state:'detached'})
    assert.equal(await page.locator('iframe').count(),2)
    assert.equal(context.pages().length,1)
    await page.locator('header.bar .theme-switch').click()
    await page.getByText('深色',{exact:true}).last().click()
    await page.locator('html[data-theme="dark"]').waitFor()
    await frame(page,'second').locator('html[data-theme="dark"]').waitFor()
    await page.locator('header.bar .theme-switch').click()
    await page.getByText('跟随系统',{exact:true}).last().click()
    await tab(page,'sample').click()
    await frame(page,'sample').getByText('Harbor 1',{exact:true}).first().waitFor()
    assert.equal(await editor(page).inputValue(), staged)
    // Drop just the commit response. Recovery must reissue the destination cookie,
    // never a second commit or a new project session.
    let commits = 0
    let recoveries = 0
    context.on('request', req => {
      if (/\/transfers\/[^/]+\/recover$/.test(req.url())) recoveries++
    })
    await context.route('**/api/transfers/*/commit', async route => {
      commits++
      if (commits !== 1) return route.continue()
      const response = await route.fetch()
      assert.equal(response.status(), 200)
      await route.abort('failed')
    })
    const popup = page.waitForEvent('popup')
    await tab(page,'sample').press('Control+Shift+m')
    const target = await popup
    target.setDefaultTimeout(12000)
    await frame(target,'sample').getByText('Harbor 1',{exact:true}).first().waitFor()
    assert.equal(await editor(target).inputValue(), staged)
    await tab(page,'sample').waitFor({state:'detached'})
    assert.equal(commits, 1)
    assert.equal(recoveries, 1)
    // Choosing an already detached project should activate it in that window.
    await tab(target,'回到主页').click()
    await page.locator('header.bar .home[aria-selected=true]').waitFor()
    await page.getByRole('button',{name:'切换项目',exact:true}).click()
    await page.locator('.picker input').fill('sam')
    await page.locator('.picker .options button').filter({hasText:'sample'}).click()
    await editor(target).waitFor()
    assert.equal(await page.locator('iframe').count(),1)
    const closed = target.waitForEvent('close')
    assert.equal(await target.locator('.slot button:not([role=tab])').count(),1)
    await tab(target,'sample').press('Control+Shift+Alt+m')
    await frame(page,'sample').getByText('Harbor 1',{exact:true}).first().waitFor()
    assert.equal(await editor(page).inputValue(), staged)
    await frame(page,'sample').locator('.n-modal').getByRole('button',{name:'取消',exact:true}).click()
    await editor(page).waitFor({state:'detached'})
    await closed
    assert.equal(commits, 2)
    await page.locator('.slot.current').getByTitle('关闭标签').click()
    await tab(page,'sample').waitFor({state:'detached'})
    await frame(page,'second').getByText('UI 字符串',{exact:true}).first().waitFor()
    await page.reload()
    await frame(page,'second').getByText('UI 字符串',{exact:true}).first().waitFor()
    assert.equal(await page.locator('iframe').count(),1)
    const detached = page.waitForEvent('popup')
    const bounds = await tab(page,'second').boundingBox()
    assert.ok(bounds)
    await page.mouse.move(bounds.x + 15, bounds.y + 10)
    await page.mouse.down()
    await page.mouse.move(bounds.x + 20, 110, {steps:10})
    await page.mouse.up()
    const last = await detached
    await frame(last,'second').getByText('UI 字符串',{exact:true}).first().waitFor()
    await tab(page,'second').waitFor({state:'detached'})
    // Headless pages share an origin on the virtual desktop. Model a second
    // monitor by moving the popup's viewport origin, then use real pointer capture.
    last.setDefaultTimeout(12000)
    await last.evaluate(() => {
      Object.defineProperty(window,'screenX',{value:1400})
      Object.defineProperty(window,'screenY',{value:230})
    })
    // Open the other project on the main window and drag it to the detached strip.
    await open('sample')
    const origin = await tab(page,'sample').boundingBox()
    const offset = await last.evaluate(() => Math.max(0,outerHeight-innerHeight-Math.max(0,(outerWidth-innerWidth)/2)))
    assert.ok(origin)
    await page.mouse.move(origin.x + 10,origin.y+10)
    await page.evaluate(() => {
      window.addEventListener('pointerdown',e => {
        window.dragOrigin = [e.screenX-e.clientX,e.screenY-e.clientY]
      },{once:true})
    })
    await page.mouse.down()
    const [left,top] = await page.evaluate(() => window.dragOrigin)
    await page.mouse.move(1480-left,230+offset+18-top,{steps:15})
    await page.mouse.up()
    await tab(last,'sample').waitFor()
    await tab(page,'sample').waitFor({state:'detached'})
    await frame(last,'sample').getByText('UI 字符串',{exact:true}).first().waitFor()
    await last.locator('.slot.current').getByTitle('关闭标签').click()
    await tab(last,'sample').waitFor({state:'detached'})
    assert.equal(context.pages().length,2)
    await page.close()
    await last.locator('header.bar .home').filter({hasText:/^主页$/}).waitFor()
    assert.equal(commits, 4)
    assert.deepEqual(errors, [])
    console.log('Workspace tabs, popup handoff and return passed')
  } catch (error) {
    console.log(errors, context.pages().map(p => p.frames().map(f=>new URL(f.url()).pathname)))
    throw error
  }
} finally { await browser.close() }
