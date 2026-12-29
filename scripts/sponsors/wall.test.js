import assert from 'node:assert/strict'
import test from 'node:test'
import { readFile, readdir } from 'node:fs/promises'
import { fetchList, render, eligible } from './wall.js'
import { fetchPatreon } from './patreon.js'

const image = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAIAAAACUFjqAAAACXBIWXMAAAPoAAAD6AG1e1JrAAAAFElEQVQYlWP4z8CABzGMSjNgCQMAt8pjnanKDKUAAAAASUVORK5CYII=', 'base64')
const member = (id, tier, attrs = {}) => ({
  id, attributes: { patron_status: 'active_patron', currently_entitled_amount_cents: 1500,
    full_name: 'User ' + id, ...attrs },
  relationships: { user: { data: { id } }, currently_entitled_tiers: { data: [{ id: tier }] } },
})
const endpoint = 'https://www.patreon.com/api/oauth2/v2/campaigns/17382679/members'
function members(data, next = null) {
  return Response.json({ data, links: { next }, included: data.map(({ id }) => ({
    id, type: 'user', attributes: { image_url: 'https://c10.patreonusercontent.com/avatar.png' },
  })) })
}

test('Patreon 按实际权益 ID 识别两档，跨页排除低档加价、过期、试用、赠送、隐藏身份和免费用户', async () => {
  const tier = '30393641'
  const pages = [members([
    member('a', tier), member('b', '30393630', { currently_entitled_amount_cents: 5500 }),
    ...[{ patron_status: 'former_patron' }, { patron_status: 'declined_patron' },
      { is_free_trial: true }, { is_gifted: true }, { full_name: '' },
      { currently_entitled_amount_cents: 0 }].map((attrs, i) => member(String(i), tier, attrs)),
  ], endpoint + '?page=2'), members([member('z', '30393647')])]
  const rows = await fetchPatreon('fixture', async (url, options) => {
    assert.equal(new URL(url).pathname, new URL(endpoint).pathname)
    assert.equal(options.headers.Authorization, 'Bearer fixture')
    return pages.shift()
  })
  assert.deepEqual(rows.map(r => r.user.user_id), ['a', 'z'])
  const svg = await render(rows, 'z', async () => new Response(image, { headers: { 'content-type': 'image/png' } }), 'patreon')
  assert.match(svg, /Patreon ♥ 1[\s\S]*User a/)
  assert.doesNotMatch(svg, /User z|patreonusercontent/)
})

test('Patreon 分页禁止把凭据发往其他站点，接口失败不能发布空名单', async () => {
  let calls = 0
  await assert.rejects(fetchPatreon('fixture', async () => {
    calls++
    return members([], 'https://example.org/')
  }))
  assert.equal(calls, 1)
  await assert.rejects(fetchPatreon('fixture', async () => new Response(null, { status: 401 })))
})

const entry = (id, name, time = 0) => ({
  user: { user_id: id, name, avatar: 'https://pic1.afdiancdn.com/avatar.png' },
  current_plan: { name: '' }, last_pay_time: time, all_sum_amount: '123.45',
})
const first = entry('private-id', 'Hidden')
const subscriber = (id, name, time, changes = {}) => ({
  ...entry(id, name, time),
  current_plan: { plan_id: 'plan', name: '几粒小麦', price: '15.00', product_type: 0,
    expire_time: 4102444800, ...changes },
})
const second = subscriber('known-id', 'A<&', 0)

test('仅展示两档有效订阅，到期移除，续费恢复，同价其他方案不入选', () => {
  const accepts = plan => eligible(subscriber('id', 'Test', 0, plan), 100)
  assert.equal(accepts({ expire_time: 100 }), false)
  assert.equal(accepts({ expire_time: 101 }), true)
  assert.equal(accepts({ name: '一把小麦', price: '55.00' }), true)
  for (const plan of [{ name: '一粒小麦', price: '5.00' }, { name: '其他' }, { price: 5 },
    { plan_id: '' }, { product_type: 1 }, { expire_time: undefined }])
    assert.equal(accepts(plan), false)
})
const page = list => Response.json({ ec: 200, data: { list, total_count: 2, total_page: 2 } })

test('完整读取分页，自选赞助及隐藏用户不计入展示人数且不请求头像', async () => {
  const rows = await fetchList('fixture', 'token', async (url, { body }) => {
    assert.equal(url, 'https://afdian.com/api/open/query-sponsor')
    const request = JSON.parse(body)
    assert.match(request.sign, /^[a-f0-9]{32}$/)
    assert.equal(request.user_id, 'fixture')
    return page([JSON.parse(request.params).page === 1 ? first : second])
  })
  assert.equal(rows.length, 2)
  const svg = await render(rows, 'other, known-id', () => assert.fail())
  assert.match(svg, /♥ 0/)
  assert.doesNotMatch(svg, /Hidden|private-id|known-id|<image|123\.45/)
})

test('公开名单按最近打赏排序，昵称转义，不泄露 ID、金额及未授权信息', async () => {
  const svg = await render([first, second, subscriber('new-id', 'New', 12, { name: '一把小麦', price: 55 })], '',
    async () => new Response(image, { headers: { 'content-type': 'image/png' } }))
  assert.match(svg, /♥ 2[\s\S]+New[\s\S]+A&lt;&amp;/)
  assert.equal(svg.match(/<image /g).length, 2)
  assert.doesNotMatch(svg, /Hidden|known-id|new-id|123\.45|afdiancdn/)
})

