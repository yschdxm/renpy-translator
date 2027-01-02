// npm run build 后执行 node scripts/check-wizard.mjs。所有 API 请求均在浏览器内模拟。
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

// 关闭页面时 Playwright 可能已移除网络拦截。预览服务不得继承开发环境的 API 代理。
const server = await preview({configFile:false, preview:{host:'127.0.0.1', port:0, open:false}})
const browser = await chromium.launch(process.platform === 'win32' ? { channel:'msedge' } : {})
try {
  for (const [width,height,scale,existing] of [
    [1424,864,1.5,true], [1100,700,1,true], [1100,700,1,false],
  ]) {
    const page = await browser.newPage({ viewport:{width,height}, deviceScaleFactor:scale })
    page.setDefaultTimeout(5000)
    const errors = []
    page.on('pageerror', e => errors.push(e.message))
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()) })
    let saved
    let draftRevision = 0
    let checkCount = 0
    await page.route('**/api/**', route => {
      const path = new URL(route.request().url()).pathname
      if (path === '/api/preferences' && route.request().method() === 'PUT') {
        saved = route.request().postDataJSON()
        return route.fulfill({json:{ok:true}})
      }
      if (path === '/api/updates/check') checkCount++
      if (path === '/api/events') return route.fulfill({status:204})
      if (path === '/api/home/drafts/save') return route.fulfill({json:{revision:++draftRevision}})
      const result = {
        '/api/home/drafts/read': {language:'', records:{}},
        '/api/bootstrap': { current_project:'', has_translator:false, model_configured:existing, stats:{} },
        '/api/projects': [], '/api/jobs': [], '/api/configs': [], '/api/config-presets': [],
        '/api/preferences': {
          completed:!!saved, existing, home:'demo', default_dir:'backups',
          values:saved ?? { preset:'deep', flags:{context:true,character_profile:'full'}, keep_names:false, backup:!existing, history:2, auto_check:true, directory:'', style:'' },
          presets:{ deep:{style_guide:true}, light:{style_guide:false}, bulk:{style_guide:false} },
        },
      }
      return route.fulfill({json:result[path] ?? {}})
    })
    await page.goto(server.resolvedUrls.local[0])
    const click = name => page.getByRole('button',{ name, exact:true }).click()
    await page.getByText(existing ? '欢迎回来' : '初始设置 · 翻译偏好',{exact:true}).waitFor()
    await page.evaluate(() => Promise.all(document.getAnimations().filter(a => a.effect.getTiming().iterations === 1)
      .map(a => a.finished.catch(() => {}))))
    const welcome = await page.locator('.n-modal').elementHandle()
    if (existing) await click('进入设置向导')
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const form = page.locator('.preferences')
    const select = async (index, value) => {
      const control = form.locator('.n-select').nth(index)
      await control.click()
      await page.locator('.n-base-select-option').filter({hasText:value}).last().click()
      assert.ok((await control.innerText()).includes(value))
    }
    for (const [i,title] of ['翻译偏好','存储与备份','软件偏好','模型配置','确认设置'].entries()) {
      await page.getByText('初始设置 · '+title,{exact:true}).waitFor()
      assert.equal(await page.locator('.n-modal').count(), 1, '切换期间存在多个弹窗')
      assert.ok(await welcome.evaluate(el => el.isConnected), '向导切换时弹窗被重新挂载')
      const visible = await page.locator('.preferences').evaluate(async el => {
        const card = el.closest('.n-card')
        await Promise.all(document.getAnimations().filter(a => a.effect.getTiming().iterations === 1)
          .map(a => a.finished.catch(() => {})))
        const r = card.getBoundingClientRect()
        return card.contains(document.elementFromPoint(innerWidth/2,innerHeight/2))
          && r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight
      })
      assert.ok(visible, title+' 未在窗口内显示')
      if (i === 0) {
        for (const mode of ['轻量','纯批量','深度','自定义']) await select(0, mode)
        for (const toggle of await form.locator('.n-switch').all()) await toggle.click()
        await select(1, '仅翻译建议')
        await select(2, '保留原名')
        await form.locator('textarea').first().fill('保留幽默感')
      } else if (i === 1) {
        await click('上一步')
        assert.equal(await form.locator('textarea').first().inputValue(), '保留幽默感')
        await click('下一步')
        await form.locator('.n-switch').click()
        await form.locator('input').nth(1).fill('test-backups')
        await form.locator('.n-input-number input').first().fill('3')
      } else if (i === 2) {
        await form.locator('.n-switch').click()
        await select(2,'深色')
      } else if (i === 3) {
        await click('添加模型配置')
        await click('取消')
      }
      if (i < 4) await click('下一步')
    }
    await click('完成设置')
    await page.locator('.n-modal-mask').waitFor({state:'hidden'})
    assert.deepEqual(errors, [])
    assert.equal(saved.preset, 'custom')
    assert.equal(saved.flags.context, false)
    assert.equal(saved.flags.character_profile, 'advice_only')
    assert.equal(saved.keep_names, true)
    assert.equal(saved.style, '保留幽默感')
    assert.equal(saved.backup, existing)
    assert.equal(saved.directory, 'test-backups')
    assert.equal(checkCount, 0)
    assert.equal(saved.history, 3)
    assert.equal(saved.auto_check, false)
    assert.equal(await page.evaluate(() => localStorage.getItem('rt.theme')), 'dark')
    await page.getByText('偏好设置',{exact:true}).first().click()
    await click('重新运行向导')
    assert.equal(await form.locator('textarea').first().inputValue(), '保留幽默感')
    await select(0,'深度')
    await click('跳过此步')
    await click('上一步')
    assert.equal(await form.locator('.n-select').first().innerText(), '自定义')
    await click('返回偏好设置')
    assert.equal(await page.getByRole('button', { name: '保存偏好', exact: true }).count(), 0)
    const autosave = page.waitForResponse(r => r.url().endsWith('/api/preferences') && r.request().method() === 'PUT')
    await form.locator('textarea').first().fill('返回偏好后自动保存')
    await autosave
    assert.equal(saved.style, '返回偏好后自动保存')
    assert.deepEqual(errors, [])
    console.log('通过',width,height,scale,existing ? '老用户' : '新用户')
    await page.close()
  }
} finally {
  await browser.close()
  await server.close()
}
