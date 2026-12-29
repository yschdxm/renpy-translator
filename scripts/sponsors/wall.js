import { createHash } from 'node:crypto'
import { setTimeout as delay } from 'node:timers/promises'
import { SvgComposer } from 'sponsorkit'
import { fetchResponse, readJson, SponsorError, TransientNetworkError } from './diagnostics.js'

// SponsorKit 19 的内置适配器会在 ec 非 200 时返回此前收集的页面。
// 先按官方协议校验全部分页，再交给 SvgComposer，避免覆盖上一份完整名单。
export async function fetchList(userId, token, request = fetch) {
  if (!userId || !token) throw new SponsorError('Missing Afdian credentials')
  const users = new Map()
  let pages = 1
  let total
  for (let page = 1; page <= pages; page++) {
    const params = JSON.stringify({ page })
    const ts = Math.floor(Date.now() / 1000)
    const sign = createHash('md5').update(token + 'params' + params + 'ts' + ts + 'user_id' + userId).digest('hex')
    const response = await fetchResponse('Afdian', request, 'https://afdian.com/api/open/query-sponsor', {
      method: 'POST', redirect: 'error', signal: AbortSignal.timeout(15000),
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ user_id: userId, params, ts, sign }),
    })
    const { ec, data } = await readJson('Afdian', response)
    if (ec !== 200) {
      const code = ['string', 'number'].includes(typeof ec) && /^\d{3,6}$/.test(ec) ? ec : 'error'
      throw new SponsorError('Afdian API ' + code)
    }
    if (!Array.isArray(data?.list) || !Number.isSafeInteger(data.total_count)
      || !Number.isSafeInteger(data.total_page) || data.total_page < 0
      || (page > 1 && (total !== data.total_count || pages !== data.total_page)))
      throw new SponsorError('Invalid Afdian page')
    total = data.total_count
    pages = data.total_page
    for (const row of data.list) {
      const id = row.user?.user_id
      if (!id || users.has(id)) throw new SponsorError('Invalid or duplicate sponsor')
      users.set(id, row)
    }
  }
  if (users.size !== total) throw new SponsorError('Incomplete sponsor list')
  return [...users.values()]
}

function defaultAvatar(patreon) {
  const color = patreon ? '#cf303d' : '#7045c8'
  return Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="80" height="80">
    <circle cx="40" cy="40" r="40" fill="${color}"/>
    <path fill="white" d="M40 61C33 55 17 44 17 32C17 19 33 15 40 26C47 15 63 19 63 32C63 44 47 55 40 61Z"/>
  </svg>`)
}

async function avatar(url, request, patreon) {
  if (!URL.canParse(url)) throw new SponsorError('Invalid avatar URL')
  const source = new URL(url)
  const allowed = patreon ? ['.patreonusercontent.com', '.patreon.com'] : ['.afdiancdn.com']
  if (source.protocol !== 'https:' || !allowed.some(host => source.hostname.endsWith(host)))
    throw new SponsorError('Unexpected avatar host')
  // 只重试当前头像，避免重新拉取名单或重复下载同一行中的其他头像。
  for (let attempt = 1; ; attempt++) {
    try {
      return await downloadAvatar(source, request)
    } catch (error) {
      if (!(error instanceof TransientNetworkError)) throw error
      if (attempt >= 3) {
        console.warn(`::warning::${error.message} after ${attempt} attempts. Using default avatar.`)
        return defaultAvatar(patreon)
      }
      await delay(500 * attempt)
    }
  }
}

async function downloadAvatar(source, request) {
  const res = await fetchResponse('Avatar', request, source, { redirect: 'error', signal: AbortSignal.timeout(10000) })
  if (!/^image\/(png|jpeg|webp|gif)\b/i.test(res.headers.get('content-type')))
    throw new SponsorError('Invalid avatar content type')
  const chunks = []
  let bytes = 0
  try {
    for await (const chunk of res.body) {
      bytes += chunk.length
      if (bytes > 5 * 1024 * 1024) throw new SponsorError('Oversized avatar')
      chunks.push(chunk)
    }
  } catch (error) {
    if (error instanceof SponsorError) throw error
    if (error?.name === 'TimeoutError' || ['ECONNRESET', 'UND_ERR_SOCKET'].includes(error?.cause?.code))
      throw new TransientNetworkError('Avatar response interrupted')
    throw new SponsorError('Avatar response read failed')
  }
  return Buffer.concat(chunks)
}

// 仅这两档承诺列入致谢。核对方案标价，不按折扣价、历史累计金额或自选金额推断。
const tiers = new Map([['几粒小麦', 15], ['一把小麦', 55]])

export function eligible(row, now) {
  const plan = row.current_plan
  return Boolean(plan?.plan_id && plan.product_type === 0
    && tiers.get(plan.name) === Number(plan.price)
    && Number(plan.expire_time) > now)
}

export async function render(rows, hiddenIds = '', request = fetch, provider = 'afdian') {
  const patreon = provider === 'patreon'
  const hidden = new Set(hiddenIds.split(/[,\s]+/).filter(Boolean))
  const now = Math.floor(Date.now() / 1000)
  const composer = new SvgComposer({
    width: 660, imageFormat: 'png',
    svgInlineCSS: `
      text { font-family: system-ui, sans-serif; font-size: 13px; fill: #475569 }
      .count { font-size: 18px; font-weight: 600; fill: ${patreon ? '#cf303d' : '#7045c8'} }
      @media (prefers-color-scheme: dark) {
        text { fill: #e2e8f0 }
        .count { fill: ${patreon ? '#ff8088' : '#bda4ff'} }
      }`,
  })
  const visible = rows.filter(r => (patreon || eligible(r, now)) && !hidden.has(r.user.user_id))
    .sort((a, b) => b.last_pay_time - a.last_pay_time)
  composer.addSpan(26).addText((patreon ? 'Patreon' : 'Afdian') + ' ♥ ' + visible.length, 'count')
  for (let start = 0; start < visible.length; start += 6) {
    const line = await Promise.all(visible.slice(start, start + 6).map(async ({ user }, i) => {
      const name = user.name.trim().replace(/\p{C}/gu, '')
      return { sponsor: {
        type: 'User', login: 'supporter-' + (start + i), name: name || '♥',
        avatarBuffer: await avatar(user.avatar, request, patreon),
      } }
    }))
    await composer.addSponsorLine(line, { boxWidth: 110, boxHeight: 94, avatar: { size: 56 }, name: {} })
  }
  // 长昵称保留完整转义文本，限制在 110px 的单元格内，避免覆盖相邻昵称。
  return composer.generateSvg().replace(/(<text [^>]*class="sponsorkit-name"[^>]*)>([^<]*)<\/text>/g,
    (tag, attrs, name) => Array.from(name.replace(/&\w+;/g, '_')).length > 7
      ? `${attrs} textLength="98" lengthAdjust="spacingAndGlyphs">${name}</text>` : tag)
}