test('拒绝错误、缺页及跨页重复的结果，不发布残缺名单', async () => {
  for (const last of [Response.json({ ec: 400 }), page([]), page([first])]) {
    const pages = [page([first]), last]
    await assert.rejects(fetchList('fixture', 'token', async () => pages.shift()))
  }
  await assert.rejects(fetchList('', '', () => assert.fail()))
})

test('非爱发电头像地址不会被请求', async () => {
  const row = subscriber('id', 'Test', 0)
  row.user.avatar = 'https://example.org/avatar'
  await assert.rejects(render([row], '', () => assert.fail()))
})

const reset = () => new TypeError('fetch failed', { cause: { code: 'ECONNRESET' } })

test('头像连接被重置后仅重试该头像，恢复时完整展示', async () => {
  const calls = []
  const other = subscriber('other', 'Other', 1)
  other.user.avatar = 'https://pic1.afdiancdn.com/other.png'
  const svg = await render([second, other], '', async (url, options) => {
    assert.equal(options.redirect, 'error')
    calls.push(url.pathname)
    if (url.pathname === '/avatar.png' && calls.filter(p => p === url.pathname).length === 1) throw reset()
    return new Response(image, { headers: { 'content-type': 'image/png' } })
  })
  assert.deepEqual(calls.sort(), ['/avatar.png', '/avatar.png', '/other.png'])
  assert.match(svg, /♥ 2/)
  assert.equal(svg.match(/<image /g).length, 2)
})

test('头像数据流中断时丢弃残片，从头获取', async () => {
  let calls = 0
  const svg = await render([second], '', async () => {
    const body = ++calls === 1 ? new ReadableStream({
      start(controller) { controller.enqueue(new Uint8Array([0, 1])) },
      pull(controller) { controller.error(reset()) },
    }) : image
    return new Response(body, { headers: { 'content-type': 'image/png' } })
  })
  assert.equal(calls, 2)
  assert.match(svg, /<image /)
})

test('头像重试耗尽仅替换该头像，保留完整昵称和人数，下一次同步恢复', async t => {
  const warnings = t.mock.method(console, 'warn', () => {})
  const other = subscriber('other', '完整昵称超过七个字<&', 1)
  other.user.avatar = 'https://pic1.afdiancdn.com/private.png'
  const rows = [first, other, second]
  const ok = () => new Response(image, { headers: { 'content-type': 'image/png' } })
  let calls = 0
  const svg = await render(rows, '', async url => {
    if (url.pathname === '/private.png') { calls++; throw reset() }
    return ok()
  })
  assert.equal(calls, 3)
  assert.deepEqual(warnings.mock.calls.map(c => c.arguments), [
    ['::warning::Avatar request failed ECONNRESET after 3 attempts. Using default avatar.'],
  ])
  assert.match(svg, /♥ 2[\s\S]*完整昵称超过七个字&lt;&amp;[\s\S]*A&lt;&amp;/)
  assert.equal(svg.match(/textLength="98"/g).length, 1)
  assert.doesNotMatch(svg, /Hidden|private|afdiancdn/)
  const images = value => [...value.matchAll(/base64,([^"]+)/g)].map(m => m[1])
  const fallback = images(svg)
  assert.equal(fallback.length, 2)
  assert.notEqual(fallback[0], fallback[1])
  const restored = await render(rows, '', ok)
  assert.deepEqual(images(restored), [fallback[1], fallback[1]])
  assert.equal(warnings.mock.callCount(), 1)
})

test('HTTP 拒绝、无效图片和名单请求不重试也不使用默认头像', async () => {
  let calls = 0
  const disconnect = async () => { calls++; throw reset() }
  await assert.rejects(render([second], '', async () => new Response('private')), /Invalid avatar content type/)
  await assert.rejects(render([second], '', async () => {
    calls++
    return new Response(null, { status: 403 })
  }), /Avatar HTTP 403/)
  assert.equal(calls, 1)
  calls = 0
  await assert.rejects(fetchList('fixture', 'token', disconnect), /Afdian request failed ECONNRESET/)
  assert.equal(calls, 1)
})

test('赞助墙标题随平台和深浅主题切换颜色', async () => {
  for (const [provider, light, dark] of [
    ['afdian', '#7045c8', '#bda4ff'],
    ['patreon', '#cf303d', '#ff8088'],
  ]) {
    const svg = await render([], '', fetch, provider)
    assert.deepEqual([...svg.matchAll(/\.count\s*\{[^}]*fill:\s*(#[a-f0-9]+)/g)].map(m => m[1]), [light, dark])
    assert.match(svg, /@media \(prefers-color-scheme: dark\)/)
  }
})

test('所有语言的 README 只引用一次同一张图', async () => {
  const root = new URL('../../', import.meta.url)
  const dirs = await readdir(new URL('docs/', root))
  const paths = ['README.md', ...dirs.map(d => 'docs/' + d + '/README.md')]
  let count = 0
  for (const path of paths) {
    const doc = await readFile(new URL(path, root), 'utf8').catch(e => {
      if (!['ENOTDIR', 'ENOENT'].includes(e.code)) throw e
    })
    if (!doc) continue
    count++
    assert.equal(doc.split('https://ifdian.net/a/yschdxm').length, 4, path)
    assert.equal(doc.split('https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg').length, 2, path)
    assert.equal(doc.split('https://www.patreon.com/c/yschdxm').length, 4, path)
    assert.match(doc, /sponsors\/patreon\.svg/)
  }
  assert.ok(count >= 41)
})
