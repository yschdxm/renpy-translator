import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'

// 运行真实入口，隔离环境变量和输出目录，禁止联网。
async function checkFailure(t, request, reason, provider = 'afdian') {
  const cwd = await mkdtemp(join(tmpdir(), 'sponsor-test-'))
  t.after(() => rm(cwd, { recursive: true, force: true }))
  const file = join(cwd, provider === 'afdian' ? 'sponsors.svg' : 'patreon.svg')
  await writeFile(file, 'previous')
  const script = new URL('./generate.js', import.meta.url)
  const result = spawnSync(process.execPath, ['--no-warnings', '--input-type=module', '-e', `
    process.argv[2] = '${provider}'
    globalThis.fetch = ${request}
    await import(${JSON.stringify(script.href)})
  `], {
    cwd, encoding: 'utf8', timeout: 15000,
    env: { SPONSORKIT_AFDIAN_USER_ID: 'private-user', SPONSORKIT_AFDIAN_TOKEN: 'private-token',
      SPONSORKIT_PATREON_TOKEN: 'private-token' },
  })
  assert.equal(result.status, 1)
  assert.equal(result.stdout, '')
  assert.equal(result.stderr.trim(), 'Sponsor sync failed. ' + reason)
  assert.equal(await readFile(file, 'utf8'), 'previous')
}

test('保留爱发电六位错误码，隐藏响应正文和伪造的多行错误码', async t => {
  await checkFailure(t, () => Response.json({ ec: 400001, em: 'private-user' }), 'Afdian API 400001')
  await checkFailure(t, () => Response.json({ ec: '400001\nprivate-token' }), 'Afdian API error')
})

test('区分请求、响应解析和分页失败，保留 HTTP 状态，隐藏原始异常', async t => {
  await checkFailure(t, () => { throw new TypeError('private-token') }, 'Afdian request failed')
  await checkFailure(t, () => { throw new TypeError('private-token', { cause: { code: 'ECONNRESET' } }) },
    'Afdian request failed ECONNRESET')
  await checkFailure(t, () => new Response('private-user'), 'Afdian invalid JSON')
  await checkFailure(t, () => Response.json({ ec: 200, data: { total_page: 1, total_count: 1, list: [] } }),
    'Incomplete sponsor list')
  await checkFailure(t, () => new Response(null, { status: 401 }), 'Patreon HTTP 401', 'patreon')
})

test('头像失败时不打印昵称、链接及网络异常正文', async t => {
  await checkFailure(t, url => {
    if (typeof url !== 'string') throw new DOMException(String(url), 'TimeoutError')
    const user = { user_id: 'id', name: 'private-name', avatar: 'https://pic1.afdiancdn.com/private' }
    const current_plan = { plan_id: 'a', name: '几粒小麦', price: 15, product_type: 0, expire_time: 4102444800 }
    return Response.json({ ec: 200, data: { total_page: 1, total_count: 1, list: [{ user, current_plan }] } })
  }, 'Avatar request timed out')
})

test('渲染异常只显示失败阶段，保留原图', async t => {
  await checkFailure(t, () => {
    const user = { user_id: 'id', name: null }
    const current_plan = { plan_id: 'a', name: '几粒小麦', price: 15, product_type: 0, expire_time: 4102444800 }
    return Response.json({ ec: 200, data: { total_page: 1, total_count: 1, list: [{ user, current_plan }] } })
  }, 'SVG rendering failed')
})
