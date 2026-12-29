import { fetchResponse, readJson, SponsorError } from './diagnostics.js'

// https://www.patreon.com/c/yschdxm/membership 的「几粒小麦」「一把小麦」。
// 以当前权益为准，不将本地货币、年度付款或加价折算为档位。
const tiers = new Set(['30393641', '30393647'])
const endpoint = new URL('https://www.patreon.com/api/oauth2/v2/campaigns/17382679/members')

export async function fetchPatreon(token, request = fetch) {
  if (!token) throw new SponsorError('Missing Patreon token')
  const query = new URLSearchParams({
    include: 'user,currently_entitled_tiers',
    'fields[member]': 'full_name,patron_status,currently_entitled_amount_cents,is_free_trial,is_gifted,last_charge_date',
    'fields[user]': 'image_url',
    'fields[tier]': 'title',
  })
  const seen = new Set()
  const rows = []
  let url = new URL('?' + query, endpoint)
  while (url) {
    if (url.origin !== endpoint.origin || url.pathname !== endpoint.pathname || seen.has(url.href))
      throw new SponsorError('Invalid Patreon pagination')
    seen.add(url.href)
    const response = await fetchResponse('Patreon', request, url, {
      headers: { Authorization: 'Bearer ' + token, 'User-Agent': 'renpy-translator SponsorKit' },
      redirect: 'error', signal: AbortSignal.timeout(15000),
    })
    const { data, included = [], links } = await readJson('Patreon', response)
    if (!Array.isArray(data)) throw new SponsorError('Invalid Patreon response')
    const images = new Map(included.filter(i => i.type === 'user').map(i => [i.id, i.attributes.image_url]))
    for (const { attributes: a, relationships } of data) {
      if (a.patron_status !== 'active_patron' || !(a.currently_entitled_amount_cents > 0)
        || a.is_free_trial || a.is_gifted || !a.full_name?.trim()) continue
      if (!relationships.currently_entitled_tiers.data.some(t => tiers.has(t.id))) continue
      const id = relationships.user.data?.id
      const avatar = images.get(id)
      if (!id || !avatar) continue
      rows.push({ user: { user_id: id, name: a.full_name, avatar }, last_pay_time: Date.parse(a.last_charge_date) / 1000 || 0 })
    }
    url = links?.next ? new URL(links.next, endpoint) : null
  }
  return rows
}
