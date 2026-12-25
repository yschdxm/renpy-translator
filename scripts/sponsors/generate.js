import { writeFile } from 'node:fs/promises'
import { fetchList, render } from './wall.js'
import { fetchPatreon } from './patreon.js'

const { SPONSORKIT_AFDIAN_USER_ID, SPONSORKIT_AFDIAN_TOKEN, AFDIAN_HIDDEN_IDS,
  SPONSORKIT_PATREON_TOKEN, PATREON_HIDDEN_IDS } = process.env
const patreon = process.argv[2] === 'patreon'
try {
  const svg = patreon
    ? await render(await fetchPatreon(SPONSORKIT_PATREON_TOKEN), PATREON_HIDDEN_IDS, fetch, 'patreon')
    : await render(await fetchList(SPONSORKIT_AFDIAN_USER_ID, SPONSORKIT_AFDIAN_TOKEN), AFDIAN_HIDDEN_IDS)
  await writeFile(patreon ? 'patreon.svg' : 'sponsors.svg', svg)
} catch (error) {
  // 上游错误可能带有请求内容或用户资料，不写入公开的 Actions 日志。
  const reason = /^(Afdian|Patreon|Avatar) (HTTP|API) \d{3,5}$/.test(error?.message)
    ? error.message : 'Check credentials, pagination and avatar availability.'
  console.error('Sponsor sync failed.', reason)
  process.exitCode = 1
}
